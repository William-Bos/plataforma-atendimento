from datetime import datetime, timedelta
from hmac import compare_digest

from fastapi import APIRouter, Header, HTTPException
from sqlalchemy import delete, select, text

from app.config import configuracao
from app.dependencias import Banco, Logado
from app.esquemas import Instalacao, Login, LoginSaida, UsuarioSaida
from app.modelos import SessaoLogin, Usuario
from app.relogio import agora
from app.seguranca import conferir_senha, gerar_hash_senha, hash_token, novo_token
from app.servicos.instalacao import instalada, instalar
from app.servicos.modelos_prontos import MODELOS

rotas = APIRouter(prefix="/api", tags=["acesso"])

# Proteção contra tentativa e erro de senha: 8 erros por e-mail em 15 minutos bloqueiam novas tentativas.
_HASH_FALSO = gerar_hash_senha("senha-que-nunca-sera-usada")
_FALHAS: dict[str, list[datetime]] = {}
_MAX_FALHAS = 8
_JANELA = timedelta(minutes=15)


def _checar_bloqueio(email: str) -> None:
    limite = agora() - _JANELA
    recentes = [t for t in _FALHAS.get(email, []) if t > limite]
    if recentes:
        _FALHAS[email] = recentes
    else:
        _FALHAS.pop(email, None)
    if len(recentes) >= _MAX_FALHAS:
        raise HTTPException(429, "Muitas tentativas. Aguarde 15 minutos e tente de novo.")


def _registrar_falha(email: str) -> None:
    if len(_FALHAS) > 10000:
        _FALHAS.clear()
    _FALHAS.setdefault(email, []).append(agora())


def _abrir_sessao(banco, usuario: Usuario) -> LoginSaida:
    token, token_hash = novo_token()
    banco.add(SessaoLogin(token_hash=token_hash, usuario_id=usuario.id,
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
def entrar(dados: Login, banco: Banco) -> LoginSaida:
    email = dados.email.lower().strip()
    _checar_bloqueio(email)
    usuario = banco.scalar(select(Usuario).where(Usuario.email == email))
    # Confere sempre uma senha (mesmo sem usuário) para não revelar quais e-mails existem pelo tempo de resposta.
    senha_ok = conferir_senha(dados.senha, usuario.senha_hash if usuario else _HASH_FALSO)
    if usuario is None or not usuario.ativo or not senha_ok:
        _registrar_falha(email)
        raise HTTPException(401, "E-mail ou senha incorretos")
    _FALHAS.pop(email, None)
    return _abrir_sessao(banco, usuario)


@rotas.get("/eu")
def quem_sou(usuario: Logado) -> UsuarioSaida:
    return UsuarioSaida.model_validate(usuario)


@rotas.post("/sair", status_code=204)
def sair(banco: Banco, usuario: Logado, authorization: str = Header()) -> None:
    token = authorization.removeprefix("Bearer ").strip()
    banco.execute(delete(SessaoLogin).where(SessaoLogin.token_hash == hash_token(token)))
    banco.commit()
