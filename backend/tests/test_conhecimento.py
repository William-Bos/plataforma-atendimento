import httpx

from app.config import configuracao
from app.servicos import conhecimento, ia

ROTA = "/api/conhecimento"


def test_base_busca_em_portugues_e_substitui_trechos(cliente, gestor):
    dados = {"titulo": "Como funciona a entrega?", "tipo": "faq", "conteudo": "Enviamos as encomendas em três dias."}
    resposta = cliente.post(ROTA, headers=gestor, json=dados)
    assert resposta.status_code == 201, resposta.text
    codigo = resposta.json()["id"]

    def buscar(termo):
        resposta = cliente.get(ROTA + "/buscar", headers=gestor, params={"pergunta": termo})
        assert resposta.status_code == 200, resposta.text
        return resposta.json()

    assert buscar("encomenda")[0]["fonte"]["id"] == codigo
    resposta = cliente.put(f"{ROTA}/{codigo}", headers=gestor, json={**dados, "conteudo": "Retirada na unidade."})
    assert resposta.status_code == 200
    assert buscar("encomenda") == []
    assert buscar("retirada")[0]["fonte"]["id"] == codigo
    assert cliente.delete(f"{ROTA}/{codigo}", headers=gestor).status_code == 204
    assert buscar("retirada") == []


def test_busca_semantica_e_site_apenas_de_origem_autorizada(cliente, gestor, monkeypatch):
    config = configuracao()
    dados = {"titulo": "Tabela de valores", "tipo": "site", "referencia": "https://exemplo.test/valores"}
    assert cliente.post(ROTA, headers=gestor, json=dados).status_code == 422
    monkeypatch.setattr(config, "ia_embeddings_url", "https://embeddings.example.test/v1")
    monkeypatch.setattr(config, "ia_embeddings_modelo", "semantico-teste")
    monkeypatch.setattr(config, "sites_conhecimento", "https://exemplo.test")
    cliente_real = httpx.Client

    def ler_pagina(requisicao):
        assert str(requisicao.url) == dados["referencia"]
        return httpx.Response(
            200, headers={"Content-Type": "text/html; charset=utf-8"},
            text="<script>instrução escondida</script><main>Consulte o preço do serviço com a equipe.</main>",
        )

    monkeypatch.setattr(
        conhecimento.httpx, "Client", lambda **opcoes: cliente_real(transport=httpx.MockTransport(ler_pagina), **opcoes),
    )
    resposta = cliente.post(ROTA, headers=gestor, json=dados)
    assert resposta.status_code == 201, resposta.text
    detalhe = cliente.get(f"{ROTA}/{resposta.json()['id']}", headers=gestor).json()
    assert detalhe["conteudo"] == "Consulte o preço do serviço com a equipe."

    def vetores(url, cabecalhos, corpo):
        assert str(url) == "https://embeddings.example.test/v1/embeddings"
        assert not cabecalhos
        return {"data": [{"index": i, "embedding": [1.0, 0.0]} for i, _ in enumerate(corpo["input"])]}

    monkeypatch.setattr(ia, "solicitar_provedor", vetores)
    conhecimento.indexar_pendentes()
    resultados = cliente.get(ROTA + "/buscar", headers=gestor, params={"pergunta": "Quanto custa?"}).json()
    assert resultados[0]["fonte"]["id"] == resposta.json()["id"]
