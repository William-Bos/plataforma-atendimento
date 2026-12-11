"""Correções da revisão de segurança de 11/12/2026."""

import httpx
import pytest
from sqlalchemy import select

from app.canais import conecta
from app.config import configuracao
from app.db import FabricaSessao
from app.modelos import Contato, Mensagem, TipoMensagem


def test_login_bloqueia_depois_de_muitas_senhas_erradas(cliente, gestor):
    dados = {"email": "helena@sorrisopleno.com.br", "senha": "errada-123"}
    for _ in range(8):
        assert cliente.post("/api/login", json=dados).status_code == 401
    assert cliente.post("/api/login", json=dados).status_code == 429
    # mesmo com a senha certa, espera a janela passar
    assert cliente.post("/api/login", json={**dados, "senha": "senha-forte-1"}).status_code == 429


def test_login_recusa_senha_enorme(cliente, gestor):
    resposta = cliente.post("/api/login", json={"email": "helena@sorrisopleno.com.br", "senha": "x" * 5000})
    assert resposta.status_code == 422


def test_email_inexistente_responde_igual(cliente, gestor):
    resposta = cliente.post("/api/login", json={"email": "ninguem@exemplo.com", "senha": "qualquer-1"})
    assert resposta.status_code == 401
    assert resposta.json()["detail"] == "E-mail ou senha incorretos"


def _conecta(monkeypatch):
    monkeypatch.setattr(configuracao(), "conecta_token", "token-teste")
    monkeypatch.setattr(configuracao(), "conecta_url", "http://conecta")
    return {"Authorization": "Bearer token-teste"}


def _entrada(cliente, cabecalho, codigo, texto):
    dados = {"id": codigo, "conta": "5511900000000", "telefone": "5511988887777", "nome": "Marina", "texto": texto}
    assert cliente.post("/api/conecta/entrada", headers=cabecalho, json=dados).status_code == 204


def test_sair_durante_atendimento_chega_na_equipe(cliente, gestor, monkeypatch):
    cabecalho = _conecta(monkeypatch)
    _entrada(cliente, cabecalho, "m1", "oi")
    _entrada(cliente, cabecalho, "m2", "1")  # escolhe o setor: vai para a fila/atendente
    _entrada(cliente, cabecalho, "m3", "sair")
    with FabricaSessao() as banco:
        contato = banco.scalar(select(Contato).where(Contato.telefone == "5511988887777"))
        assert contato.marketing_bloqueado is True
        textos = list(banco.scalars(select(Mensagem.texto).where(Mensagem.tipo == TipoMensagem.ENTRADA)))
    assert textos[-1] == "sair"


def test_falha_de_uma_mensagem_nao_trava_as_proximas(cliente, gestor, monkeypatch):
    cabecalho = _conecta(monkeypatch)
    _entrada(cliente, cabecalho, "m1", "oi")  # o bot responde: 1 mensagem pendente
    _entrada(cliente, cabecalho, "m2", "9")  # resposta inválida: outra pendente

    def recusa(metodo, caminho, **dados):
        raise httpx.HTTPStatusError("recusada", request=httpx.Request("POST", "http://conecta"),
                                    response=httpx.Response(502))

    monkeypatch.setattr(conecta, "chamar", recusa)
    assert conecta.enviar_pendentes()
    with FabricaSessao() as banco:
        estados = list(banco.scalars(select(Mensagem.entrega).where(Mensagem.tipo == TipoMensagem.SAIDA)
                                     .order_by(Mensagem.id)))
    assert estados[0] == "falhou"

    def desconectado(metodo, caminho, **dados):
        raise httpx.HTTPStatusError("desconectado", request=httpx.Request("POST", "http://conecta"),
                                    response=httpx.Response(503))

    monkeypatch.setattr(conecta, "chamar", desconectado)
    with pytest.raises(httpx.HTTPStatusError):
        conecta.enviar_pendentes()
    with FabricaSessao() as banco:
        assert banco.scalar(select(Mensagem.id).where(Mensagem.envio_pendente.is_(True))) is not None


def test_primeira_configuracao_exige_codigo_quando_definido(cliente, monkeypatch):
    monkeypatch.setattr(configuracao(), "codigo_instalacao", "abc123")
    assert cliente.get("/api/instalacao").json()["exigeCodigo"] is True
    dados = {"empresa": "Loja Teste", "nome": "Dono", "email": "dono@exemplo.com", "senha": "senha-forte-1"}
    assert cliente.post("/api/instalacao", json=dados).status_code == 403
    assert cliente.post("/api/instalacao", json={**dados, "codigo": "errado"}).status_code == 403
    assert cliente.post("/api/instalacao", json={**dados, "codigo": "abc123"}).status_code == 201
