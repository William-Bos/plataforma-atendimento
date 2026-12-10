from sqlalchemy import select

from app.canais import base
from app.db import FabricaSessao
from app.modelos import Canal, Conversa, TipoCanal
from app.servicos.atendimento import Atendimento
from tests.conftest import cliente_escreve, criar_atendente


def test_modo_teste_so_atende_numeros_liberados(cliente, gestor, monkeypatch):
    monkeypatch.setitem(base._canais, "CONECTA", base.CanalSimulado())
    assert cliente.put("/api/empresa/modo-teste", headers=gestor, json={"ativo": True, "numeros": []}).status_code == 422
    resposta = cliente.put("/api/empresa/modo-teste", headers=gestor,
                           json={"ativo": True, "numeros": ["(11) 98888-7777", "abc"]})
    assert resposta.json() == {"ativo": True, "numeros": ["(11) 98888-7777"]}
    with FabricaSessao() as s:
        canal = Canal(tipo=TipoCanal.CONECTA, nome="WhatsApp", numero="5511900000000")
        s.add(canal)
        s.commit()
        atendimento = Atendimento(s)
        assert atendimento.receber(canal, "5521977776666", "Desconhecido", "oi") is None
        assert atendimento.receber(canal, "5511988887777", "Marina", "oi") is not None
        assert len(list(s.scalars(select(Conversa)))) == 1


def test_simulador_ignora_modo_teste(cliente, gestor):
    cliente.put("/api/empresa/modo-teste", headers=gestor, json={"ativo": True, "numeros": ["11900001111"]})
    cliente_escreve(cliente, gestor, "oi", telefone="5521977776666")


def test_modo_teste_e_so_da_gestao(cliente, gestor):
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    assert cliente.get("/api/empresa/modo-teste", headers=ana["h"]).status_code == 403
    assert "numerosTeste" not in cliente.get("/api/empresa").json()
