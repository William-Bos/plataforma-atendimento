from app.config import configuracao
from tests.test_fluxos import criar_fluxo, lig, no


def test_pergunta_sem_fonte_pode_virar_resposta_aprovada_e_reutilizada(cliente, gestor, monkeypatch):
    monkeypatch.setattr(configuracao(), "conecta_token", "token-teste")
    resposta = cliente.post("/api/assistentes-ia", headers=gestor, json={
        "nome": "Ajuda", "provedor": "ollama", "modelo": "teste", "tom": "Direto", "prompt": "Responda em português",
    })
    codigo = resposta.json()["id"]
    criar_fluxo(cliente, gestor, "FAQ no canal", [
        no("ia", "responder_ia", assistente_id=codigo, pergunta="{{mensagem}}"),
        no("fim", "fim"),
    ], [lig("inicio", "ia"), lig("ia", "fim", "ok")], gatilho={"tipo": "qualquer"})
    pergunta = "Qual o horário de retirada?"
    dados = {"conta": "5511900000000", "nome": "Contato", "texto": pergunta}
    cabecalho = {"Authorization": "Bearer token-teste"}
    for sufixo in ("1", "2"):
        assert cliente.post("/api/conecta/entrada", headers=cabecalho, json={
            **dados, "id": "msg-" + sufixo, "telefone": "551198888777" + sufixo,
        }).status_code == 204
    itens = cliente.get("/api/aprendizado-ia", headers=gestor).json()
    assert [item["pergunta"] for item in itens] == [pergunta]
    gabarito = "A retirada funciona das 9h às 17h."
    rota = f"/api/aprendizado-ia/{itens[0]['id']}"
    assert cliente.put(rota, headers=gestor, json={
        "estado": "aprovada", "pergunta": pergunta, "resposta": gabarito,
    }).status_code == 200
    assert cliente.post("/api/conecta/entrada", headers=cabecalho, json={
        **dados, "id": "msg-3", "telefone": "5511988887773",
    }).status_code == 204
    conversas = cliente.get("/api/conversas", headers=gestor, params={"caixa": "bot", "busca": "5511988887773"}).json()
    mensagens = cliente.get(f"/api/conversas/{conversas[0]['id']}/mensagens", headers=gestor).json()
    assert mensagens[-1]["texto"] == gabarito and mensagens[-1]["origem"] == "ia"
    assert cliente.post(f"/api/conversas/{conversas[0]['id']}/mensagens/{mensagens[-1]['id']}/aprendizado",
                        headers=gestor, json={"parecer": "util"}).status_code == 204
    assert cliente.get("/api/aprendizado-ia", headers=gestor).json()[0]["parecer"] == "util"
