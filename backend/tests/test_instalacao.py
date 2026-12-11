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
        "empresa": "Outra", "nome": "Fulano", "email": "f@x.com", "senha": "12345678"})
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
    dados = cliente.get("/api/empresa").json() | {"nome": "Sorriso Pleno", "corPrimaria": "#7c3aed"}
    assert cliente.put("/api/empresa", headers=gestor, json=dados).status_code == 200
    assert cliente.get("/api/empresa").json()["corPrimaria"] == "#7c3aed"


def test_login_bloqueia_apos_muitas_falhas(cliente, gestor):
    for _ in range(8):
        assert cliente.post("/api/login", json={"email": "helena@sorrisopleno.com.br", "senha": "errada-errada"}).status_code == 401
    r = cliente.post("/api/login", json={"email": "helena@sorrisopleno.com.br", "senha": "errada-errada"})
    assert r.status_code == 429
