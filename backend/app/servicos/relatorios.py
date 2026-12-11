from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modelos import Canal, Conversa, Empresa, EstadoConversa, EventoConversa, Mensagem, TipoCanal, TipoMensagem

MILHAO = 1_000_000


def _atendimento(banco: Session, inicio: datetime, fim: datetime) -> dict:
    entrada = (
        select(func.min(Mensagem.criada_em)).where(
            Mensagem.conversa_id == Conversa.id, Mensagem.tipo == TipoMensagem.ENTRADA,
        )
        .correlate(Conversa).scalar_subquery()
    )
    resposta = (
        select(func.min(Mensagem.criada_em)).where(
            Mensagem.conversa_id == Conversa.id, Mensagem.tipo == TipoMensagem.SAIDA,
            Mensagem.origem == "atendente", Mensagem.criada_em >= entrada,
        ).correlate(Conversa).scalar_subquery()
    )
    canal_real = Canal.tipo != TipoCanal.SIMULADO
    media = banco.scalar(select(func.avg(func.extract("epoch", resposta - entrada))).select_from(Conversa)
                         .join(Canal).where(canal_real, entrada >= inicio, entrada < fim, resposta.is_not(None)))
    usou_ia = select(EventoConversa.id).where(
        EventoConversa.conversa_id == Conversa.id, EventoConversa.tipo == "ia_respondeu",
    ).exists()
    humano = select(EventoConversa.id).where(
        EventoConversa.conversa_id == Conversa.id, EventoConversa.para_estado == EstadoConversa.HUMANO,
    ).exists()
    fechadas = select(func.count()).select_from(Conversa).join(Canal).where(
        canal_real, Conversa.encerrada_em >= inicio, Conversa.encerrada_em < fim,
    )
    return {
        "conversas_entraram": banco.scalar(select(func.count()).select_from(Conversa).join(Canal).where(
            canal_real, entrada >= inicio, entrada < fim,
        )),
        "conversas_encerradas": banco.scalar(fechadas),
        "resolvidas_ia": banco.scalar(fechadas.where(usou_ia, ~humano)),
        "primeira_resposta_segundos": round(media, 1) if media is not None else None,
    }


def _consumo_ia(banco: Session, tarifas: dict, inicio: datetime, fim: datetime) -> list[dict]:
    detalhe = EventoConversa.detalhe
    provedor, modelo = detalhe["provedor"].as_string(), detalhe["modelo"].as_string()
    entrada, saida = detalhe["tokens_entrada"].as_integer(), detalhe["tokens_saida"].as_integer()
    consulta = select(
        provedor, modelo, func.count(), func.sum(entrada), func.sum(saida), func.count(entrada), func.count(saida),
    ).where(
        EventoConversa.criado_em >= inicio, EventoConversa.criado_em < fim,
        EventoConversa.tipo.in_(["ia_respondeu", "ia_copiloto"]), modelo.is_not(None), provedor.is_not(None),
    ).group_by(provedor, modelo).order_by(provedor, modelo)
    itens = []
    for prov, mod, total, tokens_entrada, tokens_saida, medidos_entrada, medidos_saida in banco.execute(consulta):
        chave = f"{prov}:{mod}"
        tarifa = tarifas.get(chave)
        custo = None
        if tarifa is not None and total == medidos_entrada == medidos_saida:
            custo = (tokens_entrada * Decimal(tarifa["entrada"]) + tokens_saida * Decimal(tarifa["saida"])) / MILHAO
        itens.append({
            "chave": chave, "provedor": prov, "modelo": mod, "execucoes": total,
            "tokens_entrada": tokens_entrada, "tokens_saida": tokens_saida, "custo_estimado": custo, "tarifa": tarifa,
        })
    return itens


def _consumo_whatsapp(banco: Session, tarifas: dict, inicio: datetime, fim: datetime) -> list[dict]:
    consulta = select(Mensagem.categoria_cobrada, func.count()).where(
        Mensagem.categoria_cobrada.is_not(None), Mensagem.criada_em >= inicio, Mensagem.criada_em < fim,
    ).group_by(Mensagem.categoria_cobrada).order_by(Mensagem.categoria_cobrada)
    return [{
        "categoria": categoria, "quantidade": quantidade, "tarifa": tarifas.get(categoria),
        "custo_estimado": quantidade * Decimal(tarifas[categoria]) if categoria in tarifas else None,
    } for categoria, quantidade in banco.execute(consulta)]


def consultar(banco: Session, empresa: Empresa, inicio: date, fim: date) -> dict:
    zona = ZoneInfo(empresa.fuso)
    de = datetime.combine(inicio, time.min, zona)
    ate = datetime.combine(fim + timedelta(days=1), time.min, zona)
    tarifas = empresa.tarifas_relatorios
    return {
        **_atendimento(banco, de, ate),
        "ia": _consumo_ia(banco, tarifas.get("ia", {}), de, ate),
        "whatsapp": _consumo_whatsapp(banco, tarifas.get("whatsapp", {}), de, ate),
    }
