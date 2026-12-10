# Plataforma de atendimento no WhatsApp com IA

Produto vendável, instalado no servidor de cada cliente (uma instalação = uma empresa). Duas edições do mesmo código: **Oficial** (Cloud API da Meta) e **Conecta** (QR Code). Plano completo: https://claude.ai/artifact/3qMYxWP2GhkMkaZnyXpiZD

## Stack
- Backend: Python 3.13, FastAPI, SQLAlchemy 2, Alembic, Pydantic, uv (`backend/app`: `rotas`, `servicos`, `canais`)
- Painel: Vite + React 18 + TypeScript, React Router, TanStack Query, Tailwind CSS 4 (`frontend/src`: `paginas`, `componentes`, `lib`)
- Banco: PostgreSQL 16. Entrega: Docker Compose + Caddy (`instalar.sh`)

## Regras
- Código, mensagens e telas em português. Sem selos de "demonstração" nas telas
- Nada de nicho no código: nome, cores, horário, filas e mensagens vêm da tabela `empresa` e do painel; modelos prontos em `servicos/modelos_prontos.py`
- WhatsApp atrás da interface `CanalWhatsApp` (`canais/base.py`); `SIMULADO` é o canal de teste do painel
- Toda mudança de estado da conversa passa por `Atendimento._mudar_estado` (valida com `validar_transicao` e grava `EventoConversa`)
- Avisos de tempo real só saem depois do commit (`Atendimento.confirmar`)
- Relógio único em `app/relogio.py` (testes usam `RelogioFalso`)
- Testar antes de seguir: `cd backend && uv run ruff check . && uv run pytest` e `cd frontend && npm run build`

## Atendimento
- Estados: BOT → FILA (contato escolhe o setor) → HUMANO (distribuída ou assumida) → BOT (devolver) · qualquer ativo → ENCERRADA. Cliente que volta abre conversa nova (índice único parcial: uma aberta por contato)
- Distribuição (`Atendimento.distribuir`): `pg_advisory_xact_lock` por fila; só ONLINE, membro da fila e abaixo do limite; menor carga, depois quem recebeu há mais tempo. Roda ao entrar na fila, ao ficar ONLINE, ao liberar conversa e ao salvar a fila
- Na FILA o bot avisa a posição no máximo a cada 5 min. Fora do horário manda `mensagem_fora_horario`
- Transferir para fila volta para FILA; para pessoa atribui direto. Notas internas são mensagens `NOTA` (o contato nunca recebe)
- Login: `Authorization: Bearer` (scrypt + token SHA-256, 12 h). GESTOR configura; ATENDENTE atende só as próprias conversas
- Primeira configuração: `POST /api/instalacao` (só funciona com o banco vazio)

## Testes
Postgres real no banco `plataforma_teste` (o conftest recria o esquema e limpa as tabelas a cada teste). Fixture `gestor` instala com o modelo de clínica (helena@sorrisopleno.com.br).

## Rodar
- Desenvolvimento: Postgres local, `cd backend && uv run alembic upgrade head && uv run uvicorn app.main:app --reload` e `cd frontend && npm run dev` (proxy de /api para :8000)
- Local com Docker: `docker compose up --build` → http://localhost:8080
- Produção na VPS do cliente: `sudo ./instalar.sh atendimento.dominio.com.br`

## Documentação do plano
`docs/PLANO.md` (decisões e status das fases, atualizar a cada etapa) e `docs/AUTOMACOES.md` (construtor de blocos). `AGENTS.md` aponta para tudo isso.

## Próximas fases
2: edição Conecta (Baileys) + IA com treinamento e memória + licença · 3: edição Oficial + construtor de bots · 4: campanhas, agenda, relatórios
