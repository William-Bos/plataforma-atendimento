# Instruções para agentes (Codex, Claude Code etc.)

Leia nesta ordem: `CLAUDE.md` (stack, regras e comandos), `docs/PLANO.md` (plano, decisões e status das fases), `docs/AUTOMACOES.md` (construtor de automações).

Regras de trabalho: português em código, mensagens e telas; testar antes de seguir (`cd backend && uv run ruff check . && uv run pytest` e `cd frontend && npm run build`); atualizar o status em `docs/PLANO.md` e dar commit + push a cada etapa concluída.
