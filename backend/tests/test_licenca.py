from datetime import timedelta

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.config import configuracao
from app.relogio import agora
from app.servicos.licenca import DadosLicenca, emitir


def test_licenca_offline_controla_edicao_e_permite_renovar(cliente, gestor, relogio, monkeypatch):
    chave = Ed25519PrivateKey.generate()
    instalacao = "a1" * 16
    monkeypatch.setattr(configuracao(), "licenca_chave_publica", chave.public_key().public_bytes_raw().hex())
    monkeypatch.setattr(configuracao(), "licenca_instalacao", instalacao)
    rota = "/api/licenca"
    assert cliente.get(rota, headers=gestor).json()["estado"] == "pendente"
    assert cliente.get("/api/conversas", headers=gestor).status_code == 200
    ajustes = "/api/conecta/ajustes"
    entrada = {"digitando": False, "intervalo": 2}
    assert cliente.put(ajustes, headers=gestor, json=entrada).status_code == 402

    def codigo(edicao, *, id_instalacao=instalacao, dias=0):
        dados = DadosLicenca(instalacao=id_instalacao, edicoes={edicao}, vence_em=agora().date() + timedelta(days=dias))
        return emitir(dados, chave)

    for invalido in ("token.invalido", codigo("conecta", id_instalacao="bc" * 16), codigo("conecta", dias=-1)):
        assert cliente.put(rota, headers=gestor, json={"codigo": invalido}).status_code == 422
    oficial = codigo("oficial")
    assert cliente.put(rota, headers=gestor, json={"codigo": oficial}).status_code == 200
    assert cliente.put(ajustes, headers=gestor, json=entrada).status_code == 402
    assert cliente.put(rota, headers=gestor, json={"codigo": codigo("conecta")}).json()["edicoes"] == ["conecta"]
    assert cliente.put(ajustes, headers=gestor, json=entrada).status_code == 200

    relogio.avancar(hours=11)
    assert cliente.get(rota, headers=gestor).json()["estado"] == "vencida"
    assert cliente.put(ajustes, headers=gestor, json=entrada).status_code == 402
    assert cliente.put(rota, headers=gestor, json={"codigo": codigo("conecta", dias=1)}).status_code == 200
