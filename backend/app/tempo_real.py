"""Avisos em tempo real para o painel e o simulador, via WebSocket.

Os serviços são síncronos (rodam em threads); `publicar` agenda o envio no laço do servidor.
"""

import asyncio
import contextlib
from dataclasses import dataclass, field
from functools import lru_cache

from fastapi import WebSocket
from redis import Redis
from redis.asyncio import Redis as RedisAssincrono
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from app.config import configuracao

CANAL_AVISOS = "plataforma:avisos"
TIPOS_AVISO = {"conversa", "mensagem", "equipe"}


@dataclass
class _Cliente:
    ws: WebSocket
    usuario_id: int | None  # None = simulador
    perfil: str | None


@dataclass
class CentralTempoReal:
    clientes: list[_Cliente] = field(default_factory=list)
    laco: asyncio.AbstractEventLoop | None = None

    async def entrar(self, ws: WebSocket, usuario_id: int | None, perfil: str | None) -> _Cliente:
        self.laco = asyncio.get_running_loop()
        cliente = _Cliente(ws, usuario_id, perfil)
        self.clientes.append(cliente)
        return cliente

    def sair(self, cliente: _Cliente) -> None:
        with contextlib.suppress(ValueError):
            self.clientes.remove(cliente)

    def publicar(self, evento: dict) -> None:
        if self.laco is None or not self.clientes:
            return
        try:
            em_execucao = asyncio.get_running_loop()
        except RuntimeError:
            em_execucao = None
        if em_execucao is self.laco:
            self.laco.create_task(self._enviar(evento))
        else:
            asyncio.run_coroutine_threadsafe(self._enviar(evento), self.laco)

    async def _enviar(self, evento: dict) -> None:
        for cliente in list(self.clientes):
            try:
                await cliente.ws.send_json(evento)
            except Exception:  # conexão caiu; sai da lista
                self.sair(cliente)


central = CentralTempoReal()


@lru_cache
def _publicador(url: str) -> Redis:
    return Redis.from_url(url, socket_timeout=1, socket_connect_timeout=1, retry=Retry(NoBackoff(), 0))


def avisar(evento: dict) -> None:
    """Distribui o aviso sem depender do Redis para concluir a operação no banco."""
    url = configuracao().redis_url
    if url:
        try:
            _publicador(url).publish(CANAL_AVISOS, evento["tipo"])
            return
        except RedisError:
            pass
    central.publicar(evento)


async def ouvir_avisos(url: str) -> None:
    while True:
        try:
            async with (
                RedisAssincrono.from_url(url, socket_connect_timeout=2, decode_responses=True) as redis,
                redis.pubsub() as canal,
            ):
                await canal.subscribe(CANAL_AVISOS)
                async for mensagem in canal.listen():
                    if mensagem["type"] == "subscribe":
                        central.publicar({"tipo": "recarregar"})
                    elif mensagem["type"] == "message" and mensagem["data"] in TIPOS_AVISO:
                        central.publicar({"tipo": mensagem["data"]})
        except RedisError:
            await asyncio.sleep(2)
