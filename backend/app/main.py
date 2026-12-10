from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import configuracao
from app.db import FabricaSessao
from app.dependencias import usuario_pelo_token
from app.rotas import acesso, cadastros, conversas, equipe, simulador
from app.servicos.atendimento import ErroAtendimento
from app.tempo_real import central

app = FastAPI(title="Plataforma de atendimento", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=configuracao().origens_cors.split(","),
                   allow_methods=["*"], allow_headers=["*"])

for modulo in (acesso, equipe, conversas, cadastros, simulador):
    app.include_router(modulo.rotas)


@app.exception_handler(ErroAtendimento)
def erro_atendimento(_: Request, erro: ErroAtendimento) -> JSONResponse:
    return JSONResponse({"detail": erro.mensagem}, status_code=erro.status)


@app.get("/api/saude")
def saude() -> dict:
    return {"ok": True}


@app.websocket("/api/ws")
async def tempo_real(ws: WebSocket, token: str = "") -> None:
    with FabricaSessao() as sessao:
        usuario = usuario_pelo_token(sessao, token)
        dados = (usuario.id, usuario.perfil) if usuario else None
    if dados is None:
        await ws.close(code=4401)
        return
    await ws.accept()
    cliente = await central.entrar(ws, *dados)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        central.sair(cliente)
