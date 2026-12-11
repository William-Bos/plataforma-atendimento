import httpx

from app.config import configuracao
from app.db import FabricaSessao
from app.modelos import AssistenteIA
from app.servicos import ia
from tests.conftest import criar_atendente

ROTA = "/api/assistentes-ia"


def test_assistente_cifra_chave_e_testa_apenas_como_gestor(cliente, gestor, monkeypatch):
    monkeypatch.setattr(configuracao(), "ia_chave_criptografia", "a1" * 32)
    chamada = {}
    cliente_real = httpx.Client

    def responder(requisicao):
        chamada["url"] = str(requisicao.url)
        chamada["autorizacao"] = requisicao.headers["Authorization"]
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "Olá, como posso ajudar?"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 6},
        })

    def cliente_falso(**opcoes):
        return cliente_real(transport=httpx.MockTransport(responder), **opcoes)

    monkeypatch.setattr(ia.httpx, "Client", cliente_falso)
    dados = {
        "nome": "Recepção", "provedor": "groq", "modelo": "modelo-teste",
        "tom": "Acolhedor", "prompt": "Responda em português", "chave": "credencial-de-teste",
    }
    resposta = cliente.post(ROTA, headers=gestor, json=dados)
    assert resposta.status_code == 201, resposta.text
    assert resposta.json()["temChave"] and "credencial-de-teste" not in resposta.text
    codigo = resposta.json()["id"]
    with FabricaSessao() as banco:
        assistente = banco.get(AssistenteIA, codigo)
        assert b"credencial-de-teste" not in assistente.chave_cifrada
    rota = f"{ROTA}/{codigo}"
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    assert cliente.get(ROTA, headers=ana["h"]).status_code == 403
    assert cliente.post(rota + "/testar", headers=ana["h"], json={"pergunta": "Oi"}).status_code == 403
    resposta = cliente.post(rota + "/testar", headers=gestor, json={"pergunta": "Oi"})
    resultado = resposta.json()
    assert resultado.pop("duracaoMs") >= 0 and resultado.pop("modelo") == "modelo-teste"
    assert resultado == {
        "texto": "Olá, como posso ajudar?", "tokensEntrada": 10, "tokensSaida": 6, "orientacoes": [], "fontes": [],
    }
    assert chamada == {
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "autorizacao": "Bearer credencial-de-teste",
    }
    caminho_orientacoes = rota + "/orientacoes"
    instrucao = "Use o prazo da base de conhecimento."
    assert cliente.put(caminho_orientacoes, headers=gestor, json={
        "orientacoes": [{"palavras": ["entrega"], "instrucao": instrucao}],
    }).status_code == 200
    assert cliente.post(rota + "/testar", headers=gestor, json={"pergunta": "Qual a entrega?"}).json()["orientacoes"] == []
    assert cliente.post(rota + "/testar", headers=gestor, json={
        "pergunta": "Qual a entrega?", "rascunho": True,
    }).json()["orientacoes"] == [instrucao]
    assert cliente.post(caminho_orientacoes + "/publicar", headers=gestor).status_code == 200
    assert cliente.post(
        rota + "/testar", headers=gestor, json={"pergunta": "Como é a entrega?"},
    ).json()["orientacoes"] == [instrucao]
    del dados["chave"]
    assert cliente.put(rota, headers=gestor, json=dados).json()["temChave"]
    dados["provedor"] = "openai_compativel"
    assert not cliente.put(rota, headers=gestor, json=dados).json()["temChave"]
    assert cliente.post(rota + "/testar", headers=gestor, json={"pergunta": "Oi"}).status_code == 409
    assert cliente.delete(rota, headers=gestor).status_code == 204
