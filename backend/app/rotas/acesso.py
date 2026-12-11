from datetime import timedelta
from hmac import compare_digest

from fastapi import APIRouter, Header, HTTPException, Request
from sqlalchemy import delete, select, text

from app.config import configuracao
from app.dependencias import Banco, Logado
from app.esquemas import (
    CodigoDeVerificacao,
    DesativarSegundoFator,
    Instalacao,
    Login,
    LoginSaida,
    TrocaSenha,
    UsuarioSaida,
)
from app.modelos import Empresa, SessaoLogin, Usuario
from app.relogio import agora
from app.seguranca import conferir_senha, gerar_hash_senha, hash_token, novo_token
from app.servicos import seguranca_conta
from app.servicos.instalacao import instalada, instalar
from app.servicos.modelos_prontos import MODELOS

rotas = APIRouter(prefix="/api", tags=["acesso"])

_HASH_FALSO = gerar_hash_senha("senha-que-nunca-sera-usada")


def _abrir_sessao(banco, usuario: Usuario) -> LoginSaida:
    token, token_hash = novo_token()
    banco.add(SessaoLogin(token_hash=token_hash, usuario_id=usuario.id, ultimo_uso_em=agora(),
                          expira_em=agora() + timedelta(hours=configuracao().horas_sessao)))
    banco.commit()
    return LoginSaida(token=token, usuario=UsuarioSaida.model_validate(usuario))


@rotas.get("/instalacao")
def situacao_instalacao(banco: Banco) -> dict:
    return {"instalada": instalada(banco), "modelos": list(MODELOS),
            "exigeCodigo": bool(configuracao().codigo_instalacao)}


@rotas.post("/instalacao", status_code=201)
def fazer_instalacao(dados: Instalacao, banco: Banco) -> LoginSaida:
    codigo = configuracao().codigo_instalacao
    if codigo and not compare_digest(dados.codigo.strip().encode(), codigo.encode()):
        raise HTTPException(403, "Código de instalação incorreto. Ele aparece no fim do instalar.sh e no arquivo .env.")
    banco.execute(text("SELECT pg_advisory_xact_lock(hashtext('instalacao'))"))  # duas abas ao mesmo tempo
    if instalada(banco):
        raise HTTPException(409, "Esta instalação já foi configurada")
    gestor = instalar(banco, dados.empresa, dados.nome, dados.email, dados.senha, dados.modelo)
    return _abrir_sessao(banco, gestor)


@rotas.post("/login")
def entrar(dados: Login, banco: Banco, requisicao: Request) -> LoginSaida:
    email = dados.email.lower().strip()
    ip = requisicao.client.host if requisicao.client else "desconhecido"
    if seguranca_conta.bloqueado(banco, email, ip):
        banco.commit()
        raise HTTPException(429, "Muitas tentativas. Aguarde 15 minutos e tente de novo.")
    usuario = banco.scalar(select(Usuario).where(Usuario.email == email))
    # Confere sempre uma senha (mesmo sem usuário) para não revelar quais e-mails existem pelo tempo de resposta.
    senha_ok = conferir_senha(dados.senha, usuario.senha_hash if usuario else _HASH_FALSO)
    if usuario is None or not usuario.ativo or not senha_ok:
        seguranca_conta.registrar_falha(banco, email, ip)
        raise HTTPException(401, "E-mail ou senha incorretos")
    if usuario.totp_ativo:
        if not dados.codigo.strip():
            raise HTTPException(403, "2fa_necessario")
        if not seguranca_conta.conferir_segundo_fator(usuario, dados.codigo):
            banco.rollback()
            seguranca_conta.registrar_falha(banco, email, ip)
            raise HTTPException(401, "Código do autenticador incorreto")
        banco.commit()
    seguranca_conta.limpar_falhas(banco, email)
    return _abrir_sessao(banco, usuario)


@rotas.get("/eu")
def quem_sou(usuario: Logado) -> UsuarioSaida:
    return UsuarioSaida.model_validate(usuario)


@rotas.post("/sair", status_code=204)
def sair(banco: Banco, usuario: Logado, authorization: str = Header()) -> None:
    token = authorization.removeprefix("Bearer ").strip()
    banco.execute(delete(SessaoLogin).where(SessaoLogin.token_hash == hash_token(token)))
    banco.commit()


@rotas.post("/eu/senha", status_code=204)
def trocar_senha(dados: TrocaSenha, banco: Banco, usuario: Logado, authorization: str = Header()) -> None:
    if not conferir_senha(dados.senha_atual, usuario.senha_hash):
        raise HTTPException(403, "A senha atual está incorreta")
    if dados.nova_senha != dados.confirmacao:
        raise HTTPException(422, "A confirmação não é igual à nova senha")
    try:
        seguranca_conta.validar_senha(dados.nova_senha, usuario.email)
    except ValueError as erro:
        raise HTTPException(422, str(erro)) from erro
    usuario.senha_hash = gerar_hash_senha(dados.nova_senha)
    atual = hash_token(authorization.removeprefix("Bearer ").strip())
    # encerra as outras sessões: quem tinha a senha antiga perde o acesso
    banco.execute(delete(SessaoLogin).where(SessaoLogin.usuario_id == usuario.id, SessaoLogin.token_hash != atual))
    banco.commit()


@rotas.get("/eu/2fa")
def situacao_2fa(usuario: Logado) -> dict:
    return {"ativo": usuario.totp_ativo, "codigosRestantes": len(usuario.codigos_recuperacao or [])}


@rotas.post("/eu/2fa/iniciar")
def iniciar_2fa(banco: Banco, usuario: Logado) -> dict:
    if usuario.totp_ativo:
        raise HTTPException(409, "O autenticador já está ativo")
    segredo = seguranca_conta.novo_segredo()
    usuario.totp_segredo = seguranca_conta.cifrar_segredo(segredo)
    banco.commit()
    empresa = banco.scalar(select(Empresa.nome)) or "Plataforma"
    return {"segredo": segredo, "uri": seguranca_conta.uri_autenticador(segredo, usuario.email, empresa)}


@rotas.post("/eu/2fa/ativar")
def ativar_2fa(dados: CodigoDeVerificacao, banco: Banco, usuario: Logado) -> dict:
    segredo = seguranca_conta.abrir_segredo(usuario.totp_segredo) if usuario.totp_segredo else None
    if usuario.totp_ativo or not segredo:
        raise HTTPException(409, "Comece a configuração de novo")
    passo = seguranca_conta.passo_valido(segredo, dados.codigo)
    if passo is None:
        raise HTTPException(422, "Código incorreto. Confira a hora do celular e tente de novo.")
    codigos, hashes = seguranca_conta.gerar_codigos_recuperacao()
    usuario.totp_ativo = True
    usuario.totp_ultimo_passo = passo
    usuario.codigos_recuperacao = hashes
    banco.commit()
    return {"codigosRecuperacao": codigos}


@rotas.post("/eu/2fa/desativar", status_code=204)
def desativar_2fa(dados: DesativarSegundoFator, banco: Banco, usuario: Logado) -> None:
    if not usuario.totp_ativo:
        return
    senha_ok = conferir_senha(dados.senha, usuario.senha_hash)
    if not senha_ok or not seguranca_conta.conferir_segundo_fator(usuario, dados.codigo):
        banco.rollback()
        raise HTTPException(403, "Senha ou código incorretos")
    usuario.totp_ativo = False
    usuario.totp_segredo = None
    usuario.codigos_recuperacao = None
    usuario.totp_ultimo_passo = None
    banco.commit()
