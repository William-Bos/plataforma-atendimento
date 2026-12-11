from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import Field, field_validator
from sqlalchemy import func, select, update

from app.canais import oficial
from app.dependencias import Banco, exige
from app.esquemas import Modelo
from app.modelos import Campanha, Canal, Contato, DestinoCampanha, Mensagem, TipoCanal
from app.relogio import agora
from app.servicos import campanhas
from app.servicos.atendimento import Atendimento
from app.servicos.licenca import operacao_liberada
from app.servicos.seguranca_conta import validar_texto_de_arquivo

rotas = APIRouter(prefix="/api/campanhas", tags=["campanhas"])
Acesso = exige("campanhas")


class CSVEntrada(Modelo):
    csv: str = Field(min_length=1, max_length=180000)

    @field_validator("csv")
    @classmethod
    def _texto(cls, valor: str) -> str:
        return validar_texto_de_arquivo(valor)


class NovaCampanha(CSVEntrada):
    titulo: str = Field(min_length=1, max_length=100)
    canal_id: int
    texto: str = Field(default="", max_length=1800)
    modelo_nome: str | None = Field(default=None, max_length=512)
    modelo_idioma: str | None = Field(default=None, max_length=12)
    intervalo: int = Field(ge=5, le=3600)


class Acao(Modelo):
    acao: Literal["iniciar", "pausar", "cancelar"]


def _canal(banco: Banco, codigo: int) -> Canal:
    canal = banco.get(Canal, codigo)
    if canal is None or not canal.ativo or canal.tipo not in (TipoCanal.CONECTA, TipoCanal.OFICIAL):
        raise HTTPException(409, "Escolha um canal de WhatsApp ativo.")
    return canal


def _importar(csv: str) -> tuple[list[dict], dict]:
    try:
        return campanhas.importar(csv)
    except campanhas.ErroCampanha as erro:
        raise HTTPException(422, str(erro)) from erro


def _modelos(canal: Canal) -> list[dict]:
    if canal.tipo != TipoCanal.OFICIAL:
        return []
    try:
        return [modelo for modelo in oficial.modelos(canal) if not modelo["parametros"]]
    except (httpx.HTTPError, oficial.ErroOficial, ValueError) as erro:
        raise HTTPException(503, "Não foi possível consultar os modelos da Meta.") from erro


@rotas.get("/canais")
def canais(banco: Banco, _: Acesso) -> list[dict]:
    consulta = select(Canal).where(
        Canal.ativo, Canal.tipo.in_([TipoCanal.CONECTA, TipoCanal.OFICIAL]),
    ).order_by(Canal.nome)
    return [{"id": item.id, "nome": item.nome, "tipo": item.tipo} for item in banco.scalars(consulta)]


@rotas.get("/canais/{codigo}/modelos")
def modelos(codigo: int, banco: Banco, _: Acesso) -> list[dict]:
    return _modelos(_canal(banco, codigo))


@rotas.post("/previa")
def previa(dados: CSVEntrada, banco: Banco, _: Acesso) -> dict:
    aceitos, rejeitados = _importar(dados.csv)
    empresa = Atendimento(banco).empresa()
    telefones = [item["telefone"] for item in aceitos]
    bloqueados = set(banco.scalars(select(Contato.telefone).where(
        Contato.telefone.in_(telefones), Contato.marketing_bloqueado,
    )))
    permitidos = [item for item in aceitos if item["telefone"] not in bloqueados
                  and campanhas.permitido(empresa, item["telefone"])]
    return {
        "importados": len(aceitos), "aptosAgora": len(permitidos), **rejeitados,
        "amostra": [{"nome": item["nome"], "telefoneFinal": item["telefone"][-4:]} for item in permitidos[:10]],
    }


@rotas.get("")
def listar(banco: Banco, _: Acesso) -> list[dict]:
    consulta = (
        select(
            Campanha, Canal.nome, func.count(DestinoCampanha.id),
            func.count().filter(Mensagem.entrega.in_(["enviada", "entregue", "lida"])),
            func.count().filter(Mensagem.entrega.in_(["falhou", "indeterminada"])),
            func.count().filter((DestinoCampanha.estado == "ignorado") | (Mensagem.entrega == "bloqueada")),
        ).join(Canal).outerjoin(DestinoCampanha).outerjoin(Mensagem, Mensagem.id == DestinoCampanha.mensagem_id)
        .group_by(Campanha.id, Canal.nome).order_by(Campanha.id.desc()).limit(100)
    )
    return [{
        "id": item.id, "titulo": item.titulo, "canal": canal, "estado": item.estado,
        "total": total, "enviadas": enviadas, "falhas": falhas, "ignoradas": ignoradas,
    } for item, canal, total, enviadas, falhas, ignoradas in banco.execute(consulta)]


@rotas.post("", status_code=201)
def cadastrar(dados: NovaCampanha, banco: Banco, _: Acesso) -> dict:
    aceitos, _ = _importar(dados.csv)
    if not aceitos or not dados.titulo.strip():
        raise HTTPException(422, "Informe um título e uma lista com consentimento válido.")
    canal = _canal(banco, dados.canal_id)
    texto = dados.texto.strip()
    modelo = None
    if canal.tipo == TipoCanal.OFICIAL:
        modelo = next((item for item in _modelos(canal) if (
            item["nome"], item["idioma"],
        ) == (dados.modelo_nome, dados.modelo_idioma)), None)
        if modelo is None:
            raise HTTPException(422, "Escolha um modelo de texto aprovado e sem parâmetros.")
        texto = modelo["texto"]
    elif not texto:
        raise HTTPException(422, "Escreva a mensagem da campanha.")
    else:
        texto += "\n\nResponda SAIR para deixar de receber campanhas."
    campanha = Campanha(
        titulo=dados.titulo.strip(), canal_id=canal.id, texto=texto, modelo=modelo,
        intervalo=dados.intervalo, estado="rascunho", proximo_envio=agora(),
    )
    banco.add(campanha)
    banco.flush()
    banco.add_all(DestinoCampanha(campanha_id=campanha.id, **destino) for destino in aceitos)
    banco.commit()
    return {"id": campanha.id, "estado": campanha.estado}


@rotas.post("/{codigo}/acao")
def mudar_estado(codigo: int, dados: Acao, banco: Banco, _: Acesso) -> dict:
    campanha = banco.get(Campanha, codigo, with_for_update=True)
    if campanha is None:
        raise HTTPException(404, "Campanha não encontrada.")
    if campanha.estado in {"cancelada", "concluida"}:
        raise HTTPException(409, "Esta campanha já terminou.")
    if dados.acao == "iniciar":
        canal = _canal(banco, campanha.canal_id)
        edicao = "oficial" if canal.tipo == TipoCanal.OFICIAL else "conecta"
        if not operacao_liberada(edicao):
            raise HTTPException(402, "A campanha precisa de licença para este canal.")
        banco.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"campanha:{canal.id}", 0))))
        outra = banco.scalar(select(Campanha.id).where(
            Campanha.canal_id == canal.id, Campanha.id != campanha.id, Campanha.estado == "ativa",
        ))
        if outra:
            raise HTTPException(409, "Já existe uma campanha ativa neste canal.")
        campanha.estado = "ativa"
    elif dados.acao == "pausar":
        campanha.estado = "pausada"
    else:
        campanha.estado = "cancelada"
    banco.commit()
    if campanha.estado == "cancelada":
        ids = select(DestinoCampanha.mensagem_id).where(DestinoCampanha.campanha_id == codigo)
        banco.execute(update(Mensagem).where(Mensagem.id.in_(ids), Mensagem.envio_pendente.is_(True))
                      .values(envio_pendente=False, entrega="cancelada"))
        banco.commit()
    return {"estado": campanha.estado}
