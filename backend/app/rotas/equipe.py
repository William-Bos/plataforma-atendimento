from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from app.dependencias import Banco, Gestor, Logado
from app.esquemas import FilaEntrada, FilaSaida, Presenca, UsuarioEntrada, UsuarioSaida
from app.modelos import Conversa, EstadoConversa, Fila, Usuario
from app.modelos import Presenca as PresencaEnum
from app.seguranca import gerar_hash_senha
from app.servicos.atendimento import Atendimento

rotas = APIRouter(prefix="/api", tags=["equipe"])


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
    if dados.senha:
        usuario.senha_hash = gerar_hash_senha(dados.senha)
    usuario.filas = list(banco.scalars(select(Fila).where(Fila.id.in_(dados.filas))))


@rotas.post("/usuarios", status_code=201)
def criar_usuario(dados: UsuarioEntrada, banco: Banco, _: Gestor) -> UsuarioSaida:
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
def editar_usuario(usuario_id: int, dados: UsuarioEntrada, banco: Banco, eu: Gestor) -> UsuarioSaida:
    usuario = banco.get(Usuario, usuario_id) or _nao_achou()
    if usuario.id == eu.id and (dados.perfil != "GESTOR" or not dados.ativo):
        raise HTTPException(409, "Você não pode tirar o próprio acesso de gestão")
    _aplicar(banco, usuario, dados)
    if not usuario.ativo:
        usuario.presenca = PresencaEnum.OFFLINE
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
def criar_fila(dados: FilaEntrada, banco: Banco, _: Gestor) -> FilaSaida:
    return _salvar_fila(banco, Fila(), dados)


@rotas.put("/filas/{fila_id}")
def editar_fila(fila_id: int, dados: FilaEntrada, banco: Banco, _: Gestor) -> FilaSaida:
    return _salvar_fila(banco, banco.get(Fila, fila_id) or _nao_achou(), dados)


def _nao_achou():
    raise HTTPException(404, "Não encontrado")
