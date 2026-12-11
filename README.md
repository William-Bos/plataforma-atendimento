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

### Ativar a edição Conecta

Na VPS, execute `sudo CONECTA=1 ./instalar.sh atendimento.suaempresa.com.br`. O instalador gera o token interno e ativa o serviço Conecta.

Para teste local, adicione `CONECTA_TOKEN` ao `.env` com um valor aleatório (por exemplo, gerado por `openssl rand -hex 32`) e rode `docker compose --profile conecta up -d --build`.

No painel do gestor, salve a lista em **Configurações → Modo teste** antes de parear um número comercial para teste. Em **Configurações → WhatsApp**, clique em **Conectar WhatsApp** e escaneie o QR Code pelo menu **Aparelhos conectados** no celular.

Envie uma mensagem de texto de um número autorizado, veja a conversa no painel e responda por lá. Confirme que um número fora da lista é ignorado. Rode `docker compose --profile conecta restart conecta` e verifique se o painel volta a mostrar **Conectado** com a sessão existente. A sessão fica no volume `sessao_conecta`.

Em **Configurações → WhatsApp**, o gestor pode ativar a presença “digitando…” e mudar o intervalo entre envios. Se a conexão cair, o atendimento mostra um aviso. Respostas na fila exibem **Aguardando envio** até o serviço despachar a mensagem.

### Configurar assistentes de IA

Em **Configurações → Assistentes de IA**, o gestor escolhe o provedor e o modelo, escreve as instruções, define o tom de voz e salva a chave do provedor. Depois pode enviar uma pergunta de teste pelo próprio painel. O teste usa a configuração salva e consome a cota da empresa se o provedor cobrar.

O instalador gera `IA_CHAVE_CRIPTOGRAFIA` no `.env`. Em desenvolvimento, gere esse valor com `openssl rand -hex 32` e reinicie a API. A chave fica fora do banco e deve ser guardada junto das informações necessárias para restaurar a instalação. O painel mostra se uma credencial está cadastrada.

Por padrão, **OpenAI compatível** usa `https://api.openai.com/v1`. Para outro servidor compatível, o responsável pela instalação define `IA_OPENAI_URL` com a URL HTTPS base. Para **Ollama**, define `IA_OLLAMA_URL` com a URL OpenAI compatível, incluindo `/v1`, acessível pela API.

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
