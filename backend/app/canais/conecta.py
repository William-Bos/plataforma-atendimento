from datetime import timedelta

import httpx
from sqlalchemy import select

from app.config import configuracao
from app.db import FabricaSessao
from app.modelos import Canal, Conversa, Empresa, Mensagem, TipoCanal
from app.relogio import agora
from app.servicos.atendimento import Atendimento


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


def enviar_pendentes() -> bool:
    if not configurado():
        return False
    with FabricaSessao() as banco:
        msg = banco.scalar(
            select(Mensagem).join(Conversa).join(Canal).where(
                Mensagem.envio_pendente.is_(True), Canal.tipo == TipoCanal.CONECTA, Canal.ativo,
            )
            .order_by(Mensagem.id).limit(1).with_for_update(of=Mensagem)
        )
        if msg is None:
            return False
        empresa = banco.scalar(select(Empresa))
        ultima = banco.scalar(
            select(Mensagem.enviada_em).where(Mensagem.enviada_em.is_not(None))
            .order_by(Mensagem.enviada_em.desc()).limit(1)
        )
        if ultima and agora() < ultima + timedelta(seconds=empresa.conecta_intervalo):
            return False
        conversa = banco.get(Conversa, msg.conversa_id)
        if not Atendimento(banco).pode_receber(conversa.canal, conversa.contato.telefone):
            msg.envio_pendente = False
            msg.entrega = "bloqueada"
            banco.commit()
            return True
        chamar("POST", "/enviar", json={
            "id": msg.id, "conta": conversa.canal.numero, "telefone": conversa.contato.telefone,
            "texto": msg.texto, "opcoes": msg.opcoes, "digitando": empresa.conecta_digitando,
        })
        msg.envio_pendente = False
        msg.enviada_em = agora()
        banco.commit()
        return True
