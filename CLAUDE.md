# Plataforma de atendimento no WhatsApp com IA

Produto vendável, instalado no servidor de cada cliente (uma instalação = uma empresa). Duas edições do mesmo código: **Oficial** (Cloud API da Meta) e **Conecta** (QR Code, Baileys). Nomes são sugestões; nome do produto ainda em aberto.
Dono: William (escreve em português informal; responder em português, frases simples). Ele se preocupa com consumo de limite: ser econômico. Se o limite do Claude acabar, ele continua com o Codex/outro agente: por isso **tudo fica registrado aqui** (este arquivo, `AGENTS.md`, `docs/`).

## Decisões do William (não rediscutir)
- Do zero; produto vendável desde o início; NÃO fica hospedado na VPS dele (cada cliente instala no próprio servidor)
- Duas edições: API oficial da Meta e não oficial (QR Code)
- Sem "IA sem custo": a IA é custo mensal da empresa, paga com a chave dela (Groq, compatível com OpenAI ou Ollama)
- Treinamento e memória da IA (base de conhecimento, memória de respostas, pendências, memória do cliente, copiloto) vêm prontos desde a primeira versão
- Prioridade: construtor de automações em blocos (condições, loops, variáveis, automação só para números específicos)
- Testes: número comercial dele só com conhecidos, via **modo teste** (lista de números que a plataforma responde; os outros são ignorados). Na edição Oficial NÃO usar o número comercial (ele sai do app): usar o número de teste da Meta (grátis, 5 destinatários)
- Repo PRIVADO, nunca tornar público. Cada mudança: commit + push. Atualizar `docs/PLANO.md` a cada etapa
- Preço sugerido: implantação R$1.200 (Conecta) / 1.800 (Oficial) / 2.200 (ambas) + licença R$149 / 199 / 249 por mês

## Stack
- Backend: Python 3.13, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 (camelCase), psycopg3, uv (`backend/app`: `rotas`, `servicos`, `canais`)
- Painel: Vite + React 18 + TypeScript, React Router, TanStack Query, Tailwind CSS 4, @xyflow/react 13 (editor de automações) (`frontend/src`: `paginas`, `componentes`, `lib`)
- Banco: PostgreSQL 16. Entrega: Docker Compose + Caddy (`instalar.sh`)

## Regras de código
- Código, mensagens e telas em português. Sem selos de "demonstração" nas telas. Nada da empresa onde William trabalha
- Nada de nicho no código: nome, cores, horário, filas e mensagens vêm da tabela `empresa` e do painel; modelos prontos em `servicos/modelos_prontos.py`
- Compartilhar a mesma interface e os mesmos componentes visuais entre clientes e edições. Usar configurações para personalização por empresa.
- `SIMULADO` é o canal de teste do painel. Na Conecta, `canais/conecta.py` consome a fila de saída do atendimento e o serviço `conecta/` mantém a sessão do Baileys.
- Toda mudança de estado da conversa passa por `Atendimento._mudar_estado` (valida com `validar_transicao`, grava `EventoConversa`, limpa campos de fluxo)
- Avisos de tempo real só saem depois do commit (`Atendimento.confirmar`)
- Relógio único em `app/relogio.py` (testes usam `RelogioFalso`)

## Atendimento
- Estados: BOT → FILA (contato escolhe o setor) → HUMANO (distribuída ou assumida) → BOT (devolver) · qualquer ativo → ENCERRADA. Cliente que volta abre conversa nova (índice único parcial: uma aberta por contato e canal)
- Distribuição (`Atendimento.distribuir`): `pg_advisory_xact_lock` por fila; só ONLINE, membro da fila e abaixo do limite; menor carga, depois quem recebeu há mais tempo. Roda ao entrar na fila, ao ficar ONLINE, ao liberar conversa e ao salvar a fila
- Na FILA o bot avisa a posição no máximo a cada 5 min. Fora do horário manda `mensagem_fora_horario`
- Transferir para fila volta para FILA; para pessoa atribui direto. Notas internas são mensagens `NOTA` (o contato nunca recebe)
- Login: `Authorization: Bearer` (scrypt + token SHA-256, 12 h). GESTOR configura e vê todas as conversas. ATENDENTE vê as próprias e as filas das quais faz parte. As ações de atendimento exigem assumir a conversa. No WebSocket, o token é enviado na primeira mensagem e os avisos carregam só o tipo de atualização.
- Primeira configuração: `POST /api/instalacao` (só funciona com o banco vazio)

## Automações (ver `docs/AUTOMACOES.md`)
- Grafo JSON `{nos, ligacoes}`; rascunho x publicado (`Fluxo`); gatilho (palavra_chave, primeira_mensagem, fora_horario, qualquer) + público (números por últimos 8 dígitos, etiquetas)
- Blocos: inicio, mensagem, botoes, pergunta, condicao, loop (vezes/enquanto), esperar, definir_variavel, etiquetar, webhook, transferir_fila, encerrar, fim. Variáveis `{{nome}}`. Limites: 200 passos, loop "enquanto" 100
- Motor em `servicos/fluxos.py` (`Motor`). O trabalhador (`app/trabalhador.py`) retoma esperas a cada 5 s e despacha mensagens pendentes. O PostgreSQL guarda a fila. O Redis distribui avisos aos processos da API no Compose.
- Painel: configurações em `/configuracoes/:secao`, equipe em `/equipe/:aba`, guia `/primeiros-passos`, modo escuro em `lib/tema.ts`
- Editor visual: `frontend/src/paginas/EditorFluxoPage.tsx`; simulador testa rascunho com `?fluxo=ID`

## Testes
Postgres real no banco `plataforma_teste` (o conftest cria o esquema e limpa as tabelas a cada teste). Fixture `gestor` instala com o modelo de clínica (helena@sorrisopleno.com.br).
- `cd backend && uv run ruff check . && uv run pytest` e `cd frontend && npm run build`
- E2E no navegador (Playwright): `scripts/e2e/fluxo.js`, `scripts/e2e/automacao.js` (precisam de API :8000 e painel :5173 rodando; ajustar caminho dos prints)

## Rodar
- Desenvolvimento: Postgres local, `cd backend && uv run alembic upgrade head && uv run uvicorn app.main:app --reload` e `cd frontend && npm run dev` (proxy de /api para :8000)
- Local com Docker: `docker compose up --build` → http://localhost:8080 (`PORTA_PAINEL` muda a porta; no PC do William é 8090)
- Produção na VPS do cliente: `sudo ./instalar.sh atendimento.dominio.com.br`
- PC do William: pasta `C:\Users\boswi\Desktop\plataforma-de-atendimento` (Windows, Docker Desktop, VS Code)

## Git
- Branch de trabalho: `claude/project-thread-c5vms8`; PR #1 aberta no GitHub (William-Bos/plataforma-atendimento). Commit + push a cada etapa
- Mensagens de commit em português

## Documentação
`docs/PLANO.md` (decisões, custos, módulos e status das fases: atualizar a cada etapa), `docs/ARQUITETURA-E-TESTES.md` (ordem de entrega e critérios de teste), `docs/AUTOMACOES.md`, `AGENTS.md`. Plano original (Claude Doc): https://claude.ai/artifact/3qMYxWP2GhkMkaZnyXpiZD

## Status e próximas fases
- Fase 1 (feita): instalação guiada, filas/distribuição, caixa em tempo real, equipe, marca, simulador, Docker + instalar.sh
- Fase 3 parcial (feita): motor de automações, API e editor visual (testar rascunho no simulador)
- Fase 2 (feito): modo teste por lista de números (`Empresa.modo_teste`, `numeros_teste`, rota `/api/empresa/modo-teste`, só gestão)
- Fase 2 (feito no código): Conecta com QR Code, sessão persistente, reconexão e troca de texto ligada ao atendimento existente. O pareamento com celular e a troca de mensagens reais ainda precisam ser validados. Ver `README.md` para ativação.
- Fase 2 (feito no código): aviso de queda no atendimento, presença “digitando…” e intervalo configurável na Conecta. Trabalhador separado e Redis validados no Compose.
- Fase 2 (feito no código): assistentes configuráveis e teste de texto com Groq, OpenAI compatível e Ollama. A API cifra a credencial com a chave da instalação, documentada no README. Os testes usam provedor simulado.
- Fase 2 (feito no código): licença Ed25519 offline e backup diário do PostgreSQL. Ver emissão, ativação e restauração no README.
- Fase 2 (feito no código): base de conhecimento FAQ/TXT/Markdown/páginas HTTPS, busca textual em português e indexação semântica opcional com pgvector. Configuração no README.
- Fase 2 (feito no código): orientações dos assistentes com gatilho, rascunho, publicação e teste de texto com fontes.
- Fase 2 (feito no código): perguntas pendentes, revisão de respostas da IA e da equipe, respostas reaproveitadas após aprovação e memória do contato.
- Fase 2 (feito no código): copiloto com resumo e rascunho editável, assistente de reserva e métricas recentes de tempo, tokens e falhas.
- Fase 3 (feito no código): bloco "Responder com IA" com caminhos para resposta, falta de fonte e falha.
- Fase 3 (feito no código): Oficial com webhook assinado, cadastro da conta e do número, texto, modelos de texto aprovados e status de entrega. Falta homologar com número de teste da Meta e domínio público.
- Fase 4: campanhas/importação, bloco de agenda, webhooks de saída/API/n8n, relatórios, botão de atualizar, modo multiempresa
- Em aberto com William: nome do produto e das edições, licença mensal x vitalícia, chip de teste, conta Meta Business, chave Groq, cláusula de risco de banimento no contrato
