import hashlib
import hmac
import re
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, SecretStr, ValidationError
from sqlalchemy import select, text

from app.canais import oficial
from app.config import configuracao
from app.db import FabricaSessao
from app.dependencias import Banco, exige
from app.esquemas import Modelo
from app.modelos import Canal, Conversa, Mensagem, TipoCanal
from app.relogio import agora
from app.servicos.atendimento import Atendimento
from app.servicos.ia import ErroIA, cifrar_chave
from app.tempo_real import avisar

rotas = APIRouter(prefix="/api/oficial", tags=["WhatsApp Oficial"])
Acesso = exige("canais")
ID_META = r"^[0-9]{5,22}$"
ORDEM_ENTREGA = {"enviada": 1, "falhou": 1, "entregue": 2, "lida": 3}
ESTADOS_META = {"sent": "enviada", "failed": "falhou", "delivered": "entregue", "read": "lida"}


class ConfigurarOficial(Modelo):
    numero_id: str = Field(pattern=ID_META)
    conta_id: str = Field(pattern=ID_META)
    token: SecretStr | None = Field(default=None, max_length=4096)


class Notificacao(BaseModel):
    entry: list[dict] = Field(default_factory=list)


def _canal(banco: Banco) -> Canal | None:
    return banco.scalar(select(Canal).where(Canal.tipo == TipoCanal.OFICIAL))


def _estado(canal: Canal | None) -> dict:
    return {
        "disponivel": oficial.configurado(), "numeroId": canal.config.get("numero_id") if canal else None,
        "contaId": canal.config.get("conta_id") if canal else None,
        "temToken": bool(canal and canal.config.get("token_cifrado")),
    }


@rotas.get("/configuracao")
def ver_configuracao(banco: Banco, _: Acesso) -> dict:
    return _estado(_canal(banco))


@rotas.put("/configuracao")
def salvar_configuracao(dados: ConfigurarOficial, banco: Banco, _: Acesso) -> dict:
    if not oficial.configurado():
        raise HTTPException(409, "Configure o segredo do aplicativo e o token de verificação da Meta no servidor.")
    Atendimento(banco).empresa()
    banco.execute(text("SELECT pg_advisory_xact_lock(hashtext('canal:oficial'))"))
    canal = _canal(banco)
    if canal is not None and (
        canal.config["numero_id"] != dados.numero_id or canal.config["conta_id"] != dados.conta_id
    ):
        raise HTTPException(409, "Use os IDs da conta vinculada a esta instalação.")
    if canal is None:
        canal = Canal(tipo=TipoCanal.OFICIAL, nome="WhatsApp Oficial", numero="oficial:" + dados.numero_id, config={})
    token = dados.token.get_secret_value().strip() if dados.token else ""
    cifrado = canal.config.get("token_cifrado")
    if token:
        try:
            cifrado = cifrar_chave(token, "meta").hex()
        except ErroIA as erro:
            raise HTTPException(erro.status, str(erro)) from erro
    if not cifrado:
        raise HTTPException(422, "Informe o token de acesso da Meta.")
    canal.config = {"numero_id": dados.numero_id, "conta_id": dados.conta_id, "token_cifrado": cifrado}
    banco.add(canal)
    banco.commit()
    return _estado(canal)


@rotas.get("/webhook", response_class=PlainTextResponse)
def desafio(
    modo: Annotated[str, Query(alias="hub.mode")] = "",
    token: Annotated[str, Query(alias="hub.verify_token")] = "",
    desafio_meta: Annotated[str, Query(alias="hub.challenge", max_length=200)] = "",
) -> str:
    if oficial.configurado() and modo == "subscribe" and hmac.compare_digest(
        token.encode(), configuracao().meta_verify_token.encode(),
    ):
        return desafio_meta
    raise HTTPException(403, "Verificação inválida")


def _atualizar_status(banco, canal: Canal, status: dict) -> bool:
    codigo, entrega = status.get("id"), ESTADOS_META.get(status.get("status"))
    if not codigo or entrega is None:
        return False
    mensagem = banco.scalar(select(Mensagem).join(Conversa).where(
        Conversa.canal_id == canal.id, Mensagem.id_envio_externo == codigo,
    ).with_for_update(of=Mensagem))
    if mensagem is None:
        return False
    precos = status.get("pricing") or {}
    categoria = precos.get("category", "")
    cobrada = bool(
        precos.get("billable") is True and isinstance(categoria, str)
        and re.fullmatch(r"[a-z_]{1,40}", categoria) and not mensagem.categoria_cobrada
    )
    if cobrada:
        mensagem.categoria_cobrada = categoria
    if mensagem.entrega == entrega:
        return cobrada
    if ORDEM_ENTREGA[entrega] < ORDEM_ENTREGA.get(mensagem.entrega, 0):
        return cobrada
    if mensagem.entrega == "falhou" and entrega == "enviada":
        return cobrada
    mensagem.entrega = entrega
    mensagem.entrega_atualizada_em = agora()
    return True


def _receber_mensagem(banco, canal: Canal, mensagem: dict, nomes: dict) -> None:
    origem, codigo = mensagem.get("from", ""), mensagem.get("id", "")
    if not (isinstance(origem, str) and origem.isascii() and origem.isdigit() and 8 <= len(origem) <= 15):
        return
    if not isinstance(codigo, str) or not 1 <= len(codigo) <= 170:
        return
    tipo = mensagem.get("type")
    if tipo == "text":
        conteudo = mensagem.get("text", {}).get("body")
    elif tipo == "interactive":
        interacao = mensagem.get("interactive", {})
        conteudo = (interacao.get("button_reply") or interacao.get("list_reply") or {}).get("id")
    elif tipo == "button":
        conteudo = mensagem.get("button", {}).get("payload") or mensagem.get("button", {}).get("text")
    else:
        return
    if isinstance(conteudo, str) and conteudo.strip():
        Atendimento(banco).receber(
            canal, origem, str(nomes.get(origem, ""))[:120], conteudo.strip()[:65536],
            id_externo=f"oficial:{canal.config['numero_id']}:{codigo}",
        )


def _processar(notificacao: Notificacao) -> None:
    with FabricaSessao() as banco:
        canal = _canal(banco)
        if canal is None or not canal.ativo:
            return
        for entrada in notificacao.entry:
            if entrada.get("id") != canal.config["conta_id"]:
                continue
            for mudanca in entrada.get("changes", []):
                valor = mudanca.get("value", {})
                if valor.get("metadata", {}).get("phone_number_id") != canal.config["numero_id"]:
                    continue
                nomes = {c.get("wa_id"): c.get("profile", {}).get("name", "") for c in valor.get("contacts", [])}
                for mensagem in valor.get("messages", []):
                    _receber_mensagem(banco, canal, mensagem, nomes)
                mudou = False
                for status in valor.get("statuses", []):
                    mudou = _atualizar_status(banco, canal, status) or mudou
                if mudou:
                    banco.commit()
                    avisar({"tipo": "mensagem"})


@rotas.post("/webhook")
async def webhook(requisicao: Request, x_hub_signature_256: Annotated[str | None, Header()] = None) -> dict:
    if not oficial.configurado() or not x_hub_signature_256:
        raise HTTPException(401, "Assinatura inválida")
    corpo = bytearray()
    async for parte in requisicao.stream():
        corpo.extend(parte)
        if len(corpo) > 512000:
            raise HTTPException(413, "Notificação excede o tamanho aceito")
    digest = hmac.new(configuracao().meta_app_secret.encode(), corpo, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(x_hub_signature_256.encode(), f"sha256={digest}".encode()):
        raise HTTPException(401, "Assinatura inválida")
    try:
        notificacao = Notificacao.model_validate_json(corpo)
    except ValidationError as erro:
        raise HTTPException(400, "Notificação inválida") from erro
    await run_in_threadpool(_processar, notificacao)
    return {"ok": True}
