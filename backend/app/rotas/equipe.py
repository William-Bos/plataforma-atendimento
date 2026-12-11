from fastapi import APIRouter, HTTPException
from sqlalchemy import delete, func, select

from app.dependencias import Banco, Gestor, Logado, exige
from app.esquemas import FilaEntrada, FilaSaida, PapelEntrada, PapelSaida, Presenca, UsuarioEntrada, UsuarioSaida
from app.modelos import Conversa, EstadoConversa, Fila, Papel, SessaoLogin, Usuario
from app.modelos import Presenca as PresencaEnum
from app.permissoes import GRUPOS, PERMISSOES
from app.seguranca import gerar_hash_senha
from app.servicos.atendimento import Atendimento

rotas = APIRouter(prefix="/api", tags=["equipe"])
Equipe = exige("equipe")


@rotas.get("/usuarios")
def listar_usuarios(banco: Banco, _: Logado) -> list[UsuarioSaida]:
    usuarios = banco.scalars(select(Usuario).order_by(Usuario.ativo.desc(), Usuario.nome))
    return [UsuarioSaida.model_validate(u) for u in usuarios]


def _aplicar(banco, usuario: Usuario, dados: UsuarioEntrada) -> None:
    usuario.nome = dados.nome
    usuario.email = dados.email.lower().strip()
    usuario.perfil = dados.perfil
    usuario.limite_conversas = dados.limite_conversas
    usuario.ativo = dados.ativo
    usuario.sessao_minutos = dados.sessao_minutos
    if dados.papel_id is not None and banco.get(Papel, dados.papel_id) is None:
        raise HTTPException(422, "Papel inexistente")
    usuario.papel_id = dados.papel_id
    if dados.senha:
        usuario.senha_hash = gerar_hash_senha(dados.senha)
        if usuario.id is not None:  # senha trocada pela gestão: derruba os aparelhos logados
            banco.execute(delete(SessaoLogin).where(SessaoLogin.usuario_id == usuario.id))
    usuario.filas = list(banco.scalars(select(Fila).where(Fila.id.in_(dados.filas))))


def _so_administrador_cria_administrador(eu: Usuario, dados: UsuarioEntrada, alvo: Usuario | None = None) -> None:
    """Quem gerencia a equipe sem ser administrador não pode virar (nem mexer em) administrador,
    nem trocar o próprio papel: senão daria mais permissão a si mesmo."""
    if eu.perfil == "GESTOR":
        return
    if dados.perfil == "GESTOR" or (alvo is not None and (alvo.perfil == "GESTOR" or alvo.id == eu.id)):
        raise HTTPException(403, "Só um administrador pode fazer isso")


@rotas.post("/usuarios", status_code=201)
def criar_usuario(dados: UsuarioEntrada, banco: Banco, eu: Equipe) -> UsuarioSaida:
    _so_administrador_cria_administrador(eu, dados)
    if not dados.senha:
        raise HTTPException(422, "Defina uma senha inicial")
    if banco.scalar(select(Usuario).where(Usuario.email == dados.email.lower().strip())):
        raise HTTPException(409, "Já existe alguém com esse e-mail")
    usuario = Usuario(senha_hash="")
    _aplicar(banco, usuario, dados)
    banco.add(usuario)
    banco.commit()
    return UsuarioSaida.model_validate(usuario)


@rotas.put("/usuarios/{usuario_id}")
def editar_usuario(usuario_id: int, dados: UsuarioEntrada, banco: Banco, eu: Equipe) -> UsuarioSaida:
    usuario = banco.get(Usuario, usuario_id) or _nao_achou()
    _so_administrador_cria_administrador(eu, dados, usuario)
    if usuario.id == eu.id and (dados.perfil != "GESTOR" or not dados.ativo):
        raise HTTPException(409, "Você não pode tirar o próprio acesso de gestão")
    _aplicar(banco, usuario, dados)
    if not usuario.ativo:
        usuario.presenca = PresencaEnum.OFFLINE
    banco.commit()
    return UsuarioSaida.model_validate(usuario)


@rotas.post("/usuarios/{usuario_id}/2fa/remover")
def remover_2fa(usuario_id: int, banco: Banco, eu: Equipe) -> UsuarioSaida:
    """Para quem perdeu o celular e os códigos de recuperação: desliga o autenticador e derruba as sessões."""
    usuario = banco.get(Usuario, usuario_id) or _nao_achou()
    if usuario.id == eu.id:
        raise HTTPException(409, "Para o seu próprio acesso, use Minha conta.")
    if usuario.perfil == "GESTOR" and eu.perfil != "GESTOR":
        raise HTTPException(403, "Só um administrador pode fazer isso")
    usuario.totp_ativo, usuario.totp_segredo, usuario.totp_ultimo_passo = False, None, None
    usuario.codigos_recuperacao = None
    banco.execute(delete(SessaoLogin).where(SessaoLogin.usuario_id == usuario.id))
    banco.commit()
    return UsuarioSaida.model_validate(usuario)


@rotas.put("/eu/presenca")
def mudar_presenca(dados: Presenca, banco: Banco, usuario: Logado) -> UsuarioSaida:
    Atendimento(banco).mudar_presenca(usuario, PresencaEnum(dados.presenca))
    return UsuarioSaida.model_validate(usuario)


def _fila_saida(banco, fila: Fila) -> FilaSaida:
    esperando = banco.scalar(select(func.count()).select_from(Conversa).where(
        Conversa.fila_id == fila.id, Conversa.estado == EstadoConversa.FILA)) or 0
    return FilaSaida(id=fila.id, nome=fila.nome, descricao=fila.descricao, ordem=fila.ordem, ativa=fila.ativa,
                     membros=[m.id for m in fila.membros], esperando=esperando)


@rotas.get("/filas")
def listar_filas(banco: Banco, _: Logado) -> list[FilaSaida]:
    return [_fila_saida(banco, f) for f in banco.scalars(select(Fila).order_by(Fila.ordem, Fila.nome))]


def _salvar_fila(banco, fila: Fila, dados: FilaEntrada) -> FilaSaida:
    outra = banco.scalar(select(Fila).where(func.lower(Fila.nome) == dados.nome.lower(), Fila.id != fila.id))
    if outra:
        raise HTTPException(409, "Já existe uma fila com esse nome")
    fila.nome, fila.descricao, fila.ordem, fila.ativa = dados.nome, dados.descricao, dados.ordem, dados.ativa
    fila.membros = list(banco.scalars(select(Usuario).where(Usuario.id.in_(dados.membros))))
    banco.add(fila)
    banco.flush()
    atendimento = Atendimento(banco)
    atendimento.distribuir(fila.id)
    atendimento.confirmar()
    return _fila_saida(banco, fila)


@rotas.post("/filas", status_code=201)
def criar_fila(dados: FilaEntrada, banco: Banco, _: Equipe) -> FilaSaida:
    return _salvar_fila(banco, Fila(), dados)


@rotas.put("/filas/{fila_id}")
def editar_fila(fila_id: int, dados: FilaEntrada, banco: Banco, _: Equipe) -> FilaSaida:
    return _salvar_fila(banco, banco.get(Fila, fila_id) or _nao_achou(), dados)


def _nao_achou():
    raise HTTPException(404, "Não encontrado")


# ---------- papéis e permissões (só administrador) ----------

@rotas.get("/permissoes")
def listar_permissoes(_: Equipe) -> list[dict]:
    return [{"chave": k, "nome": n, "descricao": d, "grupo": GRUPOS[k]} for k, (n, d) in PERMISSOES.items()]


def _papel_saida(banco, papel: Papel) -> PapelSaida:
    pessoas = banco.scalar(select(func.count()).select_from(Usuario).where(Usuario.papel_id == papel.id)) or 0
    return PapelSaida(id=papel.id, nome=papel.nome, descricao=papel.descricao,
                      permissoes=papel.permissoes, pessoas=pessoas)


def _validar_permissoes(dados: PapelEntrada) -> list[str]:
    desconhecidas = set(dados.permissoes) - set(PERMISSOES)
    if desconhecidas:
        raise HTTPException(422, "Permissão desconhecida")
    return sorted(set(dados.permissoes))


@rotas.get("/papeis")
def listar_papeis(banco: Banco, _: Equipe) -> list[PapelSaida]:
    return [_papel_saida(banco, p) for p in banco.scalars(select(Papel).order_by(Papel.nome))]


@rotas.post("/papeis", status_code=201)
def criar_papel(dados: PapelEntrada, banco: Banco, _: Gestor) -> PapelSaida:
    if banco.scalar(select(Papel).where(Papel.nome == dados.nome.strip())):
        raise HTTPException(409, "Já existe um papel com esse nome")
    papel = Papel(nome=dados.nome.strip(), descricao=dados.descricao, permissoes=_validar_permissoes(dados))
    banco.add(papel)
    banco.commit()
    return _papel_saida(banco, papel)


@rotas.put("/papeis/{papel_id}")
def editar_papel(papel_id: int, dados: PapelEntrada, banco: Banco, _: Gestor) -> PapelSaida:
    papel = banco.get(Papel, papel_id) or _nao_achou()
    outro = banco.scalar(select(Papel).where(Papel.nome == dados.nome.strip(), Papel.id != papel_id))
    if outro:
        raise HTTPException(409, "Já existe um papel com esse nome")
    papel.nome, papel.descricao, papel.permissoes = dados.nome.strip(), dados.descricao, _validar_permissoes(dados)
    banco.commit()
    return _papel_saida(banco, papel)


@rotas.delete("/papeis/{papel_id}", status_code=204)
def apagar_papel(papel_id: int, banco: Banco, _: Gestor) -> None:
    papel = banco.get(Papel, papel_id) or _nao_achou()
    em_uso = banco.scalar(select(func.count()).select_from(Usuario).where(Usuario.papel_id == papel_id)) or 0
    if em_uso:
        raise HTTPException(409, "Há pessoas com este papel. Troque o papel delas antes de apagar.")
    banco.delete(papel)
    banco.commit()
