from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import Field, SecretStr, field_validator
from sqlalchemy import select

from app.dependencias import Banco, Gestor
from app.esquemas import Modelo
from app.modelos import AssistenteIA
from app.servicos import assistentes, ia

rotas = APIRouter(prefix="/api/assistentes-ia", tags=["assistentes de IA"])


class AssistenteEntrada(Modelo):
    nome: str = Field(min_length=1, max_length=100)
    provedor: ia.ProvedorIA
    modelo: str = Field(min_length=1, max_length=150)
    prompt: str = Field(min_length=1, max_length=12000)
    tom: str = Field(min_length=1, max_length=160)
    chave: SecretStr | None = Field(default=None, max_length=2048)

    @field_validator("nome", "modelo", "prompt", "tom", mode="before")
    @classmethod
    def retirar_espacos(cls, valor):
        return valor.strip() if isinstance(valor, str) else valor


class AssistenteSaida(Modelo):
    id: int
    nome: str
    provedor: ia.ProvedorIA
    modelo: str
    prompt: str
    tom: str
    tem_chave: bool


class PerguntaIA(Modelo):
    pergunta: str = Field(min_length=1, max_length=6000)
    rascunho: bool = False


class RespostaIA(Modelo):
    texto: str
    tokens_entrada: int | None
    tokens_saida: int | None
    orientacoes: list[str]
    fontes: list[str]


class Orientacao(Modelo):
    palavras: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(max_length=12)
    instrucao: str = Field(min_length=1, max_length=2000)

    @field_validator("instrucao", mode="before")
    @classmethod
    def limpar_instrucao(cls, valor):
        return valor.strip() if isinstance(valor, str) else valor

    @field_validator("palavras")
    @classmethod
    def limpar_palavras(cls, valores):
        return [valor.strip() for valor in valores if valor.strip()]


class RascunhoOrientacoes(Modelo):
    orientacoes: list[Orientacao] = Field(max_length=20)


class OrientacoesSaida(Modelo):
    rascunho: list[Orientacao]
    publicadas: list[Orientacao]


def _assistente(banco: Banco, id_assistente: int) -> AssistenteIA:
    assistente = banco.get(AssistenteIA, id_assistente)
    if assistente is None:
        raise HTTPException(404, "Assistente não encontrado")
    return assistente


def _salvar(banco: Banco, assistente: AssistenteIA, dados: AssistenteEntrada) -> AssistenteSaida:
    mudou_provedor = assistente.provedor != dados.provedor
    chave = dados.chave.get_secret_value().strip() if dados.chave else None
    if chave:
        try:
            assistente.chave_cifrada = ia.cifrar_chave(chave, dados.provedor)
        except ia.ErroIA as erro:
            raise HTTPException(erro.status, str(erro)) from erro
    elif mudou_provedor or "chave" in dados.model_fields_set:
        assistente.chave_cifrada = None
    for campo, valor in dados.model_dump(exclude={"chave"}).items():
        setattr(assistente, campo, valor)
    banco.add(assistente)
    banco.commit()
    return AssistenteSaida.model_validate(assistente)


@rotas.get("")
def listar(banco: Banco, _: Gestor) -> list[AssistenteSaida]:
    consulta = select(AssistenteIA).order_by(AssistenteIA.nome, AssistenteIA.id)
    return [AssistenteSaida.model_validate(assistente) for assistente in banco.scalars(consulta)]


@rotas.post("", status_code=201)
def criar(dados: AssistenteEntrada, banco: Banco, _: Gestor) -> AssistenteSaida:
    return _salvar(banco, AssistenteIA(provedor=dados.provedor), dados)


@rotas.put("/{id_assistente}")
def editar(id_assistente: int, dados: AssistenteEntrada, banco: Banco, _: Gestor) -> AssistenteSaida:
    return _salvar(banco, _assistente(banco, id_assistente), dados)


@rotas.delete("/{id_assistente}", status_code=204)
def remover(id_assistente: int, banco: Banco, _: Gestor) -> None:
    banco.delete(_assistente(banco, id_assistente))
    banco.commit()


def _orientacoes(assistente: AssistenteIA) -> OrientacoesSaida:
    return OrientacoesSaida(rascunho=assistente.orientacoes_rascunho, publicadas=assistente.orientacoes_publicadas)


@rotas.get("/{id_assistente}/orientacoes")
def orientacoes(id_assistente: int, banco: Banco, _: Gestor) -> OrientacoesSaida:
    return _orientacoes(_assistente(banco, id_assistente))


@rotas.put("/{id_assistente}/orientacoes")
def salvar_orientacoes(
    id_assistente: int, dados: RascunhoOrientacoes, banco: Banco, _: Gestor,
) -> OrientacoesSaida:
    assistente = _assistente(banco, id_assistente)
    assistente.orientacoes_rascunho = [regra.model_dump() for regra in dados.orientacoes]
    banco.commit()
    return _orientacoes(assistente)


@rotas.post("/{id_assistente}/orientacoes/publicar")
def publicar_orientacoes(id_assistente: int, banco: Banco, _: Gestor) -> OrientacoesSaida:
    assistente = banco.get(AssistenteIA, id_assistente, with_for_update=True)
    if assistente is None:
        raise HTTPException(404, "Assistente não encontrado")
    assistente.orientacoes_publicadas = assistente.orientacoes_rascunho
    banco.commit()
    return _orientacoes(assistente)


@rotas.post("/{id_assistente}/testar")
def testar(id_assistente: int, dados: PerguntaIA, banco: Banco, _: Gestor) -> RespostaIA:
    pergunta = dados.pergunta.strip()
    if not pergunta:
        raise HTTPException(422, "Escreva uma pergunta para testar")
    assistente = _assistente(banco, id_assistente)
    try:
        return RespostaIA.model_validate(assistentes.responder(banco, assistente, pergunta, rascunho=dados.rascunho))
    except ia.ErroIA as erro:
        raise HTTPException(erro.status, str(erro)) from erro
