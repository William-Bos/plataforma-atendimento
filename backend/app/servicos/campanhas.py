"""Seleção de destinatários e programação da fila de campanhas."""

import csv
import io
import re
from datetime import timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db import FabricaSessao
from app.modelos import (
    Campanha,
    Canal,
    Contato,
    Conversa,
    DestinoCampanha,
    Empresa,
    EstadoConversa,
    Mensagem,
    TipoCanal,
    TipoMensagem,
)
from app.relogio import agora
from app.servicos.licenca import operacao_liberada
from app.servicos.seguranca_conta import neutralizar_formula


class ErroCampanha(Exception):
    pass


def importar(conteudo: str) -> tuple[list[dict], dict]:
    texto = conteudo.lstrip("\ufeff")
    primeira = texto.splitlines()[0] if texto else ""
    delimitador = ";" if primeira.count(";") > primeira.count(",") else ","
    planilha = csv.DictReader(io.StringIO(texto), delimiter=delimitador, strict=True)
    aceitos, bloqueados = {}, set()
    rejeitados = {"invalidos": 0, "semConsentimento": 0, "duplicados": 0}
    try:
        colunas = {"telefone", "nome", "consentimento", "origem"}
        if not colunas.issubset(planilha.fieldnames or []):
            raise ErroCampanha("O CSV precisa das colunas telefone, nome, consentimento e origem.")
        for i, linha in enumerate(planilha):
            if i >= 500:
                raise ErroCampanha("Importe no máximo 500 linhas por campanha.")
            telefone_raw = (linha.get("telefone") or "").strip()
            if not re.fullmatch(r"\+?[0-9 ().-]{8,30}", telefone_raw):
                rejeitados["invalidos"] += 1
                continue
            telefone = re.sub(r"[^0-9]", "", telefone_raw)
            if not 11 <= len(telefone) <= 15 or telefone.startswith("0"):
                rejeitados["invalidos"] += 1
                continue
            origem = (linha.get("origem") or "").strip()
            if (linha.get("consentimento") or "").strip().casefold() != "sim" or not origem:
                bloqueados.add(telefone)
                aceitos.pop(telefone, None)
                rejeitados["semConsentimento"] += 1
                continue
            if telefone in bloqueados:
                rejeitados["semConsentimento"] += 1
                continue
            if telefone in aceitos:
                rejeitados["duplicados"] += 1
                continue
            aceitos[telefone] = {
                "telefone": telefone, "nome": neutralizar_formula((linha.get("nome") or "").strip()[:120]),
                "origem_consentimento": origem[:240],
            }
    except csv.Error as erro:
        raise ErroCampanha("Não foi possível ler o CSV. Confira as colunas e as aspas.") from erro
    return list(aceitos.values()), rejeitados


def pendente_liberada():
    suspensa = select(DestinoCampanha.id).join(Campanha).where(
        DestinoCampanha.mensagem_id == Mensagem.id, Campanha.estado != "ativa",
    ).exists()
    return ~suspensa


def campanha_da_mensagem(banco: Session, mensagem_id: int) -> Campanha | None:
    return banco.scalar(select(Campanha).join(DestinoCampanha).where(DestinoCampanha.mensagem_id == mensagem_id))


def liberar_proximo(banco: Session, campanha: Campanha | None) -> None:
    if campanha:
        campanha.proximo_envio = agora() + timedelta(seconds=campanha.intervalo)


def _contato(banco: Session, destino: DestinoCampanha) -> Contato:
    banco.execute(select(func.pg_advisory_xact_lock(func.hashtextextended("contato:" + destino.telefone, 0))))
    contato = banco.scalar(select(Contato).where(Contato.telefone == destino.telefone))
    if contato is None:
        contato = Contato(telefone=destino.telefone, nome=destino.nome or destino.telefone)
        banco.add(contato)
        banco.flush()
    return contato


def permitido(empresa: Empresa, telefone: str) -> bool:
    from app.servicos.fluxos import mesmo_numero

    return not empresa.modo_teste or any(mesmo_numero(telefone, numero) for numero in empresa.numeros_teste)


def _texto(texto: str, contato: Contato) -> str:
    return texto.replace("{{nome}}", contato.nome)


def _programar(banco: Session, campanha: Campanha, destino: DestinoCampanha) -> None:
    empresa = banco.scalar(select(Empresa))
    if empresa is None or not permitido(empresa, destino.telefone):
        destino.estado = "ignorado"
        return
    contato = _contato(banco, destino)
    if contato.marketing_bloqueado:
        destino.estado = "ignorado"
        return
    conversa = banco.scalar(select(Conversa).where(
        Conversa.canal_id == campanha.canal_id, Conversa.contato_id == contato.id,
        Conversa.estado != EstadoConversa.ENCERRADA,
    ).with_for_update())
    if conversa is None:
        conversa = Conversa(contato_id=contato.id, canal_id=campanha.canal_id, estado=EstadoConversa.BOT)
        banco.add(conversa)
        banco.flush()
    modelo = campanha.modelo or {}
    envio = Mensagem(conversa_id=conversa.id, tipo=TipoMensagem.SAIDA, texto=_texto(campanha.texto, contato),
                     origem="campanha", envio_pendente=True)
    if modelo:
        envio.modelo_envio = {"name": modelo["nome"], "language": {"code": modelo["idioma"]}}
    conversa.ultima_mensagem_em = agora()
    banco.add(envio)
    banco.flush()
    destino.mensagem_id, destino.estado = envio.id, "programado"


def avancar() -> bool:
    with FabricaSessao() as banco:
        trabalho_em_andamento = select(DestinoCampanha.id).join(Mensagem).where(
            DestinoCampanha.campanha_id == Campanha.id,
            or_(Mensagem.envio_pendente.is_(True), Mensagem.entrega == "processando"),
        ).exists()
        campanha = banco.scalar(
            select(Campanha).where(
                Campanha.estado == "ativa", Campanha.proximo_envio <= agora(), ~trabalho_em_andamento,
            )
            .order_by(Campanha.proximo_envio, Campanha.id).limit(1).with_for_update(skip_locked=True)
        )
        if campanha is None:
            return False
        canal = banco.get(Canal, campanha.canal_id)
        edicao = "oficial" if canal.tipo == TipoCanal.OFICIAL else "conecta"
        if not canal.ativo or not operacao_liberada(edicao):
            campanha.estado = "pausada"
            banco.commit()
            return True
        destino = banco.scalar(
            select(DestinoCampanha).where(
                DestinoCampanha.campanha_id == campanha.id, DestinoCampanha.estado == "pendente",
            )
            .order_by(DestinoCampanha.id).limit(1)
        )
        if destino is None:
            campanha.estado = "concluida"
        else:
            _programar(banco, campanha, destino)
        banco.commit()
        return True
