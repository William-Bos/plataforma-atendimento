import secrets
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Header, HTTPException, Query, Response
from pydantic import Field
from sqlalchemy import select

from app.config import configuracao
from app.dependencias import Banco, exige
from app.esquemas import ContatoSaida, ConversaSaida, MensagemSaida, Modelo
from app.modelos import Contato, Conversa, EntregaIntegracao, Integracao, Mensagem, TipoMensagem
from app.rotas.conversas import conversa_saida
from app.seguranca import hash_token
from app.servicos.destinos import endereco_autorizado
from app.servicos.ia import ErroIA, cifrar_chave

rotas = APIRouter(prefix="/api/integracoes", tags=["integrações"])
Acesso = exige("integracoes")
Escopo = Literal["conversas:ler", "contatos:ler", "contatos:etiquetar"]


class NovaIntegracao(Modelo):
    nome: str = Field(min_length=1, max_length=100)
    url: str | None = Field(default=None, max_length=1000)
    escopos: list[Escopo] = Field(min_length=1, max_length=3)


class IntegracaoSaida(Modelo):
    id: int
    nome: str
    url: str | None
    escopos: list[Escopo]
    ativo: bool


class EntregaSaida(Modelo):
    id: int
    estado: str
    tentativas: int
    evento: dict


class Etiquetas(Modelo):
    adicionar: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(default_factory=list, max_length=20)
    remover: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(default_factory=list, max_length=20)


def _integracao(banco: Banco, codigo: int) -> Integracao:
    integracao = banco.get(Integracao, codigo)
    if integracao is None:
        raise HTTPException(404, "Integração não encontrada")
    return integracao


def _autorizar(banco: Banco, authorization: str | None, escopo: Escopo) -> None:
    valor = authorization or ""
    token = valor.removeprefix("Bearer ").strip() if valor.startswith("Bearer ") else ""
    if not token.startswith("pta_") or len(token) > 100:
        raise HTTPException(401, "Chave de integração inválida")
    integracao = banco.scalar(select(Integracao).where(Integracao.chave_hash == hash_token(token), Integracao.ativo))
    if integracao is None:
        raise HTTPException(401, "Chave de integração inválida")
    if escopo not in integracao.escopos:
        raise HTTPException(403, "A chave não tem permissão para esta operação")


@rotas.get("")
def listar(banco: Banco, _: Acesso) -> list[IntegracaoSaida]:
    return [
        IntegracaoSaida.model_validate(item)
        for item in banco.scalars(select(Integracao).order_by(Integracao.id.desc()).limit(100))
    ]


@rotas.post("", status_code=201)
def criar(dados: NovaIntegracao, resposta: Response, banco: Banco, _: Acesso) -> dict:
    nome, url = dados.nome.strip(), (dados.url or "").strip() or None
    if not nome:
        raise HTTPException(422, "Informe o nome da integração")
    chave = "pta_" + secrets.token_urlsafe(32)
    segredo = secrets.token_urlsafe(32) if url else None
    cifrado = None
    if url:
        try:
            endereco_autorizado(url, configuracao().integracoes_origens)
            cifrado = cifrar_chave(segredo, "webhook")
        except httpx.RequestError as erro:
            raise HTTPException(422, str(erro)) from erro
        except ErroIA as erro:
            raise HTTPException(erro.status, str(erro)) from erro
    integracao = Integracao(
        nome=nome, url=url, chave_hash=hash_token(chave), segredo_cifrado=cifrado,
        escopos=list(dict.fromkeys(dados.escopos)),
    )
    banco.add(integracao)
    banco.commit()
    resposta.headers["Cache-Control"] = "no-store"
    return {"integracao": IntegracaoSaida.model_validate(integracao), "chave": chave, "segredoWebhook": segredo}


@rotas.delete("/{codigo}", status_code=204)
def revogar(codigo: int, banco: Banco, _: Acesso) -> None:
    _integracao(banco, codigo).ativo = False
    banco.commit()


@rotas.post("/{codigo}/testar", status_code=202)
def testar(codigo: int, banco: Banco, _: Acesso) -> dict:
    integracao = _integracao(banco, codigo)
    if not integracao.ativo or not integracao.url:
        raise HTTPException(409, "Cadastre um webhook ativo para iniciar o teste")
    evento = EntregaIntegracao(integracao_id=integracao.id, evento={"tipo": "teste"})
    banco.add(evento)
    banco.commit()
    return {"id": evento.id}


@rotas.get("/{codigo}/entregas")
def entregas(codigo: int, banco: Banco, _: Acesso) -> list[EntregaSaida]:
    _integracao(banco, codigo)
    consulta = select(EntregaIntegracao).where(
        EntregaIntegracao.integracao_id == codigo,
    ).order_by(EntregaIntegracao.id.desc()).limit(30)
    return [EntregaSaida.model_validate(entrega) for entrega in banco.scalars(consulta)]


@rotas.get("/v1/conversas/{codigo}", response_model_exclude={"contato": {"observacoes", "campos"}})
def ler_conversa(codigo: int, banco: Banco, authorization: Annotated[str | None, Header()] = None) -> ConversaSaida:
    _autorizar(banco, authorization, "conversas:ler")
    conversa = banco.get(Conversa, codigo)
    if conversa is None:
        raise HTTPException(404, "Conversa não encontrada")
    return conversa_saida(banco, conversa)


@rotas.get("/v1/conversas/{codigo}/mensagens")
def ler_mensagens(
    codigo: int, banco: Banco, depois_de: Annotated[int, Query(alias="depoisDe", ge=0)] = 0,
    authorization: Annotated[str | None, Header()] = None,
) -> list[MensagemSaida]:
    _autorizar(banco, authorization, "conversas:ler")
    if banco.get(Conversa, codigo) is None:
        raise HTTPException(404, "Conversa não encontrada")
    consulta = select(Mensagem).where(
        Mensagem.conversa_id == codigo, Mensagem.id > depois_de,
        Mensagem.tipo.in_([TipoMensagem.ENTRADA, TipoMensagem.SAIDA]),
    ).order_by(Mensagem.id).limit(100)
    return [MensagemSaida.model_validate(mensagem) for mensagem in banco.scalars(consulta)]


@rotas.get("/v1/contatos/{codigo}", response_model_exclude={"observacoes", "campos"})
def ler_contato(codigo: int, banco: Banco, authorization: Annotated[str | None, Header()] = None) -> ContatoSaida:
    _autorizar(banco, authorization, "contatos:ler")
    contato = banco.get(Contato, codigo)
    if contato is None:
        raise HTTPException(404, "Contato não encontrado")
    return ContatoSaida.model_validate(contato)


@rotas.put("/v1/contatos/{codigo}/etiquetas")
def etiquetar(
    codigo: int, dados: Etiquetas, banco: Banco, authorization: Annotated[str | None, Header()] = None,
) -> dict:
    _autorizar(banco, authorization, "contatos:etiquetar")
    contato = banco.get(Contato, codigo, with_for_update=True)
    if contato is None:
        raise HTTPException(404, "Contato não encontrado")
    retirar = {valor.strip() for valor in dados.remover}
    candidatas = [*contato.etiquetas, *(etiqueta.strip() for etiqueta in dados.adicionar)]
    contato.etiquetas = list(dict.fromkeys(etiqueta for etiqueta in candidatas if etiqueta and etiqueta not in retirar))
    banco.commit()
    return {"etiquetas": contato.etiquetas}
