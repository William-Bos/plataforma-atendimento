from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import Field
from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.canais import oficial
from app.dependencias import Banco, Logado
from app.esquemas import ContatoSaida, ConversaSaida, MensagemSaida, Modelo, Texto, Transferencia
from app.modelos import (
    AprendizadoIA,
    AssistenteIA,
    Contato,
    Conversa,
    EstadoConversa,
    EventoConversa,
    Fila,
    Mensagem,
    TipoCanal,
    TipoMensagem,
    Usuario,
)
from app.permissoes import tem_permissao
from app.relogio import agora
from app.servicos import copiloto, ia
from app.servicos.atendimento import Atendimento
from app.servicos.licenca import operacao_liberada
from app.servicos.memoria_ia import chave_pergunta

rotas = APIRouter(prefix="/api/conversas", tags=["conversas"])


class MemoriaContato(Modelo):
    texto: str = Field(max_length=4000)


class AvaliacaoIA(Modelo):
    parecer: Literal["util", "nao_util", "equipe"]
    assistente_id: int | None = None


class PedidoCopiloto(Modelo):
    acao: copiloto.AcaoCopiloto
    assistente_id: int


class PedidoModeloOficial(Modelo):
    nome: str = Field(min_length=1, max_length=512)
    idioma: str = Field(pattern=r"^[a-zA-Z_]{2,12}$")
    valores: list[Annotated[str, Field(min_length=1, max_length=800)]] = Field(max_length=20)


def _visibilidade(usuario: Usuario):
    return or_(
        Conversa.atendente_id == usuario.id,
        and_(Conversa.estado == EstadoConversa.FILA, Conversa.fila_id.in_([fila.id for fila in usuario.filas])),
    )


def conversa_saida(banco: Session, c: Conversa) -> ConversaSaida:
    ultima = banco.scalar(
        select(Mensagem.texto).where(Mensagem.conversa_id == c.id,
                                     Mensagem.tipo.in_([TipoMensagem.ENTRADA, TipoMensagem.SAIDA]))
        .order_by(Mensagem.id.desc()).limit(1)
    )
    return ConversaSaida(
        id=c.id, estado=c.estado, contato=ContatoSaida.model_validate(c.contato), canal=c.canal.nome,
        canal_tipo=c.canal.tipo,
        fila_id=c.fila_id, fila=c.fila.nome if c.fila else None, atendente_id=c.atendente_id,
        atendente=c.atendente.nome if c.atendente else None, nao_lidas=c.nao_lidas,
        ultima_mensagem_em=c.ultima_mensagem_em, ultima_mensagem=ultima,
        entrou_na_fila_em=c.entrou_na_fila_em, criada_em=c.criada_em,
    )


@rotas.get("")
def listar(banco: Banco, usuario: Logado,
           caixa: Annotated[str, Query(pattern="^(minhas|fila|bot|todas|encerradas)$")] = "minhas",
           busca: str = "") -> list[ConversaSaida]:
    consulta = select(Conversa).join(Contato)
    if not tem_permissao(usuario, "conversas_todas"):
        consulta = consulta.where(_visibilidade(usuario))
    if caixa == "minhas":
        consulta = consulta.where(Conversa.estado == EstadoConversa.HUMANO, Conversa.atendente_id == usuario.id)
    elif caixa == "fila":
        consulta = consulta.where(Conversa.estado == EstadoConversa.FILA)
    elif caixa == "bot":
        consulta = consulta.where(Conversa.estado == EstadoConversa.BOT)
    elif caixa == "encerradas":
        consulta = consulta.where(Conversa.estado == EstadoConversa.ENCERRADA)
    else:
        consulta = consulta.where(Conversa.estado != EstadoConversa.ENCERRADA)
    if busca:
        termo = f"%{busca.strip()}%"
        consulta = consulta.where(or_(Contato.nome.ilike(termo), Contato.telefone.ilike(termo)))
    ordem = Conversa.entrou_na_fila_em if caixa == "fila" else Conversa.ultima_mensagem_em.desc()
    return [conversa_saida(banco, c) for c in banco.scalars(consulta.order_by(ordem).limit(200))]


def _conversa(banco: Session, conversa_id: int, usuario: Usuario, *, precisa_assumir: bool = False) -> Conversa:
    conversa = banco.get(Conversa, conversa_id)
    if conversa is None:
        raise HTTPException(404, "Conversa não encontrada")
    if not tem_permissao(usuario, "conversas_todas"):
        propria = conversa.atendente_id == usuario.id
        na_fila = conversa.estado == EstadoConversa.FILA and any(f.id == conversa.fila_id for f in usuario.filas)
        if not propria and (precisa_assumir or not na_fila):
            raise HTTPException(403, "Você não tem acesso a esta conversa")
    return conversa


@rotas.get("/{conversa_id}")
def detalhe(conversa_id: int, banco: Banco, usuario: Logado) -> ConversaSaida:
    return conversa_saida(banco, _conversa(banco, conversa_id, usuario))


@rotas.get("/{conversa_id}/mensagens")
def mensagens(conversa_id: int, banco: Banco, usuario: Logado) -> list[MensagemSaida]:
    conversa = _conversa(banco, conversa_id, usuario)
    if conversa.atendente_id == usuario.id and conversa.nao_lidas:
        conversa.nao_lidas = 0
        banco.commit()
    lista = banco.scalars(select(Mensagem).where(Mensagem.conversa_id == conversa_id).order_by(Mensagem.id))
    return [MensagemSaida.model_validate(m).model_copy(update={"autor": m.usuario.nome if m.usuario else None})
            for m in lista]


@rotas.get("/{conversa_id}/memoria-ia")
def memoria(conversa_id: int, banco: Banco, usuario: Logado) -> MemoriaContato:
    conversa = _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    return MemoriaContato(texto=conversa.contato.memoria_ia)


@rotas.get("/{conversa_id}/copiloto/assistentes")
def assistentes_copiloto(conversa_id: int, banco: Banco, usuario: Logado) -> list[dict]:
    _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    consulta = select(AssistenteIA.id, AssistenteIA.nome).order_by(AssistenteIA.nome)
    return [{"id": codigo, "nome": nome} for codigo, nome in banco.execute(consulta)]


@rotas.post("/{conversa_id}/copiloto")
def usar_copiloto(conversa_id: int, dados: PedidoCopiloto, banco: Banco, usuario: Logado) -> dict:
    conversa = _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    assistente = banco.get(AssistenteIA, dados.assistente_id)
    if assistente is None:
        raise HTTPException(404, "Assistente não encontrado")
    try:
        resultado = copiloto.executar(banco, conversa, assistente, dados.acao)
    except ia.ErroIA as erro:
        banco.add(EventoConversa(
            conversa_id=conversa.id, usuario_id=usuario.id, tipo="ia_falhou", criado_em=agora(),
            detalhe={"modelo": assistente.modelo, "provedor": assistente.provedor, "falha": True, "acao": dados.acao},
        ))
        banco.commit()
        raise HTTPException(erro.status, str(erro)) from erro
    banco.add(EventoConversa(
        conversa_id=conversa.id, usuario_id=usuario.id, tipo="ia_copiloto", criado_em=agora(),
        detalhe={**resultado.metricas(), "acao": dados.acao},
    ))
    banco.commit()
    return {"texto": resultado.resposta.texto, "modelo": resultado.modelo, "duracaoMs": resultado.duracao_ms}


@rotas.put("/{conversa_id}/memoria-ia")
def salvar_memoria(conversa_id: int, dados: MemoriaContato, banco: Banco, usuario: Logado) -> MemoriaContato:
    conversa = _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    conversa.contato.memoria_ia = dados.texto.strip()
    banco.commit()
    return MemoriaContato(texto=conversa.contato.memoria_ia)


@rotas.post("/{conversa_id}/mensagens/{mensagem_id}/aprendizado", status_code=204)
def avaliar_ia(conversa_id: int, mensagem_id: int, dados: AvaliacaoIA, banco: Banco, usuario: Logado) -> None:
    conversa = _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    mensagem = banco.get(Mensagem, mensagem_id)
    if mensagem is None or mensagem.conversa_id != conversa.id or mensagem.tipo != TipoMensagem.SAIDA:
        raise HTTPException(404, "Resposta não encontrada na conversa")
    if dados.parecer == "equipe" and mensagem.origem == "atendente":
        filtros = [AssistenteIA.id == dados.assistente_id] if dados.assistente_id else []
        assistente_id = banco.scalar(select(AssistenteIA.id).where(*filtros).order_by(AssistenteIA.id).limit(1))
        origem = "equipe"
    elif dados.parecer != "equipe" and mensagem.origem == "ia":
        assistente_id = banco.scalar(
            select(EventoConversa.detalhe["assistente_id"].as_integer()).where(
                EventoConversa.conversa_id == conversa.id, EventoConversa.tipo == "ia_respondeu",
                EventoConversa.detalhe["mensagem_id"].as_integer() == mensagem_id,
            ).limit(1)
        )
        origem = "ia"
    else:
        raise HTTPException(422, "Escolha uma resposta da origem correspondente")
    if not assistente_id or banco.get(AssistenteIA, assistente_id) is None:
        raise HTTPException(409, "Configure o assistente que vai receber a avaliação")
    pergunta = banco.scalar(
        select(Mensagem.texto).where(
            Mensagem.conversa_id == conversa.id, Mensagem.tipo == TipoMensagem.ENTRADA, Mensagem.id < mensagem_id,
        ).order_by(Mensagem.id.desc()).limit(1)
    )
    if not pergunta:
        raise HTTPException(409, "A resposta precisa ter uma pergunta anterior na conversa")
    proposta = insert(AprendizadoIA).values(
        assistente_id=assistente_id, mensagem_id=mensagem_id, pergunta=pergunta[:6000],
        chave_pergunta=chave_pergunta(pergunta[:6000]), resposta=mensagem.texto[:6000], origem=origem,
        parecer=dados.parecer, estado="pendente", criado_em=agora(),
    )
    banco.execute(proposta.on_conflict_do_update(
        index_elements=[AprendizadoIA.mensagem_id], set_={"parecer": proposta.excluded.parecer},
        where=AprendizadoIA.estado == "pendente",
    ))
    banco.commit()


@rotas.post("/{conversa_id}/assumir")
def assumir(conversa_id: int, banco: Banco, usuario: Logado) -> ConversaSaida:
    conversa = _conversa(banco, conversa_id, usuario)
    Atendimento(banco).assumir(conversa, usuario)
    return conversa_saida(banco, conversa)


@rotas.post("/{conversa_id}/responder", status_code=201)
def responder(conversa_id: int, dados: Texto, banco: Banco, usuario: Logado) -> MensagemSaida:
    conversa = _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    msg = Atendimento(banco).responder(conversa, usuario, dados.texto.strip())
    return MensagemSaida.model_validate(msg).model_copy(update={"autor": usuario.nome})


def _modelos_oficiais(conversa: Conversa) -> list[dict]:
    if conversa.canal.tipo != TipoCanal.OFICIAL:
        return []
    try:
        return oficial.modelos(conversa.canal)
    except (httpx.HTTPError, oficial.ErroOficial, ValueError) as erro:
        raise HTTPException(503, "Não foi possível consultar os modelos aprovados da Meta") from erro


@rotas.get("/{conversa_id}/modelos-oficial")
def modelos_oficiais(conversa_id: int, banco: Banco, usuario: Logado) -> list[dict]:
    return _modelos_oficiais(_conversa(banco, conversa_id, usuario, precisa_assumir=True))


@rotas.post("/{conversa_id}/modelos-oficial", status_code=201)
def enviar_modelo_oficial(
    conversa_id: int, dados: PedidoModeloOficial, banco: Banco, usuario: Logado,
) -> MensagemSaida:
    if not operacao_liberada("oficial"):
        raise HTTPException(402, "Ative uma licença da edição Oficial para enviar modelos.")
    conversa = _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    modelo = next((
        item for item in _modelos_oficiais(conversa) if (item["nome"], item["idioma"]) == (dados.nome, dados.idioma)
    ), None)
    if not modelo:
        raise HTTPException(422, "Escolha um modelo aprovado pela Meta")
    valores = [valor.strip() for valor in dados.valores]
    if len(valores) != modelo["parametros"] or not all(valores):
        raise HTTPException(422, "Preencha todos os parâmetros do modelo")
    conteudo = {"name": dados.nome, "language": {"code": dados.idioma}}
    if valores:
        conteudo["components"] = [{"type": "body", "parameters": [{"type": "text", "text": v} for v in valores]}]
    texto = modelo["texto"]
    for numero, valor in enumerate(valores, start=1):
        texto = texto.replace("{{" + str(numero) + "}}", valor)
    msg = Atendimento(banco).enviar_modelo(conversa, usuario, texto, conteudo)
    return MensagemSaida.model_validate(msg).model_copy(update={"autor": usuario.nome})


@rotas.post("/{conversa_id}/notas", status_code=201)
def anotar(conversa_id: int, dados: Texto, banco: Banco, usuario: Logado) -> MensagemSaida:
    conversa = _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    msg = Atendimento(banco).anotar(conversa, usuario, dados.texto.strip())
    return MensagemSaida.model_validate(msg).model_copy(update={"autor": usuario.nome})


@rotas.post("/{conversa_id}/transferir")
def transferir(conversa_id: int, dados: Transferencia, banco: Banco, usuario: Logado) -> ConversaSaida:
    conversa = _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    atendimento = Atendimento(banco)
    if dados.usuario_id:
        destino = banco.get(Usuario, dados.usuario_id)
        if destino is None:
            raise HTTPException(404, "Pessoa não encontrada")
        atendimento.transferir_para_pessoa(conversa, usuario, destino)
    elif dados.fila_id:
        fila = banco.get(Fila, dados.fila_id)
        if fila is None:
            raise HTTPException(404, "Fila não encontrada")
        atendimento.transferir_para_fila(conversa, usuario, fila)
    else:
        raise HTTPException(422, "Escolha uma fila ou uma pessoa")
    return conversa_saida(banco, conversa)


@rotas.post("/{conversa_id}/devolver")
def devolver(conversa_id: int, banco: Banco, usuario: Logado) -> ConversaSaida:
    conversa = _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    Atendimento(banco).devolver_ao_bot(conversa, usuario)
    return conversa_saida(banco, conversa)


@rotas.post("/{conversa_id}/encerrar")
def encerrar(conversa_id: int, banco: Banco, usuario: Logado) -> ConversaSaida:
    conversa = _conversa(banco, conversa_id, usuario, precisa_assumir=True)
    Atendimento(banco).encerrar(conversa, usuario)
    return conversa_saida(banco, conversa)
