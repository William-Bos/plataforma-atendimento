from concurrent.futures import ThreadPoolExecutor

from app.db import FabricaSessao
from app.servicos import assistentes
from app.servicos import fluxos as motor
from app.servicos.atendimento import Atendimento
from tests.conftest import criar_atendente

ANA = {"telefone": "5511999990001", "nome": "Ana Teste"}
BIA = {"telefone": "5511999990002", "nome": "Bia Outra"}


def no(id, tipo, **dados):
    return {"id": id, "tipo": tipo, "dados": dados, "posicao": {"x": 0, "y": 0}}


def lig(de, para, saida="padrao"):
    return {"id": f"{de}-{saida}", "de": de, "saida": saida, "para": para}


def criar_fluxo(cliente, gestor, nome, nos, ligacoes, gatilho=None, publico=None, publicar=True):
    fluxo = cliente.post("/api/fluxos", headers=gestor, json={"nome": nome}).json()
    resposta = cliente.put(f"/api/fluxos/{fluxo['id']}", headers=gestor, json={
        "nome": nome, "gatilho": gatilho or {"tipo": "palavra_chave", "palavras": ["promo"]},
        "publico": publico or {}, "rascunho": {"nos": [no("inicio", "inicio")] + nos, "ligacoes": ligacoes}})
    assert resposta.status_code == 200, resposta.text
    if publicar:
        resposta = cliente.post(f"/api/fluxos/{fluxo['id']}/publicar", headers=gestor)
        assert resposta.status_code == 200, resposta.text
    return fluxo["id"]


def escrever(cliente, gestor, texto, pessoa=ANA, **extra):
    resposta = cliente.post("/api/simulador/mensagens", headers=gestor, json={**pessoa, "texto": texto, **extra})
    assert resposta.status_code == 202, resposta.text
    return resposta.json()["conversaId"]


def celular(cliente, gestor, pessoa=ANA):
    return cliente.get("/api/simulador/mensagens", headers=gestor, params={"telefone": pessoa["telefone"]}).json()


def textos_do_bot(cliente, gestor, pessoa=ANA):
    return [m["texto"] for m in celular(cliente, gestor, pessoa) if m["tipo"] == "SAIDA"]


def test_gatilho_por_palavra_chave_e_mensagem_com_variavel(cliente, gestor):
    criar_fluxo(cliente, gestor, "Promo", [no("m", "mensagem", texto="Oi {{nome}}! A promo é 10% off."), no("f", "fim")],
                [lig("inicio", "m"), lig("m", "f")])
    escrever(cliente, gestor, "quero saber da PROMOÇÃO")
    assert textos_do_bot(cliente, gestor)[-1] == "Oi Ana! A promo é 10% off."
    # sem a palavra, cai no menu padrão
    escrever(cliente, gestor, "bom dia", BIA)
    assert "Com qual setor" in textos_do_bot(cliente, gestor, BIA)[-1]


def test_automacao_so_para_numeros_especificos(cliente, gestor):
    criar_fluxo(cliente, gestor, "Só VIP", [no("m", "mensagem", texto="Atendimento VIP"), no("f", "fim")],
                [lig("inicio", "m"), lig("m", "f")], publico={"numeros": ["+55 (11) 99999-0001"]})
    escrever(cliente, gestor, "promo", ANA)
    escrever(cliente, gestor, "promo", BIA)
    assert "Atendimento VIP" in textos_do_bot(cliente, gestor, ANA)
    assert "Atendimento VIP" not in textos_do_bot(cliente, gestor, BIA)


def test_automacao_so_para_etiqueta(cliente, gestor):
    criar_fluxo(cliente, gestor, "Clientes", [no("m", "mensagem", texto="Olá cliente"), no("f", "fim")],
                [lig("inicio", "m"), lig("m", "f")], publico={"etiquetas": ["Cliente"]})
    conversa = escrever(cliente, gestor, "promo", ANA)
    assert "Olá cliente" not in textos_do_bot(cliente, gestor)
    contato = cliente.get(f"/api/conversas/{conversa}", headers=gestor).json()["contato"]
    cliente.put(f"/api/contatos/{contato['id']}", headers=gestor, json={
        "nome": contato["nome"], "etiquetas": ["cliente"], "observacoes": "", "campos": {}})
    cliente.post("/api/simulador/reiniciar", headers=gestor, json={"telefone": ANA["telefone"]})
    escrever(cliente, gestor, "promo", ANA)
    assert "Olá cliente" in textos_do_bot(cliente, gestor)


def test_botoes_condicao_e_pergunta_com_validacao(cliente, gestor):
    nos = [
        no("b", "botoes", texto="Qual seu interesse?", opcoes=[{"id": "a", "texto": "Comprar"}, {"id": "b", "texto": "Suporte"}]),
        no("p", "pergunta", texto="Qual sua idade?", variavel="idade", validacao="numero"),
        no("c", "condicao", regras=[{"variavel": "idade", "operador": "maior", "valor": "17"}], combinador="e"),
        no("adulto", "mensagem", texto="Maior de idade: {{idade}} anos"),
        no("menor", "mensagem", texto="Menor de idade"),
        no("sup", "mensagem", texto="Suporte te atende"),
        no("f", "fim"),
    ]
    ligs = [lig("inicio", "b"), lig("b", "p", "a"), lig("b", "sup", "b"), lig("p", "c", "ok"), lig("c", "adulto", "sim"),
            lig("c", "menor", "nao"), lig("adulto", "f"), lig("menor", "f"), lig("sup", "f")]
    criar_fluxo(cliente, gestor, "Interesse", nos, ligs, gatilho={"tipo": "primeira_mensagem"})
    escrever(cliente, gestor, "oi")
    assert celular(cliente, gestor)[-1]["opcoes"][0]["texto"] == "Comprar"
    escrever(cliente, gestor, "1")  # por número
    assert textos_do_bot(cliente, gestor)[-1] == "Qual sua idade?"
    escrever(cliente, gestor, "dezoito")  # inválido
    assert textos_do_bot(cliente, gestor)[-1].startswith("Não consegui entender.")
    escrever(cliente, gestor, "19")
    assert textos_do_bot(cliente, gestor)[-1] == "Maior de idade: 19 anos"


def test_pergunta_invalida_tres_vezes_segue_saida_invalido(cliente, gestor):
    nos = [no("p", "pergunta", texto="Seu e-mail?", variavel="email", validacao="email"),
           no("ok", "mensagem", texto="Obrigado"), no("ruim", "mensagem", texto="Sem e-mail, tudo bem"), no("f", "fim")]
    ligs = [lig("inicio", "p"), lig("p", "ok", "ok"), lig("p", "ruim", "invalido"), lig("ok", "f"), lig("ruim", "f")]
    criar_fluxo(cliente, gestor, "Email", nos, ligs, gatilho={"tipo": "primeira_mensagem"})
    for texto in ("oi", "x", "y", "z"):
        escrever(cliente, gestor, texto)
    assert textos_do_bot(cliente, gestor)[-1] == "Sem e-mail, tudo bem"


def test_loop_repetir_com_variavel_somando(cliente, gestor):
    nos = [
        no("zero", "definir_variavel", variavel="total", valor="0", operacao="definir"),
        no("l", "loop", modo="vezes", vezes=3),
        no("soma", "definir_variavel", variavel="total", valor="10", operacao="somar"),
        no("m", "mensagem", texto="Volta {{repeticao}}: total {{total}}"),
        no("fim_msg", "mensagem", texto="Terminei com {{total}}"),
        no("f", "fim"),
    ]
    ligs = [lig("inicio", "zero"), lig("zero", "l"), lig("l", "soma", "corpo"), lig("soma", "m"), lig("m", "l"),
            lig("l", "fim_msg", "fim"), lig("fim_msg", "f")]
    criar_fluxo(cliente, gestor, "Loop", nos, ligs)
    escrever(cliente, gestor, "promo")
    assert textos_do_bot(cliente, gestor) == ["Volta 1: total 10", "Volta 2: total 20", "Volta 3: total 30",
                                              "Terminei com 30"]


def test_loop_enquanto_com_condicao(cliente, gestor):
    nos = [
        no("zero", "definir_variavel", variavel="n", valor="0", operacao="definir"),
        no("l", "loop", modo="enquanto", regras=[{"variavel": "n", "operador": "menor", "valor": "2"}], combinador="e"),
        no("mais", "definir_variavel", variavel="n", valor="1", operacao="somar"),
        no("m", "mensagem", texto="n={{n}}"), no("f", "fim"),
    ]
    ligs = [lig("inicio", "zero"), lig("zero", "l"), lig("l", "mais", "corpo"), lig("mais", "m"), lig("m", "l"),
            lig("l", "f", "fim")]
    criar_fluxo(cliente, gestor, "Enquanto", nos, ligs)
    escrever(cliente, gestor, "promo")
    assert textos_do_bot(cliente, gestor) == ["n=1", "n=2"]


def test_condicao_por_numero_na_lista_e_por_etiqueta(cliente, gestor):
    nos = [
        no("c", "condicao", combinador="ou", regras=[
            {"variavel": "telefone", "operador": "em_lista", "valor": "5511999990001, 5511888880000"},
            {"variavel": "contato.etiquetas", "operador": "contem", "valor": "vip"}]),
        no("sim", "mensagem", texto="Você é especial"), no("nao", "mensagem", texto="Atendimento comum"),
        no("f", "fim")]
    ligs = [lig("inicio", "c"), lig("c", "sim", "sim"), lig("c", "nao", "nao"), lig("sim", "f"), lig("nao", "f")]
    criar_fluxo(cliente, gestor, "Cond", nos, ligs)
    escrever(cliente, gestor, "promo", ANA)
    escrever(cliente, gestor, "promo", BIA)
    assert textos_do_bot(cliente, gestor, ANA)[-1] == "Você é especial"
    assert textos_do_bot(cliente, gestor, BIA)[-1] == "Atendimento comum"


def test_etiquetar_e_esperar_depois_retomar(cliente, gestor, relogio):
    nos = [no("t", "etiquetar", acao="adicionar", etiqueta="Promo"), no("e", "esperar", quantidade=10, unidade="minutos"),
           no("m", "mensagem", texto="Ainda quer a promo?"), no("f", "fim")]
    ligs = [lig("inicio", "t"), lig("t", "e"), lig("e", "m"), lig("m", "f")]
    criar_fluxo(cliente, gestor, "Espera", nos, ligs)
    conversa = escrever(cliente, gestor, "promo")
    assert cliente.get(f"/api/conversas/{conversa}", headers=gestor).json()["contato"]["etiquetas"] == ["Promo"]
    assert textos_do_bot(cliente, gestor) == []
    escrever(cliente, gestor, "alô?")  # durante a espera, a mensagem não anda o fluxo
    assert textos_do_bot(cliente, gestor) == []
    with FabricaSessao() as s:
        assert motor.retomar_esperas(Atendimento(s)) == 0
    relogio.avancar(minutes=11)
    def retomar():
        with FabricaSessao() as banco:
            return motor.retomar_esperas(Atendimento(banco))

    with ThreadPoolExecutor(max_workers=2) as trabalhadores:
        resultados = list(trabalhadores.map(lambda _: retomar(), range(2)))
    assert sorted(resultados) == [0, 1]
    assert textos_do_bot(cliente, gestor) == ["Ainda quer a promo?"]


def test_webhook_guarda_resposta_e_trata_erro(cliente, gestor, monkeypatch):
    chamadas = []

    def falso(url, metodo, corpo):
        chamadas.append((url, metodo, corpo))
        return (200, '{"pedido": {"status": "enviado"}}') if "ok" in url else (500, "falhou")

    monkeypatch.setattr(motor, "_chamar_webhook", falso)
    nos = [no("w", "webhook", url="https://exemplo.com/ok", metodo="POST", corpo='{"tel": "{{telefone}}"}',
              variavel="status", campo="pedido.status"),
           no("sim", "mensagem", texto="Status: {{status}}"), no("err", "mensagem", texto="Falhou"), no("f", "fim")]
    ligs = [lig("inicio", "w"), lig("w", "sim", "ok"), lig("w", "err", "erro"), lig("sim", "f"), lig("err", "f")]
    criar_fluxo(cliente, gestor, "Hook", nos, ligs)
    escrever(cliente, gestor, "promo")
    assert textos_do_bot(cliente, gestor)[-1] == "Status: enviado"
    assert chamadas == [("https://exemplo.com/ok", "POST", '{"tel": "5511999990001"}')]


def test_transferir_para_fila_distribui_e_encerra_a_automacao(cliente, gestor):
    cliente.put("/api/eu/presenca", headers=gestor, json={"presenca": "OFFLINE"})
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [2])
    cliente.put("/api/eu/presenca", headers=ana["h"], json={"presenca": "ONLINE"})
    nos = [no("m", "mensagem", texto="Vou chamar o financeiro"), no("t", "transferir_fila", fila_id=2)]
    criar_fluxo(cliente, gestor, "Financeiro", nos, [lig("inicio", "m"), lig("m", "t")],
                gatilho={"tipo": "palavra_chave", "palavras": ["boleto"]})
    conversa = escrever(cliente, gestor, "preciso do boleto")
    dados = cliente.get(f"/api/conversas/{conversa}", headers=gestor).json()
    assert dados["estado"] == "HUMANO" and dados["atendente"] == "Ana Lima" and dados["fila"] == "Financeiro"


def test_encerrar_e_fora_do_horario(cliente, gestor, relogio):
    nos = [no("e", "encerrar", mensagem="Voltamos amanhã")]
    criar_fluxo(cliente, gestor, "Noite", nos, [lig("inicio", "e")], gatilho={"tipo": "fora_horario"})
    escrever(cliente, gestor, "oi")  # 10h: dentro do horário, não dispara
    assert "Com qual setor" in textos_do_bot(cliente, gestor)[-1]
    cliente.post("/api/simulador/reiniciar", headers=gestor, json={"telefone": ANA["telefone"]})
    relogio.avancar(hours=10)  # 20h
    conversa = escrever(cliente, gestor, "oi")
    assert "Voltamos amanhã" in textos_do_bot(cliente, gestor)
    assert cliente.get(f"/api/conversas/{conversa}", headers=gestor).json()["estado"] == "ENCERRADA"


def test_trava_de_passos_encerra_loop_enorme(cliente, gestor):
    nos = [no("l", "loop", modo="vezes", vezes=100), no("x", "definir_variavel", variavel="a", valor="1"),
           no("m", "mensagem", texto="chegou ao fim"), no("f", "fim")]
    ligs = [lig("inicio", "l"), lig("l", "x", "corpo"), lig("x", "l"), lig("l", "m", "fim"), lig("m", "f")]
    criar_fluxo(cliente, gestor, "Enorme", nos, ligs)
    conversa = escrever(cliente, gestor, "promo")
    assert "chegou ao fim" not in textos_do_bot(cliente, gestor)
    from sqlalchemy import select

    from app.modelos import EventoConversa
    with FabricaSessao() as s:
        eventos = list(s.scalars(select(EventoConversa).where(EventoConversa.conversa_id == conversa)))
    assert any(e.tipo == "fluxo_terminou" and e.detalhe["motivo"] == "limite_de_passos" for e in eventos)


def test_publicar_valida_o_desenho(cliente, gestor):
    fluxo = criar_fluxo(cliente, gestor, "Quebrado", [no("m", "mensagem", texto=""), no("l", "loop", modo="vezes", vezes=2)],
                        [lig("inicio", "m"), lig("m", "l")], publicar=False)
    resposta = cliente.post(f"/api/fluxos/{fluxo}/publicar", headers=gestor)
    assert resposta.status_code == 422
    detalhe = resposta.json()["detail"]
    assert "sem texto" in detalhe and "Repetir" in detalhe
    assert cliente.put(f"/api/fluxos/{fluxo}/ativo", headers=gestor, json={"ativo": True}).status_code == 409


def test_publicar_exige_palavra_chave_e_atendente_nao_edita(cliente, gestor):
    fluxo = criar_fluxo(cliente, gestor, "Sem palavra", [no("f", "fim")], [lig("inicio", "f")],
                        gatilho={"tipo": "palavra_chave", "palavras": []}, publicar=False)
    assert "palavra-chave" in cliente.post(f"/api/fluxos/{fluxo}/publicar", headers=gestor).json()["detail"]
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    assert cliente.get("/api/fluxos", headers=ana["h"]).status_code == 200
    assert cliente.post("/api/fluxos", headers=ana["h"], json={"nome": "Nova"}).status_code == 403


def test_rascunho_roda_no_simulador_sem_publicar_e_ignora_publico(cliente, gestor):
    fluxo = criar_fluxo(cliente, gestor, "Rascunho", [no("m", "mensagem", texto="Teste do rascunho"), no("f", "fim")],
                        [lig("inicio", "m"), lig("m", "f")], publico={"numeros": ["5500000000000"]}, publicar=False)
    escrever(cliente, gestor, "qualquer coisa", fluxoId=fluxo)
    assert textos_do_bot(cliente, gestor) == ["Teste do rascunho"]
    cliente.post("/api/simulador/reiniciar", headers=gestor, json={"telefone": ANA["telefone"]})
    escrever(cliente, gestor, "promo")  # sem forçar, o rascunho não roda
    assert "Teste do rascunho" not in textos_do_bot(cliente, gestor)[1:]


def test_mudar_de_estado_encerra_a_automacao(cliente, gestor):
    nos = [no("p", "pergunta", texto="Seu nome completo?", variavel="nome_completo"), no("f", "fim")]
    criar_fluxo(cliente, gestor, "Pergunta", nos, [lig("inicio", "p"), lig("p", "f", "ok")])
    conversa = escrever(cliente, gestor, "promo")
    cliente.post(f"/api/conversas/{conversa}/assumir", headers=gestor)
    cliente.post(f"/api/conversas/{conversa}/devolver", headers=gestor)
    escrever(cliente, gestor, "joão da silva")  # a automação não continua: volta ao menu padrão
    assert "Com qual setor" in textos_do_bot(cliente, gestor)[-1]


def test_bloco_ia_passa_pergunta_e_encaminha_falta_de_fonte(cliente, gestor, monkeypatch):
    resposta = cliente.post("/api/assistentes-ia", headers=gestor, json={
        "nome": "Ajuda", "provedor": "ollama", "modelo": "teste", "tom": "Direto", "prompt": "Responda em português",
    })
    assert resposta.status_code == 201, resposta.text
    assistente = resposta.json()["id"]
    nos = [
        no("ia", "responder_ia", assistente_id=assistente, pergunta="{{mensagem}}"),
        no("alternativa", "mensagem", texto="Vou pedir ajuda à equipe."),
        no("fim", "fim"),
    ]
    fluxo = criar_fluxo(cliente, gestor, "Fluxo com IA", nos, [
        lig("inicio", "ia"), lig("ia", "fim", "ok"),
        lig("ia", "alternativa", "sem_contexto"), lig("alternativa", "fim"),
    ])
    ana = criar_atendente(cliente, gestor, "Ana Lima", "ana@sorrisopleno.com.br", [1])
    assert cliente.post("/api/simulador/mensagens", headers=ana["h"], json={
        **ANA, "texto": "promo", "fluxoId": fluxo,
    }).status_code == 403

    def responder(banco, assistente_configurado, pergunta, *, rascunho, exigir_fontes, memoria_individual):
        assert assistente_configurado.id == assistente and rascunho and exigir_fontes
        assert not memoria_individual
        if pergunta == "Quero saber sobre o envio":
            return assistentes.RespostaContextual("O envio leva três dias.", 20, 6, [], ["Envio"])
        raise assistentes.SemFontesIA("Sem fontes para a pergunta.")

    monkeypatch.setattr(assistentes, "responder", responder)
    escrever(cliente, gestor, "Quero saber sobre o envio", fluxoId=fluxo)
    assert textos_do_bot(cliente, gestor) == ["O envio leva três dias."]
    escrever(cliente, gestor, "Pergunta sem fonte", BIA, fluxoId=fluxo)
    assert textos_do_bot(cliente, gestor, BIA) == ["Vou pedir ajuda à equipe."]
