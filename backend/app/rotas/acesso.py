from datetime import timedelta

from fastapi import APIRouter, Header, HTTPException
from sqlalchemy import delete, select

from app.config import configuracao
from app.dependencias import Banco, Logado
from app.esquemas import Instalacao, Login, LoginSaida, UsuarioSaida
from app.modelos import SessaoLogin, Usuario
from app.relogio import agora
from app.seguranca import conferir_senha, hash_token, novo_token
from app.servicos.instalacao import instalada, instalar
from app.servicos.modelos_prontos import MODELOS

rotas = APIRouter(prefix="/api", tags=["acesso"])


def _abrir_sessao(banco, usuario: Usuario) -> LoginSaida:
    token, token_hash = novo_token()
    banco.add(SessaoLogin(token_hash=token_hash, usuario_id=usuario.id,
                          expira_em=agora() + timedelta(hours=configuracao().horas_sessao)))
    banco.commit()
    return LoginSaida(token=token, usuario=UsuarioSaida.model_validate(usuario))


@rotas.get("/instalacao")
def situacao_instalacao(banco: Banco) -> dict:
    return {"instalada": instalada(banco), "modelos": list(MODELOS)}


@rotas.post("/instalacao", status_code=201)
def fazer_instalacao(dados: Instalacao, banco: Banco) -> LoginSaida:
    if instalada(banco):
        raise HTTPException(409, "Esta instalação já foi configurada")
    gestor = instalar(banco, dados.empresa, dados.nome, dados.email, dados.senha, dados.modelo)
    return _abrir_sessao(banco, gestor)


@rotas.post("/login")
def entrar(dados: Login, banco: Banco) -> LoginSaida:
    usuario = banco.scalar(select(Usuario).where(Usuario.email == dados.email.lower().strip()))
    if usuario is None or not usuario.ativo or not conferir_senha(dados.senha, usuario.senha_hash):
        raise HTTPException(401, "E-mail ou senha incorretos")
    return _abrir_sessao(banco, usuario)


@rotas.get("/eu")
def quem_sou(usuario: Logado) -> UsuarioSaida:
    return UsuarioSaida.model_validate(usuario)


@rotas.post("/sair", status_code=204)
def sair(banco: Banco, usuario: Logado, authorization: str = Header()) -> None:
    token = authorization.removeprefix("Bearer ").strip()
    banco.execute(delete(SessaoLogin).where(SessaoLogin.token_hash == hash_token(token)))
    banco.commit()
