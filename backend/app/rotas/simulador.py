"""Simulador de WhatsApp: testa o atendimento sem número real (canal SIMULADO)."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.dependencias import Banco, Logado
from app.esquemas import MensagemSaida, MensagemSimulador, ReinicioSimulador
from app.modelos import Canal, Contato, Conversa, Fluxo, Mensagem, TipoCanal, TipoMensagem
from app.permissoes import tem_permissao
from app.servicos.atendimento import Atendimento

rotas = APIRouter(prefix="/api/simulador", tags=["simulador"])


@rotas.post("/mensagens", status_code=202)
def cliente_escreve(dados: MensagemSimulador, banco: Banco, usuario: Logado) -> dict:
    if dados.fluxo_id and not tem_permissao(usuario, "automacoes"):
        raise HTTPException(403, "Só a gestão pode testar rascunhos de automações")
    canal = banco.scalar(select(Canal).where(Canal.tipo == TipoCanal.SIMULADO))
    if canal is None:
        raise HTTPException(409, "O simulador está desligado nesta instalação")
    fluxo = banco.get(Fluxo, dados.fluxo_id) if dados.fluxo_id else None
    if dados.fluxo_id and fluxo is None:
        raise HTTPException(404, "Automação não encontrada")
    conversa = Atendimento(banco).receber(canal, dados.telefone, dados.nome, dados.texto.strip(), fluxo)
    return {"conversaId": conversa.id}


@rotas.post("/reiniciar", status_code=204)
def reiniciar(dados: ReinicioSimulador, banco: Banco, _: Logado) -> None:
    """Fecha a conversa aberta deste número para testar de novo do começo."""
    Atendimento(banco).reiniciar_simulacao(dados.telefone)


@rotas.get("/mensagens")
def mensagens_do_cliente(telefone: str, banco: Banco, _: Logado) -> list[MensagemSaida]:
    """O que aparece no celular do cliente: só entrada e saída, nunca notas internas."""
    consulta = (
        select(Mensagem).join(Conversa).join(Contato).join(Canal)
        .where(Contato.telefone == telefone, Canal.tipo == TipoCanal.SIMULADO,
               Mensagem.tipo.in_([TipoMensagem.ENTRADA, TipoMensagem.SAIDA]))
        .order_by(Mensagem.id).limit(300)
    )
    return [MensagemSaida.model_validate(m).model_copy(update={"autor": m.usuario.nome if m.usuario else None})
            for m in banco.scalars(consulta)]
