from app.servicos import ia
from tests.conftest import cliente_escreve, criar_atendente


def test_copiloto_exclui_notas_usa_reserva_e_nao_envia(cliente, gestor, monkeypatch):
    rota = "/api/assistentes-ia"
    dados = {"provedor": "ollama", "tom": "Direto", "prompt": "Responda em português"}
    reserva = cliente.post(rota, headers=gestor, json={**dados, "nome": "Reserva", "modelo": "reserva"}).json()
    principal = cliente.post(rota, headers=gestor, json={
        **dados, "nome": "Principal", "modelo": "principal", "reservaId": reserva["id"],
    }).json()
    conversa = cliente_escreve(cliente, gestor, "Qual o horário?")
    caminho = f"/api/conversas/{conversa}"
    assert cliente.post(caminho + "/assumir", headers=gestor).status_code == 200
    assert cliente.post(caminho + "/notas", headers=gestor, json={"texto": "Informação privada"}).status_code == 201
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    corpo = {"acao": "rascunhar", "assistenteId": principal["id"]}
    assert cliente.post(caminho + "/copiloto", headers=ana["h"], json=corpo).status_code == 403
    modelos = []

    def responder(assistente, pergunta, **contexto):
        modelos.append(assistente.modelo)
        assert "Qual o horário?" in pergunta and "Informação privada" not in pergunta
        if assistente.modelo == "principal":
            raise ia.ErroIA("Sem cota", 429)
        return ia.RespostaIA("Podemos confirmar o horário.", 27, 5)

    monkeypatch.setattr(ia, "responder", responder)
    antes = cliente.get(caminho + "/mensagens", headers=gestor).json()
    resposta = cliente.post(caminho + "/copiloto", headers=gestor, json=corpo)
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["texto"] == "Podemos confirmar o horário."
    assert modelos == ["principal", "reserva"]
    assert cliente.get(caminho + "/mensagens", headers=gestor).json() == antes
    metricas = cliente.get(rota + "/desempenho", headers=gestor).json()[0]
    assert metricas["reserva"] and metricas["modelo"] == "reserva" and metricas["tokensEntrada"] == 27
