import asyncio
import contextlib
import logging

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import configuracao
from app.db import FabricaSessao
from app.dependencias import usuario_pelo_token
from app.rotas import (
    acesso,
    agenda,
    aprendizado,
    cadastros,
    campanhas,
    conecta,
    conhecimento,
    conversas,
    equipe,
    fluxos,
    ia,
    integracoes,
    licenca,
    oficial,
    relatorios,
    simulador,
)
from app.servicos.atendimento import ErroAtendimento
from app.servicos.licenca import operacao_liberada
from app.tempo_real import central, ouvir_avisos
from app.trabalhador import executar_tarefas


@contextlib.asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    config = configuracao()
    tarefas = []
    if config.tarefas_na_api:
        tarefas.append(asyncio.create_task(executar_tarefas()))
    if config.redis_url:
        tarefas.append(asyncio.create_task(ouvir_avisos(config.redis_url)))
    try:
        yield
    finally:
        for tarefa in tarefas:
            tarefa.cancel()
        await asyncio.gather(*tarefas, return_exceptions=True)


app = FastAPI(
    title="Plataforma de atendimento", version="0.1.0", lifespan=ciclo_de_vida,
    # a documentação da API só aparece se a instalação pedir (EXPOR_DOCS=true): em produção fica fechada
    docs_url="/api/docs" if configuracao().expor_docs else None,
    redoc_url=None,
    openapi_url="/api/openapi.json" if configuracao().expor_docs else None,
)
app.add_middleware(CORSMiddleware, allow_origins=configuracao().origens_cors.split(","),
                   allow_methods=["*"], allow_headers=["*"])

for modulo in (
    acesso, agenda, aprendizado, cadastros, campanhas, conecta, conhecimento, conversas,
    equipe, fluxos, ia, integracoes, licenca, oficial, relatorios, simulador,
):
    app.include_router(modulo.rotas)


@app.middleware("http")
async def verificar_licenca(requisicao: Request, seguir):
    caminho = requisicao.url.path.rstrip("/")
    if (
        configuracao().licenca_chave_publica
        and caminho.startswith("/api/")
        and requisicao.method in {"POST", "PUT", "PATCH", "DELETE"}
        and caminho not in {"/api/login", "/api/sair", "/api/instalacao", "/api/licenca"}
    ):
        edicao = next((nome for nome in ("conecta", "oficial") if caminho.startswith(f"/api/{nome}/")), None)
        if not await asyncio.to_thread(operacao_liberada, edicao):
            return JSONResponse({"detail": "A operação requer uma licença ativa para esta edição."}, status_code=402)
    return await seguir(requisicao)


@app.middleware("http")
async def cabecalhos_de_seguranca(requisicao: Request, seguir):
    try:
        resposta = await seguir(requisicao)
    except Exception:
        # nunca devolve detalhes internos (caminhos, SQL, variáveis) ao navegador
        logging.getLogger("plataforma").exception("Erro interno em %s", requisicao.url.path)
        resposta = JSONResponse({"detail": "Erro interno. Tente novamente."}, status_code=500)
    resposta.headers.setdefault("X-Content-Type-Options", "nosniff")
    resposta.headers.setdefault("Cache-Control", "no-store")
    return resposta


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
        usuario = usuario_pelo_token(sessao, token, False) if len(token) <= 128 else None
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
