import hashlib
import hmac

import httpx
import pytest

from app.config import configuracao
from app.servicos import integracoes
from app.servicos.destinos import endereco_autorizado
from tests.conftest import cliente_escreve


def test_integracao_assinatura_tentativas_escopos_e_revogacao(cliente, gestor, relogio, monkeypatch):
    monkeypatch.setattr(configuracao(), "integracoes_origens", "https://integracao.example.test")
    monkeypatch.setattr(configuracao(), "ia_chave_criptografia", "a1" * 32)
    resposta = cliente.post("/api/integracoes", headers=gestor, json={
        "nome": "n8n", "url": "https://integracao.example.test/webhook/entrada", "escopos": ["conversas:ler"],
    })
    assert resposta.status_code == 201, resposta.text
    dados = resposta.json()
    codigo = dados["integracao"]["id"]
    rota = f"/api/integracoes/{codigo}"
    assert dados["chave"] not in cliente.get("/api/integracoes", headers=gestor).text
    conversa = cliente_escreve(cliente, gestor, "Conversa de teste")
    assert cliente.get(rota + "/entregas", headers=gestor).json() == []
    assert cliente.post(rota + "/testar", headers=gestor).status_code == 202
    chamadas = []
    cliente_real = httpx.Client

    def receber(requisicao):
        horario = requisicao.headers["X-Plataforma-Tempo"].encode()
        assinatura = hmac.new(dados["segredoWebhook"].encode(), horario + b"." + requisicao.content, hashlib.sha256)
        assert requisicao.headers["X-Plataforma-Assinatura"] == "sha256=" + assinatura.hexdigest()
        chamadas.append(requisicao.headers["X-Plataforma-Evento"])
        return httpx.Response(503 if len(chamadas) == 1 else 200)

    monkeypatch.setattr(
        integracoes.httpx, "Client", lambda **opcoes: cliente_real(transport=httpx.MockTransport(receber), **opcoes),
    )
    integracoes.enviar_pendente()
    integracoes.enviar_pendente()
    assert len(chamadas) == 1
    relogio.avancar(seconds=15)
    integracoes.enviar_pendente()
    assert len(chamadas) == 2 and chamadas[0] == chamadas[1]
    assert cliente.get(rota + "/entregas", headers=gestor).json()[0]["estado"] == "entregue"

    cabecalhos = {"Authorization": "Bearer " + dados["chave"]}
    caminho = f"/api/integracoes/v1/conversas/{conversa}"
    contato = cliente.get(caminho, headers=cabecalhos).json()["contato"]
    assert "observacoes" not in contato and "campos" not in contato
    assert cliente.get(f"/api/integracoes/v1/contatos/{contato['id']}", headers=cabecalhos).status_code == 403
    assert cliente.delete(rota, headers=gestor).status_code == 204
    assert cliente.get(caminho, headers=cabecalhos).status_code == 401


def test_origem_de_webhook_precisa_ser_autorizada():
    origens = "https://n8n.example.test"
    assert endereco_autorizado("https://n8n.example.test/webhook/teste", origens).host == "n8n.example.test"
    with pytest.raises(httpx.RequestError):
        endereco_autorizado("https://outro.example.test/webhook/teste", origens)
