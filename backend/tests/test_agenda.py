from concurrent.futures import ThreadPoolExecutor

from app.config import configuracao
from tests.test_fluxos import criar_fluxo, escrever, lig, no, textos_do_bot


def test_agenda_disputa_horario_reagenda_e_cancela(cliente, gestor, monkeypatch):
    monkeypatch.setattr(configuracao(), "conecta_token", "token-teste")
    horarios = "/api/agenda/horarios"
    dados = {"recurso": "Visita", "inicioLocal": "2026-12-10T10:30", "duracao": 30}
    primeira = cliente.post(horarios, headers=gestor, json=dados)
    assert primeira.status_code == 201, primeira.text
    assert primeira.json()["inicio"].startswith("2026-12-10T13:30:00")
    assert cliente.post(horarios, headers=gestor, json={**dados, "inicioLocal": "2026-12-10T10:45"}).status_code == 422
    fluxo = criar_fluxo(cliente, gestor, "Agenda", [
        no("ag", "agenda", recurso="Visita"), no("ok", "mensagem", texto="Você escolheu {{agenda_horario}}"),
        no("erro", "mensagem", texto="Esse horário ficou indisponível"), no("f", "fim"),
    ], [
        lig("inicio", "ag"), lig("ag", "ok", "ok"), lig("ag", "erro", "indisponivel"),
        lig("ok", "f"), lig("erro", "f"),
    ], gatilho={"tipo": "primeira_mensagem"})

    escrever(cliente, gestor, "Quero agendar", fluxoId=fluxo)
    escrever(cliente, gestor, "1")
    assert textos_do_bot(cliente, gestor)[-1].startswith("Você escolheu")
    assert cliente.get(horarios, headers=gestor).json()[0]["reservaId"] is None

    def entrada(pessoa, texto, rodada):
        resposta = cliente.post("/api/conecta/entrada", headers={"Authorization": "Bearer token-teste"}, json={
            "id": pessoa + rodada, "conta": "5511900000000", "telefone": pessoa, "nome": pessoa, "texto": texto,
        })
        assert resposta.status_code == 204, resposta.text

    pessoas = ("5511899990001", "5511899990002")
    for pessoa in pessoas:
        entrada(pessoa, "Quero agendar", "1")
    with ThreadPoolExecutor(max_workers=2) as agentes:
        list(agentes.map(lambda p: entrada(p, "1", "2"), pessoas))
    reservados = [item for item in cliente.get(horarios, headers=gestor).json() if item["reservaId"]]
    assert len(reservados) == 1
    destino = cliente.post(horarios, headers=gestor, json={**dados, "inicioLocal": "2026-12-10T11:30"}).json()["id"]
    caminho = f"/api/agenda/reservas/{reservados[0]['reservaId']}"
    assert cliente.put(caminho, headers=gestor, json={"horarioId": destino}).status_code == 204
    itens = cliente.get(horarios, headers=gestor).json()
    assert [item["id"] for item in itens if item["reservaId"]] == [destino]
    assert cliente.delete(caminho, headers=gestor).status_code == 204
    assert all(not item["reservaId"] for item in cliente.get(horarios, headers=gestor).json())
