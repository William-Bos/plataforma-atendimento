from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import Field
from sqlalchemy import and_, select

from app.dependencias import Banco, exige
from app.esquemas import Modelo
from app.modelos import Contato, HorarioAgenda, ReservaAgenda
from app.relogio import agora
from app.servicos import agenda
from app.servicos.atendimento import Atendimento

rotas = APIRouter(prefix="/api/agenda", tags=["agenda"])
Acesso = exige("agenda")


class NovoHorario(Modelo):
    recurso: str = Field(min_length=1, max_length=100)
    inicio_local: datetime
    duracao: int = Field(ge=5, le=480)


class Reagendamento(Modelo):
    horario_id: int


class HorarioSaida(Modelo):
    id: int
    recurso: str
    inicio: datetime
    fim: datetime
    reserva_id: int | None = None
    contato: str | None = None


@rotas.get("/horarios")
def horarios(banco: Banco, _: Acesso) -> list[HorarioSaida]:
    consulta = select(HorarioAgenda, ReservaAgenda.id, Contato.nome).outerjoin(
        ReservaAgenda, and_(ReservaAgenda.horario_id == HorarioAgenda.id, ReservaAgenda.cancelada_em.is_(None)),
    ).outerjoin(Contato, Contato.id == ReservaAgenda.contato_id).where(
        HorarioAgenda.ativo, HorarioAgenda.fim > agora(),
    ).order_by(HorarioAgenda.inicio).limit(300)
    return [
        HorarioSaida.model_validate(horario).model_copy(update={"reserva_id": reserva, "contato": contato})
        for horario, reserva, contato in banco.execute(consulta)
    ]


@rotas.post("/horarios", status_code=201)
def criar_horario(dados: NovoHorario, banco: Banco, _: Acesso) -> HorarioSaida:
    recurso = dados.recurso.strip()
    if not recurso:
        raise HTTPException(422, "Informe o recurso ou serviço da agenda.")
    try:
        empresa = Atendimento(banco).empresa()
        horario = agenda.criar_horario(banco, recurso, dados.inicio_local, dados.duracao, empresa.fuso)
        banco.commit()
        return HorarioSaida.model_validate(horario)
    except agenda.ErroAgenda as erro:
        raise HTTPException(422, str(erro)) from erro


@rotas.delete("/horarios/{codigo}", status_code=204)
def bloquear_horario(codigo: int, banco: Banco, _: Acesso) -> None:
    horario = banco.get(HorarioAgenda, codigo, with_for_update=True)
    if horario is None:
        raise HTTPException(404, "Horário não encontrado")
    reserva = banco.scalar(select(ReservaAgenda.id).where(
        ReservaAgenda.horario_id == horario.id, ReservaAgenda.cancelada_em.is_(None),
    ))
    if reserva:
        raise HTTPException(409, "Cancele ou reagende a reserva antes de retirar o horário.")
    horario.ativo = False
    banco.commit()


@rotas.delete("/reservas/{codigo}", status_code=204)
def cancelar(codigo: int, banco: Banco, _: Acesso) -> None:
    reserva = banco.get(ReservaAgenda, codigo, with_for_update=True)
    if reserva is None:
        raise HTTPException(404, "Reserva não encontrada")
    if reserva.cancelada_em is None:
        reserva.cancelada_em = agora()
        banco.commit()


@rotas.put("/reservas/{codigo}", status_code=204)
def reagendar(codigo: int, dados: Reagendamento, banco: Banco, _: Acesso) -> None:
    try:
        agenda.reagendar(banco, codigo, dados.horario_id)
        banco.commit()
    except agenda.ErroAgenda as erro:
        raise HTTPException(409, str(erro)) from erro
