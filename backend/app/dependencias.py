from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import sessao_banco
from app.modelos import Perfil, SessaoLogin, Usuario
from app.relogio import agora
from app.seguranca import hash_token

Banco = Annotated[Session, Depends(sessao_banco)]


def usuario_pelo_token(sessao: Session, token: str | None) -> Usuario | None:
    if not token:
        return None
    login = sessao.scalar(select(SessaoLogin).where(SessaoLogin.token_hash == hash_token(token)))
    if login is None or login.expira_em < agora() or not login.usuario.ativo:
        return None
    return login.usuario


def usuario_logado(sessao: Banco, authorization: Annotated[str | None, Header()] = None) -> Usuario:
    token = authorization.removeprefix("Bearer ").strip() if authorization else None
    usuario = usuario_pelo_token(sessao, token)
    if usuario is None:
        raise HTTPException(401, "Faça login novamente")
    return usuario


def gestor(usuario: Annotated[Usuario, Depends(usuario_logado)]) -> Usuario:
    if usuario.perfil != Perfil.GESTOR:
        raise HTTPException(403, "Só a gestão pode fazer isso")
    return usuario


Logado = Annotated[Usuario, Depends(usuario_logado)]
Gestor = Annotated[Usuario, Depends(gestor)]
