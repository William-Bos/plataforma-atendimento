import asyncio
import contextlib

import httpx
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.canais.conecta import enviar_pendentes
from app.config import configuracao
from app.db import FabricaSessao
from app.dependencias import usuario_pelo_token
from app.rotas import acesso, cadastros, conecta, conversas, equipe, fluxos, simulador
from app.servicos import fluxos as motor_fluxos
from app.servicos.atendimento import Atendimento, ErroAtendimento
from app.tempo_real import central


def _retomar_esperas() -> None:
    with FabricaSessao() as sessao:
        motor_fluxos.retomar_esperas(Atendimento(sessao))


async def _laco_de_esperas() -> None:
    """Retoma as automações cuja espera terminou (a cada 5 s)."""
    while True:
        await asyncio.sleep(5)
        with contextlib.suppress(Exception):  # um erro numa rodada não derruba as próximas
            await asyncio.to_thread(_retomar_esperas)


async def _laco_de_envios() -> None:
    while True:
        try:
            if await asyncio.to_thread(enviar_pendentes):
                central.publicar({"tipo": "mensagem"})
        except httpx.HTTPError:
            await asyncio.sleep(5)
        await asyncio.sleep(1)


@contextlib.asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    tarefa = asyncio.create_task(_laco_de_esperas())
    envios = asyncio.create_task(_laco_de_envios())
    try:
        yield
    finally:
        tarefa.cancel()
        envios.cancel()


app = FastAPI(title="Plataforma de atendimento", version="0.1.0", lifespan=ciclo_de_vida)
app.add_middleware(CORSMiddleware, allow_origins=configuracao().origens_cors.split(","),
                   allow_methods=["*"], allow_headers=["*"])

for modulo in (acesso, equipe, conversas, cadastros, fluxos, simulador, conecta):
    app.include_router(modulo.rotas)


@app.exception_handler(ErroAtendimento)
def erro_atendimento(_: Request, erro: ErroAtendimento) -> JSONResponse:
    return JSONResponse({"detail": erro.mensagem}, status_code=erro.status)


@app.get("/api/saude")
def saude() -> dict:
    return {"ok": True}


@app.websocket("/api/ws")
async def tempo_real(ws: WebSocket) -> None:
    await ws.accept()
    try:
        mensagem = await asyncio.wait_for(ws.receive(), timeout=5)
    except TimeoutError:
        await ws.close(code=4401)
        return
    if mensagem["type"] == "websocket.disconnect":
        return
    token = mensagem.get("text") or ""
    with FabricaSessao() as sessao:
        usuario = usuario_pelo_token(sessao, token) if len(token) <= 128 else None
        dados = (usuario.id, usuario.perfil) if usuario else None
    if dados is None:
        await ws.close(code=4401)
        return
    cliente = await central.entrar(ws, *dados)
    try:
        await ws.send_json({"tipo": "conectado"})
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        central.sair(cliente)
