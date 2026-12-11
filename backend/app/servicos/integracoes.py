import hashlib
import hmac
import json
from datetime import timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import configuracao
from app.db import FabricaSessao
from app.modelos import EntregaIntegracao, Integracao
from app.relogio import agora
from app.servicos.destinos import endereco_autorizado
from app.servicos.ia import ErroIA, decifrar_chave


def registrar_eventos(banco: Session, eventos: list[dict]) -> None:
    if not eventos:
        return
    destinos = banco.scalars(select(Integracao.id).where(Integracao.ativo, Integracao.url.is_not(None)))
    for destino in destinos:
        banco.add_all(EntregaIntegracao(integracao_id=destino, evento=evento) for evento in eventos)


def _enviar(integracao: Integracao, entrega: EntregaIntegracao) -> str:
    if not integracao.ativo or not integracao.url or not integracao.segredo_cifrado:
        return "cancelada"
    try:
        url = endereco_autorizado(integracao.url, configuracao().integracoes_origens)
        segredo = decifrar_chave(integracao.segredo_cifrado, "webhook")
    except (httpx.RequestError, ErroIA):
        return "falhou"
    horario = str(int(agora().timestamp()))
    corpo = json.dumps({"id": entrega.id, **entrega.evento}, ensure_ascii=False, separators=(",", ":")).encode()
    assinatura = hmac.new(segredo.encode(), horario.encode() + b"." + corpo, hashlib.sha256).hexdigest()
    try:
        with (
            httpx.Client(timeout=8, trust_env=False, follow_redirects=False) as cliente,
            cliente.stream("POST", url, content=corpo, headers={
                "Content-Type": "application/json", "X-Plataforma-Evento": str(entrega.id),
                "X-Plataforma-Tempo": horario, "X-Plataforma-Assinatura": "sha256=" + assinatura,
            }) as resposta,
        ):
            if resposta.is_success:
                return "entregue"
            return "pendente" if resposta.status_code == 429 or resposta.status_code >= 500 else "falhou"
    except httpx.HTTPError:
        return "pendente"


def enviar_pendente() -> None:
    with FabricaSessao() as banco:
        entrega = banco.scalar(select(EntregaIntegracao).where(
            EntregaIntegracao.estado == "pendente", EntregaIntegracao.proxima_tentativa <= agora(),
        ).order_by(EntregaIntegracao.proxima_tentativa, EntregaIntegracao.id)
        .limit(1).with_for_update(skip_locked=True))
        if entrega is None:
            return
        integracao = banco.get(Integracao, entrega.integracao_id)
        entrega.tentativas += 1
        entrega.estado = _enviar(integracao, entrega)
        if entrega.estado == "pendente":
            if entrega.tentativas >= 6:
                entrega.estado = "falhou"
            else:
                entrega.proxima_tentativa = agora() + timedelta(seconds=15 * 2 ** (entrega.tentativas - 1))
        banco.commit()
