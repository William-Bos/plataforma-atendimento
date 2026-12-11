from typing import Protocol

from app.modelos import Canal


class CanalWhatsApp(Protocol):
    """Envia mensagens para o WhatsApp do contato. Cada edição tem a sua implementação."""

    def enviar(self, canal: Canal, telefone: str, texto: str, opcoes: list[dict] | None = None) -> None: ...


class CanalSimulado:
    """Canal de teste: a mensagem fica só no banco e aparece no simulador do painel."""

    def enviar(self, canal: Canal, telefone: str, texto: str, opcoes: list[dict] | None = None) -> None:
        return None


_canais: dict[str, CanalWhatsApp] = {"SIMULADO": CanalSimulado()}


def registrar_canal(tipo: str, implementacao: CanalWhatsApp) -> None:
    _canais[tipo] = implementacao


def canal_para(canal: Canal) -> CanalWhatsApp:
    try:
        return _canais[canal.tipo]
    except KeyError as erro:
        raise RuntimeError(f"Canal {canal.tipo} não está disponível nesta instalação") from erro
