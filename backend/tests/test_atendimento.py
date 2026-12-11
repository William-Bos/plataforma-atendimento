import pytest
from sqlalchemy import select
from starlette.websockets import WebSocketDisconnect

from app.db import FabricaSessao
from app.modelos import EventoConversa
from tests.conftest import cliente_escreve, criar_atendente


def _conversa(cliente, cabecalho, conversa_id):
    return cliente.get(f"/api/conversas/{conversa_id}", headers=cabecalho).json()


def _celular(cliente, cabecalho, telefone="5511988887777"):
    return cliente.get("/api/simulador/mensagens", headers=cabecalho, params={"telefone": telefone}).json()


def _offline(cliente, cabecalho):
    cliente.put("/api/eu/presenca", headers=cabecalho, json={"presenca": "OFFLINE"})


def test_bot_da_boas_vindas_e_menu_de_setores(cliente, gestor):
    conversa_id = cliente_escreve(cliente, gestor, "Oi")
    respostas = _celular(cliente, gestor)
    assert "Olá, Marina!" in respostas[-1]["texto"]
    assert [o["texto"] for o in respostas[-1]["opcoes"]] == ["Agendamento", "Financeiro", "Dúvidas"]
    assert _conversa(cliente, gestor, conversa_id)["estado"] == "BOT"


def test_escolha_vai_para_fila_e_distribui_para_quem_esta_online(cliente, gestor):
    _offline(cliente, gestor)
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    conversa_id = cliente_escreve(cliente, gestor, "oi")
    cliente_escreve(cliente, gestor, "1")
    conversa = _conversa(cliente, gestor, conversa_id)
    assert conversa["estado"] == "FILA" and conversa["fila"] == "Agendamento"

    cliente.put("/api/eu/presenca", headers=ana["h"], json={"presenca": "ONLINE"})
    conversa = _conversa(cliente, gestor, conversa_id)
    assert conversa["estado"] == "HUMANO" and conversa["atendente"] == "Ana Lima"
    assert "Aqui é Ana" in _celular(cliente, gestor)[-1]["texto"]
    minhas = cliente.get("/api/conversas", headers=ana["h"], params={"caixa": "minhas"}).json()
    assert [c["id"] for c in minhas] == [conversa_id]


def test_escolha_pelo_nome_do_setor_sem_acento(cliente, gestor):
    conversa_id = cliente_escreve(cliente, gestor, "oi")
    cliente_escreve(cliente, gestor, "quero falar com o financeiro")
    assert _conversa(cliente, gestor, conversa_id)["fila"] == "Financeiro"


def test_resposta_invalida_repete_menu(cliente, gestor):
    conversa_id = cliente_escreve(cliente, gestor, "oi")
    cliente_escreve(cliente, gestor, "9")
    assert _celular(cliente, gestor)[-1]["texto"].startswith("Não entendi.")
    assert _conversa(cliente, gestor, conversa_id)["estado"] == "BOT"


def test_distribui_para_menor_carga_e_respeita_limite(cliente, gestor):
    _offline(cliente, gestor)
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1], limite=1)
    bruno = criar_atendente(cliente, gestor, "Bruno Reis", "bruno@sorrisopleno.com.br", [1], limite=1)
    for pessoa in (ana, bruno):
        cliente.put("/api/eu/presenca", headers=pessoa["h"], json={"presenca": "ONLINE"})
    ids = []
    for i in range(3):
        telefone = f"551190000000{i}"
        ids.append(cliente_escreve(cliente, gestor, "oi", telefone=telefone, nome=f"Cliente {i}"))
        cliente_escreve(cliente, gestor, "1", telefone=telefone)
    estados = [_conversa(cliente, gestor, i) for i in ids]
    assert {e["atendente"] for e in estados[:2]} == {"Ana Lima", "Bruno Reis"}
    assert estados[2]["estado"] == "FILA"

    # Ana encerra a dela e recebe a terceira automaticamente
    da_ana = next(e["id"] for e in estados[:2] if e["atendente"] == "Ana Lima")
    cliente.post(f"/api/conversas/{da_ana}/encerrar", headers=ana["h"])
    assert _conversa(cliente, gestor, ids[2])["atendente"] == "Ana Lima"


def test_aviso_de_posicao_na_fila_a_cada_5_minutos(cliente, gestor, relogio):
    _offline(cliente, gestor)
    cliente_escreve(cliente, gestor, "oi")
    cliente_escreve(cliente, gestor, "1")
    total = len(_celular(cliente, gestor))
    cliente_escreve(cliente, gestor, "alguém aí?")
    assert len(_celular(cliente, gestor)) == total + 1  # só a mensagem do cliente
    relogio.avancar(minutes=6)
    cliente_escreve(cliente, gestor, "oi??")
    assert "1º da fila" in _celular(cliente, gestor)[-1]["texto"]


def test_responder_nota_e_transferencias(cliente, gestor):
    _offline(cliente, gestor)
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [2])
    conversa_id = cliente_escreve(cliente, gestor, "oi")
    assert cliente.post(f"/api/conversas/{conversa_id}/responder", headers=gestor,
                        json={"texto": "Olá"}).status_code == 409  # precisa assumir antes
    assert cliente.post(f"/api/conversas/{conversa_id}/assumir", headers=gestor).status_code == 200
    cliente.post(f"/api/conversas/{conversa_id}/responder", headers=gestor, json={"texto": "Em que posso ajudar?"})
    cliente.post(f"/api/conversas/{conversa_id}/notas", headers=gestor, json={"texto": "Paciente VIP"})
    textos = [m["texto"] for m in _celular(cliente, gestor)]
    assert "Em que posso ajudar?" in textos and "Paciente VIP" not in textos

    # Ana não mexe na conversa da Helena
    assert cliente.post(f"/api/conversas/{conversa_id}/encerrar", headers=ana["h"]).status_code == 403

    # transferir para fila sem ninguém online deixa na FILA
    cliente.put("/api/eu/presenca", headers=ana["h"], json={"presenca": "OFFLINE"})
    resposta = cliente.post(f"/api/conversas/{conversa_id}/transferir", headers=gestor, json={"filaId": 2})
    assert resposta.json()["estado"] == "FILA" and resposta.json()["fila"] == "Financeiro"

    # transferir para pessoa atribui direto
    resposta = cliente.post(f"/api/conversas/{conversa_id}/transferir", headers=gestor,
                            json={"usuarioId": ana["id"]})
    assert resposta.json()["estado"] == "HUMANO" and resposta.json()["atendente"] == "Ana Lima"

    # devolver ao bot e encerrar
    assert cliente.post(f"/api/conversas/{conversa_id}/devolver", headers=ana["h"]).json()["estado"] == "BOT"
    assert cliente.post(f"/api/conversas/{conversa_id}/encerrar", headers=ana["h"]).status_code == 403
    assert cliente.post(f"/api/conversas/{conversa_id}/encerrar", headers=gestor).json()["estado"] == "ENCERRADA"

    with FabricaSessao() as s:
        tipos = list(s.scalars(select(EventoConversa.tipo).where(EventoConversa.conversa_id == conversa_id)
                               .order_by(EventoConversa.id)))
    assert tipos == ["assumiu", "transferencia_fila", "transferencia_pessoa", "devolvida_ao_bot", "encerrada"]


def test_cliente_que_volta_abre_nova_conversa(cliente, gestor):
    primeira = cliente_escreve(cliente, gestor, "oi")
    cliente.post(f"/api/conversas/{primeira}/encerrar", headers=gestor)
    segunda = cliente_escreve(cliente, gestor, "voltei")
    assert segunda != primeira
    assert _conversa(cliente, gestor, segunda)["estado"] == "BOT"
    assert cliente.post(f"/api/conversas/{primeira}/assumir", headers=gestor).status_code == 409


def test_fora_do_horario_avisa(cliente, gestor, relogio):
    _offline(cliente, gestor)
    relogio.avancar(hours=10)  # 20h em São Paulo
    cliente_escreve(cliente, gestor, "oi")
    cliente_escreve(cliente, gestor, "2")
    assert "fora do horário" in _celular(cliente, gestor)[-1]["texto"]


def test_atendente_so_ve_fila_dos_seus_setores(cliente, gestor):
    _offline(cliente, gestor)
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    cliente.put("/api/eu/presenca", headers=ana["h"], json={"presenca": "AUSENTE"})
    conversa_id = cliente_escreve(cliente, gestor, "oi")
    cliente_escreve(cliente, gestor, "2")
    assert cliente.get("/api/conversas", headers=ana["h"], params={"caixa": "fila"}).json() == []
    assert len(cliente.get("/api/conversas", headers=gestor, params={"caixa": "fila"}).json()) == 1
    rota = f"/api/conversas/{conversa_id}"
    assert cliente.get("/api/conversas", headers=ana["h"], params={"caixa": "todas"}).json() == []
    assert cliente.get(rota, headers=ana["h"]).status_code == 403
    assert cliente.get(rota + "/mensagens", headers=ana["h"]).status_code == 403
    assert cliente.post(rota + "/assumir", headers=ana["h"]).status_code == 403
    assert cliente.post(rota + "/notas", headers=ana["h"], json={"texto": "Nota indevida"}).status_code == 403


def test_membro_da_fila_pode_assumir_conversa(cliente, gestor):
    _offline(cliente, gestor)
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [2])
    conversa_id = cliente_escreve(cliente, gestor, "oi")
    cliente_escreve(cliente, gestor, "2")
    rota = f"/api/conversas/{conversa_id}"
    assert cliente.get(rota + "/mensagens", headers=ana["h"]).status_code == 200
    assert cliente.post(rota + "/notas", headers=ana["h"], json={"texto": "Nota"}).status_code == 403
    assert cliente.post(rota + "/assumir", headers=ana["h"]).status_code == 200
    assert cliente.post(rota + "/notas", headers=ana["h"], json={"texto": "Nota"}).status_code == 201


def test_tempo_real_autentica_e_envia_aviso_sem_dados_pessoais(cliente, gestor):
    with cliente.websocket_connect("/api/ws") as ws:
        ws.send_text("token-invalido")
        with pytest.raises(WebSocketDisconnect) as erro:
            ws.receive_json()
        assert erro.value.code == 4401

    with cliente.websocket_connect("/api/ws") as ws:
        ws.send_text(gestor["Authorization"].removeprefix("Bearer "))
        assert ws.receive_json() == {"tipo": "conectado"}
        cliente_escreve(cliente, gestor, "oi")
        assert ws.receive_json() == {"tipo": "conversa"}
