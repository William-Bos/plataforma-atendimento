from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import configuracao
from app.db import sessao_banco
from app.modelos import Empresa, Perfil, SessaoLogin, Usuario
from app.permissoes import tem_permissao
from app.relogio import agora
from app.seguranca import hash_token

Banco = Annotated[Session, Depends(sessao_banco)]


def usuario_pelo_token(sessao: Session, token: str | None, atividade: bool = True) -> Usuario | None:
    """Acha o usuário da sessão. A sessão cai por tempo máximo (12 h) ou por inatividade.
    `atividade=False` (consultas automáticas do painel) não renova o relógio de inatividade."""
    if not token:
        return None
    login = sessao.scalar(select(SessaoLogin).where(SessaoLogin.token_hash == hash_token(token)))
    if login is None or not login.usuario.ativo:
        return None
    agora_ = agora()
    if login.expira_em < agora_:
        return None
    usuario = login.usuario
    limite = usuario.sessao_minutos or sessao.scalar(select(Empresa.inatividade_minutos)) or 30
    ultimo = login.ultimo_uso_em or login.expira_em - timedelta(hours=configuracao().horas_sessao)
    if agora_ - ultimo > timedelta(minutes=limite):
        sessao.delete(login)
        sessao.commit()
        return None
    if atividade and agora_ - ultimo > timedelta(seconds=30):
        login.ultimo_uso_em = agora_
        sessao.commit()
    return usuario


def usuario_logado(requisicao: Request, sessao: Banco, authorization: Annotated[str | None, Header()] = None,
                   x_atividade: Annotated[str | None, Header()] = None) -> Usuario:
    token = authorization.removeprefix("Bearer ").strip() if authorization else None
    # o painel manda X-Atividade quando a pessoa mexeu na tela; consultas automáticas não seguram a sessão
    atividade = x_atividade == "1" or requisicao.method != "GET"
    usuario = usuario_pelo_token(sessao, token, atividade)
    if usuario is None:
        raise HTTPException(401, "Faça login novamente")
    return usuario


def gestor(usuario: Annotated[Usuario, Depends(usuario_logado)]) -> Usuario:
    if usuario.perfil != Perfil.GESTOR:
        raise HTTPException(403, "Só a gestão pode fazer isso")
    return usuario


def exige(permissao: str):
    """Cria a dependência que só deixa passar quem tem a permissão (o administrador sempre tem)."""
    def verificar(usuario: Annotated[Usuario, Depends(usuario_logado)]) -> Usuario:
        if not tem_permissao(usuario, permissao):
            raise HTTPException(403, "Você não tem permissão para isso")
        return usuario
    return Annotated[Usuario, Depends(verificar)]


Logado = Annotated[Usuario, Depends(usuario_logado)]
Gestor = Annotated[Usuario, Depends(gestor)]
