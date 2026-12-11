"""Papéis e permissões: o que cada pessoa vê e pode configurar."""

# chave -> (nome na tela, explicação). A ordem e os grupos seguem o que o painel mostra.
PERMISSOES: dict[str, tuple[str, str]] = {
    "conversas_todas": ("Ver todas as conversas", "Vê e atua em conversas de qualquer fila ou pessoa"),
    "respostas_rapidas": ("Respostas rápidas", "Cria e apaga os textos prontos usados com /atalho"),
    "agenda": ("Agenda", "Configura horários e agendamentos"),
    "campanhas": ("Campanhas", "Importa contatos e envia campanhas"),
    "automacoes": ("Automações", "Cria, publica e testa automações"),
    "ia": ("Assistentes de IA", "Configura assistentes, orientações e revisa respostas"),
    "conhecimento": ("Base de conhecimento", "Edita FAQ, documentos e sites"),
    "relatorios": ("Relatórios", "Vê desempenho e custos"),
    "equipe": ("Equipe e filas", "Cadastra atendentes e filas"),
    "configuracoes": ("Configurações da empresa", "Marca, horários, mensagens e modo teste"),
    "canais": ("WhatsApp e licença", "Conecta o WhatsApp (QR Code ou oficial) e ativa a licença"),
    "integracoes": ("Integrações", "Cria chaves de API e webhooks (n8n)"),
}

GRUPOS: dict[str, str] = {
    "conversas_todas": "Atendimento", "respostas_rapidas": "Atendimento", "agenda": "Atendimento",
    "campanhas": "Marketing e automação", "automacoes": "Marketing e automação",
    "ia": "Inteligência artificial", "conhecimento": "Inteligência artificial",
    "relatorios": "Gestão", "equipe": "Gestão",
    "configuracoes": "Administração", "canais": "Administração", "integracoes": "Administração",
}

PAPEIS_PADRAO = [
    ("Atendente", "Atende as próprias conversas e as das suas filas", []),
    ("Supervisor", "Acompanha todas as conversas e os relatórios",
     ["conversas_todas", "relatorios", "agenda", "respostas_rapidas"]),
    ("Administrador de conteúdo", "Cuida da IA, da base de conhecimento e das automações",
     ["ia", "conhecimento", "automacoes"]),
]


def permissoes_de(usuario) -> list[str]:
    """Gestor (administrador) tem tudo; os demais têm o que o papel liberar."""
    if usuario.perfil == "GESTOR":
        return list(PERMISSOES)
    papel = getattr(usuario, "papel", None)
    return [p for p in (papel.permissoes if papel else []) if p in PERMISSOES]


def tem_permissao(usuario, permissao: str) -> bool:
    return permissao in permissoes_de(usuario)
