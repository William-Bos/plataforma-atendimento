from app.config import configuracao
from app.db import FabricaSessao
from app.modelos import EventoConversa, Mensagem
from tests.conftest import cliente_escreve, criar_atendente


def test_relatorio_periodo_primeira_resposta_e_estimativas(cliente, gestor, relogio, monkeypatch):
    monkeypatch.setattr(configuracao(), "conecta_token", "token-teste")
    cliente_escreve(cliente, gestor, "Conversa simulada")
    assert cliente.post("/api/conecta/entrada", headers={"Authorization": "Bearer token-teste"}, json={
        "conta": "5511900000000", "telefone": "5511987112222", "id": "real-teste", "nome": "Contato", "texto": "Oi",
    }).status_code == 204
    conversas = cliente.get("/api/conversas", headers=gestor, params={"caixa": "bot", "busca": "5511987112222"}).json()
    conversa = conversas[0]["id"]
    rota = f"/api/conversas/{conversa}"
    relogio.avancar(seconds=120)
    assert cliente.post(rota + "/assumir", headers=gestor).status_code == 200
    mensagem = cliente.post(rota + "/responder", headers=gestor, json={"texto": "Como posso ajudar?"}).json()["id"]
    with FabricaSessao.begin() as banco:
        banco.get(Mensagem, mensagem).categoria_cobrada = "utility"
        banco.add(EventoConversa(conversa_id=conversa, tipo="ia_copiloto", detalhe={
            "provedor": "groq", "modelo": "teste", "tokens_entrada": 1000, "tokens_saida": 500,
        }))
    assert cliente.put("/api/relatorios/tarifas/ia", headers=gestor, json={
        "chave": "groq:teste", "entrada": "20", "saida": "40",
    }).status_code == 204
    assert cliente.put("/api/relatorios/tarifas/whatsapp", headers=gestor, json={
        "categoria": "utility", "valor": "0.25",
    }).status_code == 204
    periodo = {"inicio": "2026-12-09", "fim": "2026-12-09"}
    resposta = cliente.get("/api/relatorios", headers=gestor, params=periodo)
    assert resposta.status_code == 200, resposta.text
    dados = resposta.json()
    assert dados["conversasEntraram"] == 1 and dados["primeiraRespostaSegundos"] == 120
    assert dados["ia"][0]["custoEstimado"] == "0.04"
    assert dados["whatsapp"][0]["custoEstimado"] == "0.25"
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    assert cliente.get("/api/relatorios", headers=ana["h"], params=periodo).status_code == 403
