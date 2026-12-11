from tests.conftest import criar_atendente, definir_inatividade, entrar


def _papel(cliente, gestor, nome="Supervisor teste", permissoes=("relatorios", "conversas_todas")):
    r = cliente.post("/api/papeis", headers=gestor, json={"nome": nome, "descricao": "", "permissoes": list(permissoes)})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _pessoa_com_papel(cliente, gestor, papel_id, email="sup@sorrisopleno.com.br"):
    r = cliente.post("/api/usuarios", headers=gestor, json={
        "nome": "Pessoa Teste", "email": email, "perfil": "ATENDENTE", "senha": "senha-forte-3",
        "filas": [], "limiteConversas": 3, "papelId": papel_id})
    assert r.status_code == 201, r.text
    return entrar(cliente, email, "senha-forte-3")


def test_papel_libera_so_o_que_foi_marcado(cliente, gestor):
    papel = _papel(cliente, gestor)
    h = _pessoa_com_papel(cliente, gestor, papel)
    eu = cliente.get("/api/eu", headers=h).json()
    assert set(eu["permissoes"]) == {"relatorios", "conversas_todas"}
    assert cliente.get("/api/relatorios?inicio=2026-01-01&fim=2026-01-31", headers=h).status_code == 200
    # o que o papel não liberou continua fechado
    assert cliente.get("/api/agenda/horarios", headers=h).status_code == 403
    assert cliente.put("/api/empresa", headers=h, json={}).status_code == 403
    assert cliente.get("/api/licenca", headers=h).status_code == 403
    assert cliente.post("/api/papeis", headers=h, json={"nome": "x1", "permissoes": []}).status_code == 403


def test_atendente_sem_papel_nao_ve_relatorios(cliente, gestor):
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    assert cliente.get("/api/eu", headers=ana["h"]).json()["permissoes"] == []
    assert cliente.get("/api/relatorios?inicio=2026-01-01&fim=2026-01-31", headers=ana["h"]).status_code == 403


def test_quem_gerencia_equipe_nao_vira_administrador(cliente, gestor):
    papel = _papel(cliente, gestor, "Chefe de equipe", ("equipe",))
    h = _pessoa_com_papel(cliente, gestor, papel, "chefe@sorrisopleno.com.br")
    corpo = {"nome": "Novo Alguem", "email": "novo@sorrisopleno.com.br", "perfil": "GESTOR",
             "senha": "senha-forte-4", "filas": [], "limiteConversas": 3}
    assert cliente.post("/api/usuarios", headers=h, json=corpo).status_code == 403
    assert cliente.post("/api/usuarios", headers=h, json=corpo | {"perfil": "ATENDENTE"}).status_code == 201
    # nem mexer no administrador existente
    assert cliente.put("/api/usuarios/1", headers=h, json=corpo | {"email": "helena@sorrisopleno.com.br", "perfil": "ATENDENTE"}).status_code == 403


def test_papel_em_uso_nao_apaga_e_permissao_invalida_e_recusada(cliente, gestor):
    papel = _papel(cliente, gestor)
    _pessoa_com_papel(cliente, gestor, papel)
    assert cliente.delete(f"/api/papeis/{papel}", headers=gestor).status_code == 409
    assert cliente.post("/api/papeis", headers=gestor, json={"nome": "Estranho", "permissoes": ["tudo"]}).status_code == 422


def test_sessao_cai_por_inatividade_e_atividade_renova(cliente, gestor, relogio):
    definir_inatividade(30)
    relogio.avancar(minutes=20)
    # consulta automática (GET sem X-Atividade) não renova
    assert cliente.get("/api/eu", headers=gestor).status_code == 200
    relogio.avancar(minutes=20)
    assert cliente.get("/api/eu", headers=gestor).status_code == 401


def test_atividade_do_usuario_mantem_a_sessao(cliente, gestor, relogio):
    definir_inatividade(30)
    for _ in range(3):
        relogio.avancar(minutes=20)
        assert cliente.get("/api/eu", headers=gestor | {"X-Atividade": "1"}).status_code == 200


def test_tempo_de_sessao_por_pessoa(cliente, gestor, relogio):
    r = cliente.post("/api/usuarios", headers=gestor, json={
        "nome": "Curto Prazo", "email": "curto@sorrisopleno.com.br", "perfil": "ATENDENTE",
        "senha": "senha-forte-5", "filas": [], "limiteConversas": 3, "sessaoMinutos": 5})
    assert r.status_code == 201
    h = entrar(cliente, "curto@sorrisopleno.com.br", "senha-forte-5")
    relogio.avancar(minutes=6)
    assert cliente.get("/api/eu", headers=h).status_code == 401
    assert cliente.get("/api/eu", headers=gestor).status_code == 200
