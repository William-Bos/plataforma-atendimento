"""Relógio único do sistema, trocável nos testes."""

from datetime import UTC, datetime


class Relogio:
    def agora(self) -> datetime:
        return datetime.now(UTC)


relogio = Relogio()


def agora() -> datetime:
    return relogio.agora()
