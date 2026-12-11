from app.canais import conecta
from app.config import configuracao
from app.servicos import campanhas


def test_campanha_previa_pausa_intervalo_descadastro_e_modo_teste(cliente, gestor, relogio, monkeypatch):
    config = configuracao()
    monkeypatch.setattr(config, "conecta_token", "token-teste")
    monkeypatch.setattr(config, "conecta_url", "http://conecta")
    cabecalho = {"Authorization": "Bearer token-teste"}
    respondidas = []
    monkeypatch.setattr(conecta, "chamar", lambda metodo, caminho, **dados: respondidas.append(dados["json"]))
    primeiro, bloqueado = "5511988101010", "5511988202020"
    assert cliente.put("/api/empresa/modo-teste", headers=gestor, json={
        "ativo": True, "numeros": [primeiro, bloqueado],
    }).status_code == 200

    def escrever(telefone, texto, codigo):
        return cliente.post("/api/conecta/entrada", headers=cabecalho, json={
            "id": codigo, "conta": "5511900000000", "telefone": telefone, "nome": "Contato de teste", "texto": texto,
        })

    assert escrever(bloqueado, "Oi", "entrada-1").status_code == 204
    assert conecta.enviar_pendentes()
    assert escrever(bloqueado, "SAIR", "entrada-2").status_code == 204
    respondidas.clear()
    csv = ("telefone;nome;consentimento;origem\n"
           f"{primeiro};Marina;sim;Cadastro\n{bloqueado};Bruno;sim;Cadastro\n"
           "5511988303030;Outro;sim;Cadastro\n5511988404040;Sem consentimento;nao;Cadastro\n")
    previa = cliente.post("/api/campanhas/previa", headers=gestor, json={"csv": csv}).json()
    assert previa["aptosAgora"] == 1 and previa["importados"] == 3 and previa["semConsentimento"] == 1
    canal = cliente.get("/api/campanhas/canais", headers=gestor).json()[0]["id"]
    cadastro = cliente.post("/api/campanhas", headers=gestor, json={
        "csv": csv, "titulo": "Lançamento", "canalId": canal, "texto": "Olá {{nome}}", "intervalo": 5,
    })
    assert cadastro.status_code == 201, cadastro.text
    rota = f"/api/campanhas/{cadastro.json()['id']}/acao"
    assert not campanhas.avancar()
    assert cliente.post(rota, headers=gestor, json={"acao": "iniciar"}).status_code == 200
    assert campanhas.avancar()
    assert cliente.post(rota, headers=gestor, json={"acao": "pausar"}).status_code == 200
    relogio.avancar(seconds=8)
    assert not conecta.enviar_pendentes()
    assert cliente.post(rota, headers=gestor, json={"acao": "iniciar"}).status_code == 200
    assert conecta.enviar_pendentes()
    assert [envio["telefone"] for envio in respondidas] == [primeiro]
    assert "Olá Marina" in respondidas[0]["texto"] and "SAIR" in respondidas[0]["texto"]
    assert not campanhas.avancar()
    relogio.avancar(seconds=5)
    assert campanhas.avancar() and campanhas.avancar() and campanhas.avancar()
    assert not conecta.enviar_pendentes()
    resumo = cliente.get("/api/campanhas", headers=gestor).json()[0]
    assert resumo["estado"] == "concluida" and resumo["ignoradas"] == 2 and resumo["enviadas"] == 1
