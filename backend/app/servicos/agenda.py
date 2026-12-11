from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modelos import HorarioAgenda, ReservaAgenda
from app.relogio import agora


class ErroAgenda(Exception):
    pass


def criar_horario(banco: Session, recurso: str, inicio_local: datetime, duracao: int, fuso: str) -> HorarioAgenda:
    if inicio_local.tzinfo is not None:
        raise ErroAgenda("Informe o horário local da empresa.")
    zona = ZoneInfo(fuso)
    candidatos = {inicio_local.replace(tzinfo=zona, fold=fold).astimezone(UTC) for fold in (0, 1)}
    if len(candidatos) != 1:
        raise ErroAgenda("Escolha um horário local sem mudança de fuso.")
    inicio = candidatos.pop()
    fim = inicio + timedelta(minutes=duracao)
    if inicio <= agora():
        raise ErroAgenda("O horário precisa estar no futuro.")
    banco.execute(select(func.pg_advisory_xact_lock(func.hashtextextended("agenda:" + recurso.casefold(), 0))))
    conflito = banco.scalar(select(HorarioAgenda.id).where(
        func.lower(HorarioAgenda.recurso) == recurso.lower(),
        HorarioAgenda.ativo, HorarioAgenda.inicio < fim, HorarioAgenda.fim > inicio,
    ).limit(1))
    if conflito is not None:
        raise ErroAgenda("Já existe um horário sobreposto para este recurso.")
    horario = HorarioAgenda(recurso=recurso, inicio=inicio, fim=fim)
    banco.add(horario)
    return horario


def disponiveis(banco: Session, recurso: str = "", limite: int = 5) -> list[HorarioAgenda]:
    reservado = select(ReservaAgenda.id).where(
        ReservaAgenda.horario_id == HorarioAgenda.id, ReservaAgenda.cancelada_em.is_(None),
    ).exists()
    consulta = select(HorarioAgenda).where(
        HorarioAgenda.ativo, HorarioAgenda.inicio > agora(), ~reservado,
    ).order_by(HorarioAgenda.inicio, HorarioAgenda.id).limit(limite)
    if recurso:
        consulta = consulta.where(func.lower(HorarioAgenda.recurso) == recurso.lower())
    return list(banco.scalars(consulta))


def _livre(banco: Session, horario: HorarioAgenda | None) -> HorarioAgenda:
    if horario is None or not horario.ativo or horario.inicio <= agora():
        raise ErroAgenda("O horário escolhido não está disponível.")
    ocupado = banco.scalar(select(ReservaAgenda.id).where(
        ReservaAgenda.horario_id == horario.id, ReservaAgenda.cancelada_em.is_(None),
    ))
    if ocupado is not None:
        raise ErroAgenda("O horário escolhido já foi reservado.")
    return horario


def reservar(banco: Session, horario_id: int, contato_id: int, conversa_id: int) -> ReservaAgenda:
    horario = _livre(banco, banco.get(HorarioAgenda, horario_id, with_for_update=True))
    reserva = ReservaAgenda(horario_id=horario.id, contato_id=contato_id, conversa_id=conversa_id)
    banco.add(reserva)
    return reserva


def reagendar(banco: Session, reserva_id: int, destino_id: int) -> ReservaAgenda:
    reserva = banco.get(ReservaAgenda, reserva_id, with_for_update=True)
    if reserva is None or reserva.cancelada_em is not None:
        raise ErroAgenda("Reserva ativa não encontrada.")
    horarios = {horario.id: horario for horario in banco.scalars(
        select(HorarioAgenda).where(HorarioAgenda.id.in_([reserva.horario_id, destino_id]))
        .order_by(HorarioAgenda.id).with_for_update()
    )}
    if reserva.horario_id != destino_id:
        reserva.horario_id = _livre(banco, horarios.get(destino_id)).id
    return reserva
