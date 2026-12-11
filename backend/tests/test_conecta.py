from sqlalchemy import select

from app.canais import conecta
from app.config import configuracao
from app.db import FabricaSessao
from app.modelos import Contato, Mensagem, TipoMensagem
from tests.conftest import cliente_escreve


def test_entrada_conecta_deduplica_respeita_modo_teste_e_separa_simulador(cliente, gestor, monkeypatch):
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
    monkeypatch.setattr(conecta, "chamar", lambda metodo, caminho, **dados: envios.append(dados["json"]))
    conecta.enviar_pendentes()
    conecta.enviar_pendentes()
    assert [envio["id"] for envio in envios] == [id_envio]
