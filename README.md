# Plataforma de atendimento no WhatsApp

Painel de atendimento para empresas que recebem muitas mensagens no WhatsApp: um bot recebe o cliente, encaminha para o setor certo e a conversa é distribuída automaticamente para quem está disponível na equipe. Cada empresa instala no próprio servidor, com a própria marca.

![Atendimento](docs/prints/03-atendimento.png)

## O que já faz (fase 1)

- **Primeira configuração guiada**: nome da empresa, tipo de negócio (clínica, imobiliária ou loja) e primeiro gestor. As filas, mensagens e respostas rápidas do modelo já vêm prontas.
- **Caixa de entrada em tempo real**: minhas conversas, fila de espera, conversas com o bot, todas e encerradas, com busca.
- **Bot de entrada**: boas-vindas com o nome do cliente, menu de setores com botões, entende número ou nome do setor, aviso de fora do horário e da posição na fila.
- **Filas e distribuição automática**: só para quem está disponível, é da fila e está abaixo do limite de conversas; prioriza a menor carga.
- **Ações do atendente**: assumir, responder, nota interna, respostas rápidas com `/`, transferir para fila ou pessoa, devolver ao bot e encerrar.
- **Equipe**: perfis de gestão e atendimento, presença (disponível, ausente, offline), limite de conversas por pessoa.
- **Contatos** com etiquetas e observações.
- **Marca e horário**: nome, logo, cor principal, horário por dia da semana e mensagens automáticas.
- **Testar como cliente**: simulador de WhatsApp dentro do painel.

## Rodar

```bash
docker compose up --build
```

Abra http://localhost:8080 e faça a primeira configuração.

### Instalar na VPS do cliente

```bash
git clone <este repositório> && cd plataforma-atendimento
sudo ./instalar.sh atendimento.suaempresa.com.br
```

O script instala o Docker se faltar, gera senhas, sobe tudo e liga o HTTPS automático.

## Telas

| | |
|---|---|
| ![Login](docs/prints/00-login.png) | ![Primeira configuração](docs/prints/01-primeira-configuracao.png) |
| ![Testar como cliente](docs/prints/02-testar-como-cliente.png) | ![Fila](docs/prints/04-fila.png) |
| ![Transferir](docs/prints/05-transferir.png) | ![Equipe e filas](docs/prints/06-equipe-filas.png) |
| ![Configurações](docs/prints/07-configuracoes.png) | ![Atendente recebe da fila](docs/prints/09-atendente-recebe-da-fila.png) |

Os nomes de empresas e pessoas nas telas são fictícios.

## Tecnologias

Python 3.13, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16, React 18, TypeScript, TanStack Query, Tailwind CSS 4, Docker e Caddy.

## Abrir no VS Code
Abra a pasta no VS Code e aceite as extensões recomendadas (`.vscode/extensions.json`). Leia o `CLAUDE.md`: ele tem o contexto completo para continuar com Claude Code ou Codex.
