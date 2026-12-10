"""Simulador de WhatsApp: testa o atendimento sem número real (canal SIMULADO)."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.dependencias import Banco, Logado
from app.esquemas import MensagemSaida, MensagemSimulador
from app.modelos import Canal, Contato, Conversa, Mensagem, TipoCanal, TipoMensagem
from app.servicos.atendimento import Atendimento

rotas = APIRouter(prefix="/api/simulador", tags=["simulador"])


@rotas.post("/mensagens", status_code=202)
def cliente_escreve(dados: MensagemSimulador, banco: Banco, _: Logado) -> dict:
    canal = banco.scalar(select(Canal).where(Canal.tipo == TipoCanal.SIMULADO))
    if canal is None:
        raise HTTPException(409, "O simulador está desligado nesta instalação")
    conversa = Atendimento(banco).receber(canal, dados.telefone, dados.nome, dados.texto.strip())
    return {"conversaId": conversa.id}


@rotas.get("/mensagens")
def mensagens_do_cliente(telefone: str, banco: Banco, _: Logado) -> list[MensagemSaida]:
    """O que aparece no celular do cliente: só entrada e saída, nunca notas internas."""
    consulta = (
        select(Mensagem).join(Conversa).join(Contato)
        .where(Contato.telefone == telefone, Mensagem.tipo.in_([TipoMensagem.ENTRADA, TipoMensagem.SAIDA]))
        .order_by(Mensagem.id).limit(300)
    )
    return [MensagemSaida.model_validate(m).model_copy(update={"autor": m.usuario.nome if m.usuario else None})
            for m in banco.scalars(consulta)]
