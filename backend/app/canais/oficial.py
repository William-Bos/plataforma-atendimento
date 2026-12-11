import re
from datetime import timedelta

import httpx
from sqlalchemy import select, update

from app.config import configuracao
from app.db import FabricaSessao
from app.modelos import Canal, Conversa, Mensagem, TipoCanal
from app.relogio import agora
from app.servicos import campanhas
from app.servicos.atendimento import Atendimento
from app.servicos.ia import ErroIA, decifrar_chave


class ErroOficial(Exception):
    pass


def configurado() -> bool:
    config = configuracao()
    return bool(config.meta_app_secret and config.meta_verify_token)


def chamar(canal: Canal, metodo: str, caminho: str, **opcoes) -> dict:
    versao = configuracao().meta_graph_versao
    if not re.fullmatch(r"v\d+\.\d+", versao):
        raise ErroOficial("Versão da Graph API inválida")
    try:
        token = decifrar_chave(bytes.fromhex(canal.config["token_cifrado"]), "meta")
    except (TypeError, KeyError, ValueError, ErroIA) as erro:
        raise ErroOficial("A credencial da Meta está indisponível") from erro
    with httpx.Client(timeout=httpx.Timeout(12, connect=4), trust_env=False, follow_redirects=False) as cliente:
        resposta = cliente.request(
            metodo, f"https://graph.facebook.com/{versao}/{caminho}",
            headers={"Authorization": f"Bearer {token}"}, **opcoes,
        )
        resposta.raise_for_status()
        return resposta.json()


def _modelos_pagina(resposta: dict):
    for modelo in resposta.get("data", []):
        if modelo.get("status") != "APPROVED":
            continue
        componentes = modelo.get("components", [])
        if any(c.get("type") not in {"BODY", "FOOTER"} for c in componentes):
            continue
        corpo = next((c.get("text") for c in componentes if c.get("type") == "BODY"), None)
        if not corpo or re.search(r"\{\{\s*\D", corpo):
            continue
        parametros = max((int(p) for p in re.findall(r"\{\{(\d+)\}\}", corpo)), default=0)
        if parametros <= 20:
            yield {"nome": modelo["name"], "idioma": modelo["language"], "texto": corpo, "parametros": parametros}


def modelos(canal: Canal) -> list[dict]:
    caminho = canal.config["conta_id"] + "/message_templates"
    consulta = {"fields": "name,language,status,components", "limit": 100}
    aprovados = []
    for _ in range(5):
        resposta = chamar(canal, "GET", caminho, params=consulta)
        aprovados.extend(_modelos_pagina(resposta))
        paginacao = resposta.get("paging", {})
        cursor = paginacao.get("cursors", {}).get("after")
        if not paginacao.get("next") or not cursor:
            break
        consulta["after"] = cursor
    return aprovados


def _payload(mensagem: Mensagem, conversa: Conversa) -> dict:
    destino = {"messaging_product": "whatsapp", "to": conversa.contato.telefone}
    if mensagem.modelo_envio:
        return {**destino, "type": "template", "template": mensagem.modelo_envio}
    opcoes = (mensagem.opcoes or [])[:3]
    if len(opcoes) == len(mensagem.opcoes or []) and opcoes and len(mensagem.texto) <= 1024 and all(
        0 < len(opcao["texto"]) <= 20 and 0 < len(opcao["id"]) <= 256 for opcao in opcoes
    ):
        botoes = [{"type": "reply", "reply": {"id": o["id"], "title": o["texto"]}} for o in opcoes]
        return {**destino, "type": "interactive", "interactive": {
            "type": "button", "body": {"text": mensagem.texto}, "action": {"buttons": botoes},
        }}
    linhas = [f"{i}. {opcao['texto']}" for i, opcao in enumerate(mensagem.opcoes or [], 1)]
    corpo = "\n".join([mensagem.texto, *(linha for linha in linhas if linha not in mensagem.texto.splitlines())])
    return {**destino, "type": "text", "text": {"body": corpo}}


def enviar_pendente() -> bool:
    if not configurado():
        return False
    with FabricaSessao() as banco:
        pendencias = banco.execute(update(Mensagem).where(
            Mensagem.entrega == "processando",
            Mensagem.entrega_atualizada_em < agora() - timedelta(minutes=2),
        ).values(entrega="indeterminada")).rowcount
        mensagem = banco.scalar(
            select(Mensagem).join(Conversa).join(Canal).where(
                Mensagem.envio_pendente.is_(True), Canal.tipo == TipoCanal.OFICIAL, Canal.ativo,
                campanhas.pendente_liberada(),
            ).order_by(Mensagem.id).limit(1).with_for_update(of=Mensagem, skip_locked=True)
        )
        if mensagem is None:
            banco.commit()
            return bool(pendencias)
        conversa = banco.get(Conversa, mensagem.conversa_id)
        canal = conversa.canal
        campanha = campanhas.campanha_da_mensagem(banco, mensagem.id)
        if (campanha and conversa.contato.marketing_bloqueado) or not Atendimento(banco).pode_receber(
            canal, conversa.contato.telefone,
        ):
            mensagem.envio_pendente = False
            mensagem.entrega = "bloqueada"
            campanhas.liberar_proximo(banco, campanha)
            banco.commit()
            return True
        payload = _payload(mensagem, conversa)
        mensagem.envio_pendente = False
        mensagem.entrega = "processando"
        mensagem.entrega_atualizada_em = agora()
        banco.commit()
        try:
            retorno = chamar(canal, "POST", canal.config["numero_id"] + "/messages", json=payload)
            mensagem.id_envio_externo = retorno["messages"][0]["id"]
            mensagem.entrega = "enviada"
        except httpx.HTTPStatusError as erro:
            mensagem.entrega = "falhou" if erro.response.status_code < 500 else "indeterminada"
        except (httpx.ConnectError, httpx.ConnectTimeout, ErroOficial):
            mensagem.entrega = "falhou"
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            mensagem.entrega = "indeterminada"
        mensagem.entrega_atualizada_em = agora()
        campanhas.liberar_proximo(banco, campanha)
        banco.commit()
        return True
