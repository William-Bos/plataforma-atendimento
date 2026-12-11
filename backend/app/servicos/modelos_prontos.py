"""Modelos prontos escolhidos na primeira configuração. A empresa ajusta tudo depois no painel."""

HORARIO_COMERCIAL = {d: ["08:00", "18:00"] for d in ["seg", "ter", "qua", "qui", "sex"]} | {
    "sab": ["08:00", "12:00"], "dom": None,
}

MODELOS: dict[str, dict] = {
    # configuração neutra usada pela instalação: cada empresa ajusta filas, cores e mensagens no painel
    "padrao": {
        "cor": "#0f766e",
        "boas_vindas": "Olá, {nome}! Você está falando com a {empresa}.",
        "fora_horario": "Estamos fora do horário de atendimento. Sua mensagem ficou registrada e "
                        "respondemos assim que voltarmos.",
        "filas": [("Atendimento", "Primeiro contato e dúvidas gerais")],
        "respostas": [],
    },
    "clinica": {
        "cor": "#0f766e",
        "boas_vindas": "Olá, {nome}! Você está falando com a {empresa}.",
        "fora_horario": "Nosso time está fora do horário agora. Sua mensagem ficou registrada e "
                        "respondemos assim que voltarmos.",
        "filas": [("Agendamento", "Marcar, remarcar e cancelar consultas"),
                  ("Financeiro", "Pagamentos, convênios e notas"),
                  ("Dúvidas", "Tratamentos, preparo e resultados")],
        "respostas": [("endereco", "Estamos na Rua das Acácias, 120, sala 4."),
                      ("documentos", "Traga documento com foto e a carteirinha do convênio.")],
    },
    "imobiliaria": {
        "cor": "#1d4ed8",
        "boas_vindas": "Olá, {nome}! Aqui é a {empresa}. Vamos achar seu imóvel.",
        "fora_horario": "Estamos fora do expediente. Um corretor responde assim que voltarmos.",
        "filas": [("Comprar", "Imóveis à venda"), ("Alugar", "Imóveis para locação"),
                  ("Administrativo", "Contratos, boletos e vistorias")],
        "respostas": [("visita", "Podemos agendar a visita. Qual dia e horário ficam melhor?"),
                      ("documentos", "Para alugar: RG, CPF, comprovante de renda e de residência.")],
    },
    "loja": {
        "cor": "#b45309",
        "boas_vindas": "Oi, {nome}! Bem-vindo à {empresa}.",
        "fora_horario": "A loja está fechada agora. Respondemos sua mensagem no próximo horário de atendimento.",
        "filas": [("Vendas", "Produtos, preços e pedidos"), ("Pós-venda", "Trocas, entregas e garantia")],
        "respostas": [("pix", "Aceitamos Pix, cartão em até 10x e boleto."),
                      ("entrega", "Entregamos em até 3 dias úteis na cidade.")],
    },
}
