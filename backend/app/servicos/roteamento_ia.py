from dataclasses import dataclass
from time import perf_counter

from sqlalchemy.orm import Session

from app.modelos import AssistenteIA
from app.servicos import ia


@dataclass(frozen=True)
class ResultadoIA:
    resposta: ia.RespostaIA
    modelo: str
    provedor: str
    reserva: bool
    duracao_ms: int

    def metricas(self) -> dict:
        return {
            "modelo": self.modelo, "provedor": self.provedor, "reserva": self.reserva,
            "duracao_ms": self.duracao_ms, "tokens_entrada": self.resposta.tokens_entrada,
            "tokens_saida": self.resposta.tokens_saida,
        }


def gerar(banco: Session, assistente: AssistenteIA, pergunta: str, **contexto) -> ResultadoIA:
    inicio = perf_counter()
    atendente = assistente
    try:
        resposta = ia.responder(assistente, pergunta, **contexto)
    except ia.ErroIA as erro:
        if erro.status not in (429, 502, 503, 504) or not assistente.reserva_id:
            raise
        reserva = banco.get(AssistenteIA, assistente.reserva_id)
        if reserva is None or reserva.id == assistente.id:
            raise
        atendente = reserva
        resposta = ia.responder(reserva, pergunta, **contexto)
    return ResultadoIA(
        resposta, atendente.modelo, atendente.provedor, atendente.id != assistente.id,
        round((perf_counter() - inicio) * 1000),
    )
