"""Avisos em tempo real para o painel e o simulador, via WebSocket.

Os serviços são síncronos (rodam em threads); `publicar` agenda o envio no laço do servidor.
"""

import asyncio
import contextlib
from dataclasses import dataclass, field

from fastapi import WebSocket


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
