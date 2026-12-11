"""Papéis e permissões: o que cada pessoa vê e pode configurar."""

# chave -> (nome na tela, explicação)
PERMISSOES: dict[str, tuple[str, str]] = {
    "conversas_todas": ("Ver todas as conversas", "Vê e atua em conversas de qualquer fila ou pessoa"),
    "automacoes": ("Automações", "Cria, publica e testa automações"),
    "ia": ("Assistentes de IA", "Configura assistentes, orientações e revisa respostas"),
    "conhecimento": ("Base de conhecimento", "Edita FAQ, documentos e sites"),
    "campanhas": ("Campanhas", "Importa contatos e envia campanhas"),
    "agenda": ("Agenda", "Configura horários e agendamentos"),
    "relatorios": ("Relatórios", "Vê desempenho e custos"),
    "equipe": ("Equipe e filas", "Cadastra atendentes e filas"),
    "canais": ("Canais e integrações", "Conecta o WhatsApp, licença e integrações"),
    "configuracoes": ("Configurações da empresa", "Marca, horários, mensagens e modo teste"),
}

PAPEIS_PADRAO = [
    ("Atendente", "Atende as próprias conversas e as das suas filas", []),
    ("Supervisor", "Acompanha todas as conversas e os relatórios",
     ["conversas_todas", "relatorios", "agenda"]),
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
