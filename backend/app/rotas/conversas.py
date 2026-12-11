from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.dependencias import Banco, Logado
from app.esquemas import ContatoSaida, ConversaSaida, MensagemSaida, Texto, Transferencia
from app.modelos import Contato, Conversa, EstadoConversa, Fila, Mensagem, TipoMensagem, Usuario
from app.servicos.atendimento import Atendimento

rotas = APIRouter(prefix="/api/conversas", tags=["conversas"])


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
    if usuario.perfil != "GESTOR":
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
    if usuario.perfil != "GESTOR":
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
