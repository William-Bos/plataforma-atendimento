from tests.conftest import entrar


def test_primeira_configuracao_cria_empresa_gestor_e_filas(cliente, gestor):
    assert cliente.get("/api/instalacao").json()["instalada"] is True
    empresa = cliente.get("/api/empresa").json()
    assert empresa["nome"] == "Clínica Sorriso Pleno"
    filas = cliente.get("/api/filas", headers=gestor).json()
    assert [f["nome"] for f in filas] == ["Agendamento", "Financeiro", "Dúvidas"]
    eu = cliente.get("/api/eu", headers=gestor).json()
    assert eu["perfil"] == "GESTOR"


def test_nao_instala_duas_vezes(cliente, gestor):
    resposta = cliente.post("/api/instalacao", json={
        "empresa": "Outra", "nome": "Fulano", "email": "f@x.com", "senha": "senha-forte-9"})
    assert resposta.status_code == 409


def test_login_errado_e_rotas_protegidas(cliente, gestor):
    assert cliente.post("/api/login", json={"email": "helena@sorrisopleno.com.br", "senha": "x"}).status_code == 401
    assert cliente.get("/api/conversas").status_code == 401
    assert entrar(cliente, "HELENA@sorrisopleno.com.br", "senha-forte-1")


def test_sessao_vence(cliente, gestor, relogio):
    relogio.avancar(hours=13)
    assert cliente.get("/api/eu", headers=gestor).status_code == 401


def test_atendente_nao_configura(cliente, gestor):
    from tests.conftest import criar_atendente

    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    assert cliente.put("/api/empresa", headers=ana["h"], json={}).status_code == 403
    assert cliente.post("/api/filas", headers=ana["h"], json={"nome": "Nova"}).status_code == 403


def test_gestor_muda_marca(cliente, gestor):
    dados = cliente.get("/api/empresa").json() | {"nome": "Sorriso Pleno", "corPrimaria": "#7c3aed", "inatividadeMinutos": 30}
    assert cliente.put("/api/empresa", headers=gestor, json=dados).status_code == 200
    assert cliente.get("/api/empresa").json()["corPrimaria"] == "#7c3aed"


def test_login_bloqueia_apos_muitas_falhas(cliente, gestor):
    for _ in range(8):
        assert cliente.post("/api/login", json={"email": "helena@sorrisopleno.com.br", "senha": "errada-errada"}).status_code == 401
    r = cliente.post("/api/login", json={"email": "helena@sorrisopleno.com.br", "senha": "senha-forte-1"})
    assert r.status_code == 429


def test_login_bloqueia_por_ip_mesmo_trocando_de_email(cliente, gestor):
    for i in range(20):
        assert cliente.post("/api/login", json={"email": f"x{i}@teste.com", "senha": "errada-errada"}).status_code == 401
    r = cliente.post("/api/login", json={"email": "helena@sorrisopleno.com.br", "senha": "senha-forte-1"})
    assert r.status_code == 429


def test_senha_fraca_e_confirmacao(cliente):
    base = {"empresa": "Empresa X", "nome": "Fulano", "email": "fulano@x.com"}
    assert cliente.post("/api/instalacao", json=base | {"senha": "12345678"}).status_code == 422
    assert cliente.post("/api/instalacao", json=base | {"senha": "somente-letras"}).status_code == 422
    assert cliente.post("/api/instalacao", json=base | {"senha": "senha-forte-9", "confirmacao": "outra-coisa-9"}).status_code == 422


def test_troca_de_senha_exige_atual_e_encerra_outras_sessoes(cliente, gestor):
    outra = entrar(cliente, "helena@sorrisopleno.com.br", "senha-forte-1")
    troca = {"senhaAtual": "senha-forte-1", "novaSenha": "nova-senha-77", "confirmacao": "nova-senha-77"}
    assert cliente.post("/api/eu/senha", headers=gestor, json=troca | {"senhaAtual": "errada"}).status_code == 403
    assert cliente.post("/api/eu/senha", headers=gestor, json=troca | {"confirmacao": "diferente-77"}).status_code == 422
    assert cliente.post("/api/eu/senha", headers=gestor, json=troca).status_code == 204
    assert cliente.get("/api/eu", headers=outra).status_code == 401
    assert cliente.get("/api/eu", headers=gestor).status_code == 200
    assert cliente.post("/api/login", json={"email": "helena@sorrisopleno.com.br", "senha": "nova-senha-77"}).status_code == 200


def test_login_com_autenticador(cliente, gestor):
    from app.servicos import seguranca_conta as sc

    inicio = cliente.post("/api/eu/2fa/iniciar", headers=gestor).json()
    segredo = inicio["segredo"]
    assert inicio["uri"].startswith("otpauth://totp/")
    passo = int(__import__("app.relogio", fromlist=["agora"]).agora().timestamp()) // 30
    assert cliente.post("/api/eu/2fa/ativar", headers=gestor, json={"codigo": "000000"}).status_code == 422
    ativar = cliente.post("/api/eu/2fa/ativar", headers=gestor, json={"codigo": sc._codigo(segredo, passo)})
    assert ativar.status_code == 200
    recuperacao = ativar.json()["codigosRecuperacao"]
    assert len(recuperacao) == 8
    credenciais = {"email": "helena@sorrisopleno.com.br", "senha": "senha-forte-1"}
    assert cliente.post("/api/login", json=credenciais).json()["detail"] == "2fa_necessario"
    assert cliente.post("/api/login", json=credenciais | {"codigo": "123456"}).status_code == 401
    # o mesmo código não vale duas vezes; o próximo passo vale
    assert cliente.post("/api/login", json=credenciais | {"codigo": sc._codigo(segredo, passo)}).status_code == 401
    assert cliente.post("/api/login", json=credenciais | {"codigo": sc._codigo(segredo, passo + 1)}).status_code == 200
    # código de recuperação vale uma vez só
    assert cliente.post("/api/login", json=credenciais | {"codigo": recuperacao[0]}).status_code == 200
    assert cliente.post("/api/login", json=credenciais | {"codigo": recuperacao[0]}).status_code == 401
