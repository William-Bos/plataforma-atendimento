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

### Ativar a edição Oficial

Para homologar, use o número de teste da Meta. Configure em `.env` o segredo do aplicativo em `META_APP_SECRET` e um token aleatório de verificação em `META_VERIFY_TOKEN`. Suba a instalação com HTTPS e informe no painel em **Configurações → WhatsApp Oficial** os IDs do número e da conta empresarial e o token de acesso. O token de acesso fica cifrado pela chave da instalação.

Cadastre na Meta a URL pública exibida no painel, terminada em `/api/oficial/webhook`, e o mesmo valor de `META_VERIFY_TOKEN`. Inscreva o aplicativo no campo de mensagens. O webhook verifica a assinatura das notificações com o segredo do aplicativo. [Documentação de webhooks da Meta](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/)

Ative o modo teste e confirme a troca de texto com um destinatário autorizado. Depois de assumir a conversa no painel, use **Modelo do WhatsApp** para enviar um modelo de texto aprovado, com ou sem parâmetros posicionais no corpo. Confira os estados de entrega no atendimento. Quando a API não confirma um envio, a fila mostra o estado indeterminado para que a equipe possa conferir a entrega antes de reenviar. [Documentação do WhatsApp Business Platform](https://developers.facebook.com/documentation/business-messaging/whatsapp/overview/)

### Configurar assistentes de IA

Em **Configurações → Assistentes de IA**, o gestor escolhe o provedor e o modelo, escreve as instruções, define o tom de voz e salva a chave do provedor. Depois pode enviar uma pergunta de teste pelo próprio painel. O teste usa a configuração salva e consome a cota da empresa se o provedor cobrar.

O instalador gera `IA_CHAVE_CRIPTOGRAFIA` no `.env`. Em desenvolvimento, gere esse valor com `openssl rand -hex 32` e reinicie a API. A chave fica fora do banco e deve ser guardada junto das informações necessárias para restaurar a instalação. O painel mostra se uma credencial está cadastrada.

O instalador também gera `CODIGO_INSTALACAO` e mostra o código no fim. A tela de primeira configuração pede esse código, para ninguém tomar a instalação antes do dono. Sem a variável (desenvolvimento), o código não é pedido.

Por padrão, **OpenAI compatível** usa `https://api.openai.com/v1`. Para outro servidor compatível, o responsável pela instalação define `IA_OPENAI_URL` com a URL HTTPS base. Para **Ollama**, define `IA_OLLAMA_URL` com a URL OpenAI compatível, incluindo `/v1`, acessível pela API.

### Organizar a base de conhecimento

Em **Configurações → Base de conhecimento**, cadastre perguntas frequentes, carregue documentos TXT ou Markdown em UTF-8 ou importe uma página HTML. As páginas precisam usar HTTPS e pertencer às origens definidas no `.env` em `SITES_CONHECIMENTO`, separadas por vírgulas. Exemplo de origem: `https://ajuda.suaempresa.com.br`.

A busca textual usa português no PostgreSQL. Para adicionar busca semântica, configure `IA_EMBEDDINGS_URL` com a URL base de um provedor OpenAI compatível que ofereça embeddings, incluindo `/v1`, e informe `IA_EMBEDDINGS_MODELO`. Se o provedor exigir credencial, defina `IA_EMBEDDINGS_CHAVE` e use HTTPS. O trabalhador indexa os trechos em segundo plano. A busca textual continua disponível durante a indexação ou se o provedor estiver fora do ar.

Cada assistente pode ter orientações acionadas por palavras-chave. Salve o rascunho, teste uma pergunta com o rascunho selecionado e publique quando a resposta estiver adequada. No editor de automações, selecione o assistente no bloco **Responder com IA** e ligue os caminhos de resposta, falta de fonte e falha conforme o fluxo.

No atendimento, avalie uma resposta da IA ou sugira uma resposta da equipe. A gestão revisa em **Configurações → Aprendizado da IA**, junto das perguntas que ficaram sem fonte. Uma resposta aprovada pode ser reutilizada pelo mesmo assistente quando a pergunta se repetir. Use **Memória do contato** para registrar informações que só servem para os atendimentos daquele contato.

Abra **Copiloto de IA** na conversa para gerar um resumo ou inserir um rascunho editável no campo de resposta. O envio precisa ser feito pelo atendente. Em **Assistentes de IA**, a gestão pode escolher um assistente de reserva para falhas temporárias do provedor e acompanhar o desempenho recente.

O Compose instala a extensão pgvector na imagem do banco. Para rodar fora do Compose, instale a extensão para a versão do PostgreSQL usada pelo ambiente antes de aplicar as migrações.

### Emitir e ativar licenças

Na máquina do emissor, em `backend/`, rode `uv run python -m app.licenca_emissor gerar-chave /caminho/privado/chave.ed25519`. Guarde o arquivo da chave privada fora do repositório e das instalações dos clientes. Copie somente a chave pública exibida para `LICENCA_CHAVE_PUBLICA` no `.env` da instalação.

O instalador gera `LICENCA_INSTALACAO`. Após subir o Compose, copie o identificador em **Configurações → Licença**. Emita o código com `uv run python -m app.licenca_emissor emitir /caminho/privado/chave.ed25519 ID AAAA-MM-DD conecta`. Para as duas edições, informe `conecta oficial`. O cliente cola o código no painel. A data informada é o último dia de validade em UTC.

Com chave pública configurada, a licença pendente, inválida ou vencida pausa operações e envios e preserva a consulta e a renovação pela gestão.

### Backup e restauração

O perfil de produção mantém um backup diário do PostgreSQL no volume `backups_banco`. Os arquivos usam o formato customizado do `pg_dump`, nomes por data UTC e retenção de 14 dias. Para um backup imediato, rode `docker compose --profile producao run --rm backup agora`. Guarde cópias protegidas em outro local e preserve separadamente o `.env` e o volume `sessao_conecta` quando precisar recuperar chaves de IA, a identidade da instalação e a sessão do WhatsApp.

Para testar a restauração, use um banco vazio com outro nome. Rode os comandos abaixo no servidor, substituindo a data do arquivo pela data exibida no backup.

```bash
docker compose --profile producao run --rm --entrypoint createdb backup plataforma_restauracao
docker compose --profile producao run --rm --entrypoint pg_restore backup \
  --no-owner --exit-on-error --dbname=plataforma_restauracao /backups/plataforma-AAAA-MM-DD.dump
```

Depois, consulte no banco de restauração uma conversa, um fluxo e a configuração de marca conhecidos.

### Agendar pelo atendimento

A gestão abre horários na tela **Agenda** no fuso da empresa. Use o bloco **Agenda** em uma automação para mostrar vagas ao contato e conecte os caminhos de confirmação e indisponibilidade. No caminho de confirmação, as variáveis `{{agenda_horario}}` e `{{agenda_id}}` identificam a escolha. O gestor pode reagendar ou cancelar reservas no painel.

### Preparar campanhas

Use um CSV em UTF-8 com as colunas `telefone,nome,consentimento,origem`. Informe o DDI e registre a origem da autorização de cada contato. A prévia separa os inválidos, duplicados, sem consentimento e os que podem receber no momento. Salve o rascunho e só inicie depois de conferir canal, texto e público. No teste real, ligue o modo teste e use os números já autorizados.

A Conecta envia texto e inclui instrução de descadastro. A Oficial usa modelos de texto aprovados sem parâmetros. Em ambas, contatos que responderem **SAIR** ou **PARAR MENSAGENS** ficam fora dos próximos envios. A pausa ou o cancelamento interrompe os envios ainda na fila. Um despacho em andamento pode terminar.

### Consultar relatórios

Selecione o período no fuso da empresa. A primeira resposta considera o tempo entre a primeira mensagem recebida e a primeira resposta da equipe. Um encerramento com IA conta quando a conversa teve resposta automática da IA e nenhuma passagem pelo atendimento humano. As conversas do simulador ficam fora desses indicadores.

Informe as tarifas em reais nos modelos e categorias com uso registrado. Os custos estimam o consumo a partir dos tokens informados nas execuções registradas e das mensagens que a Meta identificou como cobradas. O painel informa quando faltar tarifa ou medição.

### Conectar integrações e n8n

Autorize no `.env` as origens usadas pelo bloco Webhook e pelas integrações de saída em `INTEGRACOES_ORIGENS`. Liste origens completas, por exemplo `https://n8n.suaempresa.com.br`. Em **Configurações → Integrações**, informe a URL do webhook do n8n e os escopos mínimos para a sua automação. Copie a chave da API e o segredo no cadastro.

No n8n, use um nó Webhook para receber o POST JSON. Confira a assinatura HMAC-SHA256 em `X-Plataforma-Assinatura` usando o segredo e o conteúdo exato `X-Plataforma-Tempo + "." + corpo bruto`. O cabeçalho `X-Plataforma-Tempo` contém o horário em segundos Unix. Rejeite assinaturas incorretas ou antigas e use `X-Plataforma-Evento` como chave de deduplicação. No painel, **Enviar evento de teste** confirma a entrega antes de ativar o fluxo.

O nó HTTP Request pode consultar `GET /api/integracoes/v1/conversas/{id}/mensagens` ou atualizar etiquetas por `PUT /api/integracoes/v1/contatos/{id}/etiquetas`, com `Authorization: Bearer CHAVE` e o escopo correspondente. O corpo de etiquetas aceita `adicionar` e `remover`, ambos listas de strings. A consulta de mensagens usa `depoisDe` como cursor e exclui notas internas.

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
