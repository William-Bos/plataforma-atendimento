"""Executa tarefas persistidas no PostgreSQL."""

import asyncio
import logging

import httpx

from app.canais import oficial
from app.canais.conecta import enviar_pendentes
from app.db import FabricaSessao
from app.servicos import campanhas
from app.servicos.atendimento import Atendimento
from app.servicos.conhecimento import indexar_pendentes
from app.servicos.fluxos import retomar_esperas
from app.servicos.integracoes import enviar_pendente as entregar_webhook
from app.servicos.licenca import operacao_liberada
from app.tempo_real import avisar

registro = logging.getLogger(__name__)


def _retomar_esperas() -> None:
    if not operacao_liberada():
        return
    with FabricaSessao() as sessao:
        retomar_esperas(Atendimento(sessao))


def _enviar_pendentes() -> None:
    if operacao_liberada("conecta") and enviar_pendentes():
        avisar({"tipo": "mensagem"})


def _indexar_pendentes() -> None:
    if operacao_liberada():
        indexar_pendentes()


def _enviar_oficial() -> None:
    if operacao_liberada("oficial") and oficial.enviar_pendente():
        avisar({"tipo": "mensagem"})


def _entregar_webhook() -> None:
    if operacao_liberada():
        entregar_webhook()


def _programar_campanhas() -> None:
    if operacao_liberada() and campanhas.avancar():
        avisar({"tipo": "conversa"})


async def _repetir(nome, executar, intervalo) -> None:
    while True:
        try:
            await asyncio.to_thread(executar)
        except httpx.HTTPError:
            await asyncio.sleep(5)
        except Exception:
            registro.error("Falha na tarefa %s. A próxima rodada tentará novamente.", nome)
            await asyncio.sleep(5)
        await asyncio.sleep(intervalo)


async def executar_tarefas() -> None:
    async with asyncio.TaskGroup() as grupo:
        grupo.create_task(_repetir("retomar esperas", _retomar_esperas, 5))
        grupo.create_task(_repetir("despachar mensagens", _enviar_pendentes, 1))
        grupo.create_task(_repetir("despachar mensagens oficiais", _enviar_oficial, 1))
        grupo.create_task(_repetir("indexar conhecimento", _indexar_pendentes, 5))
        grupo.create_task(_repetir("entregar webhook", _entregar_webhook, 2))
        grupo.create_task(_repetir("programar campanhas", _programar_campanhas, 1))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(executar_tarefas())
