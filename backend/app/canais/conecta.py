import httpx
from sqlalchemy import select

from app.config import configuracao
from app.db import FabricaSessao
from app.modelos import Conversa, Mensagem


def configurado() -> bool:
    config = configuracao()
    return bool(config.conecta_url and config.conecta_token)


def chamar(metodo: str, caminho: str, **dados) -> dict:
    config = configuracao()
    resposta = httpx.request(
        metodo, config.conecta_url + caminho,
        headers={"Authorization": f"Bearer {config.conecta_token}"}, timeout=10, **dados,
    )
    resposta.raise_for_status()
    return resposta.json()


def enviar_pendentes() -> None:
    if not configurado():
        return
    with FabricaSessao() as banco:
        msg = banco.scalar(
            select(Mensagem).where(Mensagem.envio_pendente.is_(True))
            .order_by(Mensagem.id).limit(1).with_for_update(of=Mensagem)
        )
        if msg is None:
            return
        conversa = banco.get(Conversa, msg.conversa_id)
        chamar("POST", "/enviar", json={
            "id": msg.id, "conta": conversa.canal.numero, "telefone": conversa.contato.telefone,
            "texto": msg.texto, "opcoes": msg.opcoes,
        })
        msg.envio_pendente = False
        banco.commit()
