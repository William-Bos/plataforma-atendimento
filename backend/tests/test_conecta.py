from sqlalchemy import select

from app.canais import conecta
from app.config import configuracao
from app.db import FabricaSessao
from app.modelos import Contato, Mensagem, TipoMensagem
from tests.conftest import cliente_escreve, criar_atendente


def test_entrada_conecta_deduplica_respeita_modo_teste_e_separa_simulador(cliente, gestor, monkeypatch, relogio):
    monkeypatch.setattr(configuracao(), "conecta_token", "token-teste")
    monkeypatch.setattr(configuracao(), "conecta_url", "http://conecta")
    cabecalho = {"Authorization": "Bearer token-teste"}
    numero = "5511988887777"
    dados = {"id": "mensagem-1", "conta": "5511900000000", "telefone": numero, "nome": "Marina", "texto": "oi"}
    rota = "/api/conecta/entrada"
    assert cliente.post(rota, headers=gestor, json=dados).status_code == 401
    assert cliente.put("/api/empresa/modo-teste", headers=gestor, json={
        "ativo": True, "numeros": [numero],
    }).status_code == 200
    simulada = cliente_escreve(cliente, gestor, "teste", telefone=numero)
    assert cliente.post(rota, headers=cabecalho, json={**dados, "telefone": "5521977776666"}).status_code == 204
    assert cliente.post(rota, headers=cabecalho, json=dados).status_code == 204
    assert cliente.post(rota, headers=cabecalho, json=dados).status_code == 204
    resposta = cliente.get("/api/simulador/mensagens", headers=gestor, params={"telefone": numero})
    assert all(msg["texto"] != "oi" for msg in resposta.json())
    with FabricaSessao() as banco:
        assert banco.scalar(select(Contato.id).where(Contato.telefone == "5521977776666")) is None
        mensagem = banco.scalars(select(Mensagem).where(Mensagem.id_externo.is_not(None))).one()
        assert mensagem.conversa_id != simulada and mensagem.tipo == TipoMensagem.ENTRADA
        pendente = banco.scalars(select(Mensagem).where(Mensagem.envio_pendente.is_(True))).one()
        assert pendente.conversa_id == mensagem.conversa_id
        id_envio = pendente.id

    envios = []
    assert cliente.put("/api/conecta/ajustes", headers=gestor, json={"digitando": True, "intervalo": 5}).status_code == 200
    monkeypatch.setattr(conecta, "chamar", lambda metodo, caminho, **dados: envios.append(dados["json"]))
    assert conecta.enviar_pendentes()
    assert cliente.post(rota, headers=cabecalho, json={**dados, "id": "mensagem-2", "texto": "texto sem opção"}).status_code == 204
    assert not conecta.enviar_pendentes()
    assert [envio["id"] for envio in envios] == [id_envio]
    assert envios[0]["digitando"] is True
    relogio.avancar(seconds=5)
    assert conecta.enviar_pendentes()
    assert len(envios) == 2

    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    assert cliente.get("/api/conecta/estado", headers=ana["h"]).status_code == 403
    assert cliente.get("/api/conecta/ajustes", headers=ana["h"]).status_code == 403
    assert cliente.put("/api/conecta/ajustes", headers=gestor, json={"digitando": False, "intervalo": 61}).status_code == 422
    monkeypatch.setattr(conecta, "chamar", lambda *_: {"estado": "aguardando_qr", "qr": "imagem-privada"})
    assert cliente.get("/api/conecta/estado-atendimento", headers=ana["h"]).json() == {"estado": "aguardando_qr"}
