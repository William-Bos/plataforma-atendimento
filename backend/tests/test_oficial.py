import hashlib
import hmac
import json

from app.canais import oficial
from app.config import configuracao


def test_oficial_valida_assinatura_modo_teste_e_status(cliente, gestor, monkeypatch):
    config = configuracao()
    monkeypatch.setattr(config, "meta_app_secret", "segredo-teste")
    monkeypatch.setattr(config, "meta_verify_token", "verificacao-teste")
    monkeypatch.setattr(config, "ia_chave_criptografia", "a1" * 32)
    assert cliente.put("/api/empresa/modo-teste", headers=gestor, json={
        "ativo": True, "numeros": ["5511988887777"],
    }).status_code == 200
    cadastro = cliente.put("/api/oficial/configuracao", headers=gestor, json={
        "numeroId": "123456789", "contaId": "987654321", "token": "acesso-teste",
    })
    assert cadastro.status_code == 200 and cadastro.json()["temToken"] and "acesso-teste" not in cadastro.text
    rota = "/api/oficial/webhook"
    assert cliente.get(rota, params={
        "hub.mode": "subscribe", "hub.verify_token": "verificacao-teste", "hub.challenge": "123",
    }).text == "123"

    def notificar(valor, assinatura_valida=True):
        dados = {"entry": [{"id": "987654321", "changes": [
            {"value": {"metadata": {"phone_number_id": "123456789"}, **valor}},
        ]}]}
        corpo = json.dumps(dados).encode()
        assinatura = hmac.new(b"segredo-teste", corpo, hashlib.sha256).hexdigest()
        return cliente.post(rota, content=corpo, headers={
            "X-Hub-Signature-256": "sha256=" + (assinatura if assinatura_valida else "invalida"),
        })

    entrada = {"id": "wamid.entrada", "from": "5511988887777", "type": "text", "text": {"body": "Oi"}}
    assert notificar({"messages": [entrada]}, assinatura_valida=False).status_code == 401
    assert notificar({"messages": [entrada, entrada, {**entrada, "id": "outro", "from": "5511988881111"}]}).status_code == 200
    conversas = cliente.get("/api/conversas", headers=gestor, params={"caixa": "bot"}).json()
    assert len(conversas) == 1 and conversas[0]["canalTipo"] == "OFICIAL"
    caminho = f"/api/conversas/{conversas[0]['id']}"
    mensagens = cliente.get(caminho + "/mensagens", headers=gestor).json()
    assert [item["texto"] for item in mensagens if item["tipo"] == "ENTRADA"] == ["Oi"]

    envios = []

    def graph(canal, metodo, caminho, **dados):
        if metodo == "GET":
            assert caminho == "987654321/message_templates"
            return {"data": [
                {"name": "boas_vindas", "language": "pt_BR", "status": "APPROVED",
                 "components": [{"type": "BODY", "text": "Olá {{1}}!"}]},
                {"name": "aguardando", "language": "pt_BR", "status": "PENDING",
                 "components": [{"type": "BODY", "text": "Modelo pendente"}]},
            ]}
        assert metodo == "POST" and caminho == "123456789/messages"
        assert dados["json"]["to"] == "5511988887777"
        envios.append(dados["json"])
        return {"messages": [{"id": f"wamid.saida{len(envios)}"}]}

    monkeypatch.setattr(oficial, "chamar", graph)
    assert oficial.enviar_pendente()
    assert notificar({"statuses": [{"id": "wamid.saida1", "status": "delivered"}]}).status_code == 200
    assert notificar({"statuses": [{"id": "wamid.saida1", "status": "sent"}]}).status_code == 200
    mensagens = cliente.get(caminho + "/mensagens", headers=gestor).json()
    assert mensagens[-1]["entrega"] == "entregue"
    assert cliente.post(caminho + "/assumir", headers=gestor).status_code == 200
    assert oficial.enviar_pendente()
    modelos = cliente.get(caminho + "/modelos-oficial", headers=gestor).json()
    assert [modelo["nome"] for modelo in modelos] == ["boas_vindas"]
    resposta = cliente.post(caminho + "/modelos-oficial", headers=gestor, json={
        "nome": "boas_vindas", "idioma": "pt_BR", "valores": ["Marina"],
    })
    assert resposta.status_code == 201 and resposta.json()["texto"] == "Olá Marina!"
    assert oficial.enviar_pendente()
    assert envios[-1]["template"]["components"][0]["parameters"] == [{"type": "text", "text": "Marina"}]
