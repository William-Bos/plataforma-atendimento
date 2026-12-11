# Plano e andamento

> Fonte de verdade do plano. Atualize o status ao terminar cada etapa e faça commit + push a cada mudança.
> Plano original (com custos e preços): https://claude.ai/artifact/3qMYxWP2GhkMkaZnyXpiZD
> Decisões de arquitetura, ordem de implementação e critérios de aceite por entrega: [Arquitetura e testes](ARQUITETURA-E-TESTES.md).

## Produto
Plataforma de atendimento no WhatsApp com IA, filas de atendentes e automações visuais, vendida para várias empresas. **Cada cliente instala no próprio servidor** (nada fica hospedado pelo dono do produto). Duas edições do mesmo código:
- **Oficial**: API da Meta (Cloud API). Sujeita às regras e à cobrança da Meta.
- **Conecta**: QR Code (Baileys). Sem custo de WhatsApp, com risco de banimento (contrato deve avisar).

O cliente paga a própria IA (chave Groq/OpenAI dele; Ollama local opcional). Preço sugerido: implantação R$ 1.200 a 2.200 + licença mensal R$ 149 a 249.

Todos os clientes usam a mesma base de código, o mesmo painel e os mesmos componentes visuais. Marca, equipe, filas, horários e automações são configurações da instalação. As edições compartilham o atendimento e variam na conexão e nos recursos do canal de WhatsApp.

## Decisões do William
- Do zero, sem reaproveitar o repositório `atendente-whatsapp-ia`.
- Produto vendável desde o começo, instalado no cliente.
- Duas edições (oficial e não oficial).
- Não oferecer "IA sem custo": IA é custo mensal de toda empresa.
- Treinamento e memória da IA têm que vir prontos.
- **Automações com blocos bem específicas**: condições, loops, variáveis, e poder restringir a automação a números específicos.
- Quer testar tudo: número de teste da Meta (Oficial) e chip/número comercial dele na Conecta, **só com conhecidos** (precisa do modo teste por lista de números).
- Registrar no repositório todo o planejamento e cada mudança (pode precisar continuar em outra ferramenta).

## Status

### Fase 1: base do produto ✅ (PR #1)
Login e perfis, primeira configuração guiada, filas e distribuição, caixa em tempo real, equipe, contatos, marca e horário, simulador, Docker + `instalar.sh`, CI.

- [x] Revisão de acesso ao atendimento: gestão vê todas as conversas, atendentes veem as próprias e as filas às quais pertencem. A conexão em tempo real autentica após abrir e envia avisos sem telefone ou código da conversa.

### Fase 2: Conecta + IA + licença
- [x] Modo teste: lista de números que a plataforma atende (os outros são ignorados). Configurações > Modo teste; `Atendimento.pode_receber`; o simulador ignora o modo teste
- [x] Primeira entrega da Conecta no código: painel de pareamento, sessão persistente, reconexão, entrada e saída de texto pelo atendimento existente, fila de saída persistente e deduplicação de entrada. Geração do QR Code confirmada em Docker.
- [ ] Validar com um celular real: ler o QR Code, trocar mensagens com número liberado, conferir que outro número é ignorado e repetir após reiniciar o serviço.
- [x] Operação da Conecta no código: alerta de queda no atendimento, indicação de envio na fila, "digitando…" e intervalo configuráveis pela gestão. O teste com celular inclui essas opções.
- [x] Redis e trabalhador de tarefas no Compose. Esperas e envios ficam no PostgreSQL. Em Docker, a espera foi retomada após reiniciar o trabalhador com Redis desligado e os avisos voltaram após subir o Redis. A suíte verifica dois consumidores disputando a mesma espera.
- [x] Assistentes de IA configuráveis no painel: instruções, tom, modelo, credencial cifrada por instalação e teste de texto (`ProvedorIA`: Groq, OpenAI compatível, Ollama). Teste automatizado usa provedor simulado.
- [ ] Validar os três provedores em ambiente real, incluindo credencial inválida, cota e endereço local.
- [x] Base de conhecimento com FAQ, documentos TXT/Markdown e páginas HTTPS de origens autorizadas. A busca textual usa português, e o trabalhador pode indexar vetores no pgvector com um provedor de embeddings configurado.
- [ ] Validar a busca semântica com o modelo e o conteúdo da instalação real.
- [x] Orientações por palavras-chave, com rascunho e versão publicada independentes. O teste do assistente pode usar o rascunho e exibe fontes e quantidade de orientações aplicadas.
- [x] Revisão de respostas da IA (👍/👎) e da equipe, perguntas sem fonte, reaproveitamento de respostas aprovadas e memória individual do contato.
- [x] Copiloto do atendente com resumo e rascunho editável, assistente de reserva configurável e acompanhamento de modelo, tempo, tokens e falhas recentes.
- [x] Licença Ed25519 offline por instalação, prazo e edição. Painel permite ativar e renovar. A gestão conserva acesso à consulta com licença pendente ou vencida.
- [x] Backup diário no perfil de produção com retenção local. Um backup gerado em Docker foi restaurado em outro banco e o conteúdo foi conferido.

### Fase 3: Oficial + construtor de automações
- [x] Motor de automações (backend): gatilhos, público por número/etiqueta, condição, loop, variáveis, esperar, etiquetar, webhook, transferir, encerrar — ver `docs/AUTOMACOES.md`
- [x] Testes do motor (17 testes em `backend/tests/test_fluxos.py`)
- [x] Editor visual (React Flow) + tela de automações
- [x] Testar rascunho no simulador (?fluxo=ID)
- [x] Bloco "Responder com IA" no editor e no motor. Possui caminhos para resposta, falta de fonte e falha. O teste automatizado exercita o caminho pelo simulador com assistente simulado.
- [x] Edição Oficial no código: cadastro do número, webhook assinado, troca de texto, modelos de texto aprovados e status de entrega no atendimento.
- [ ] Validar a Oficial com um número de teste da Meta e um domínio público de homologação.

### Fase 4: campanhas, agenda e relatórios
- [x] Campanhas com importação de CSV, prévia, consentimento, descadastro, modo teste, intervalo e controle de início, pausa e cancelamento. Na Oficial são usados modelos de texto aprovados sem parâmetros.
- [ ] Aceite de uma campanha real com destinatários de teste após homologar os canais.
- [x] Agenda de horários com disponibilidade, bloco de automação, reagendamento e cancelamento. O simulador não ocupa vagas reais.
- [x] Webhooks de saída assinados com histórico e tentativas. API própria com chaves revogáveis e escopos de leitura e etiquetas. Integração HTTP com n8n documentada.
- [ ] Aceite com uma instância real do n8n.
- [x] Relatórios por período para tempo de primeira resposta humana, encerramentos com IA e estimativas de gasto de IA e WhatsApp Oficial com tarifas da instalação.
- [ ] Botão de atualizar (imagens Docker) e modo multiempresa para agências

## Pendências do William
Nome do produto e das edições · mensalidade ou licença vitalícia · chip/número de teste · conta Meta Business (fase 3) · chave da Groq · contrato com aviso de risco de banimento.

## Como testar o que já existe
`docker compose up --build` e abrir http://localhost:8080 (no PC do William: porta 8090). Primeira tela = configuração. "Testar como cliente" simula o WhatsApp.

Para habilitar a Conecta, siga [Ativar a edição Conecta](../README.md#ativar-a-edição-conecta).

## Revisão de segurança (11/12)
Corrigido: bloqueio de tentativa e erro no login (8 erros/15 min por e-mail, 429), tempo de resposta igual para e-mail inexistente, cabeçalhos de segurança no nginx, API rodando sem root, react-router atualizado (npm audit limpo).
Pendente/atenção: bloqueio de login fica em memória (reinicia com a API; com várias réplicas precisa Redis); `docker-compose.yml` ainda aceita `troque-esta-senha` se rodar sem `.env` (o `instalar.sh` gera senha forte; local não expõe o banco); licença é offline e o cliente com acesso ao servidor pode desligar a verificação (limite de qualquer produto instalado no cliente, proteger com contrato); Baileys (Conecta) é não oficial, com risco de banimento.
### Segunda rodada da revisão (11/12/2026)
Revisão de todos os commits até `a79c8e3`. 52 testes passavam e o painel compilava. Correções feitas:
- Login: senha com no máximo 200 caracteres (evita requisição gigante no scrypt).
- Primeira configuração: `CODIGO_INSTALACAO` gerado pelo `instalar.sh` e pedido na tela. Antes, quem abrisse o domínio primeiro virava gestor. Trava contra duas instalações simultâneas.
- Licença vencida: a rota real de saída é `/api/sair` (a liberação apontava para `/api/logout`).
- "sair" / "parar mensagens" durante atendimento humano ou na fila agora chega na equipe (antes a mensagem sumia); continua bloqueando campanhas.
- Conecta: falha de uma mensagem (502) marca `entrega=falhou` e não trava a fila; número desconectado (503) mantém pendente.
Risco que fica (decidir depois): com licença vencida, as mensagens recebidas (webhook Oficial e entrada Conecta) são recusadas.

### Segurança da conta (11/12, 2ª rodada)
- Bloqueio de login no banco (tabela `tentativa_login`): 8 erros por e-mail ou 20 por IP em 15 min = 429. O IP real vem do nginx (`set_real_ip_from`), nunca de cabeçalho vindo de fora.
- Autenticador (TOTP, RFC 6238) em Minha conta, com QR Code, 8 códigos de recuperação de uso único, código nunca reutilizado. Segredo cifrado (AES-GCM).
- Senha: mínimo 8, letras e números, sem lista de senhas comuns, sem o e-mail; confirmação na instalação e na troca; trocar a senha encerra as outras sessões.
- Sessão cai após inatividade (padrão da empresa, 30 min; cada pessoa pode ter outro). O painel avisa 1 min antes. Consultas automáticas (sem `X-Atividade`) não renovam.
- Papéis e permissões (`papel`): conversas_todas, automacoes, ia, conhecimento, campanhas, agenda, relatorios, equipe, canais, configuracoes. Administrador (perfil GESTOR) tem tudo e é o único que edita papéis. O servidor confere em cada rota (`exige("...")`); o menu só esconde.
- Arquivos: CSV/TXT/MD recusam binário e caracteres de controle; nomes importados neutralizam fórmula de planilha. API sem `/docs` (liga com `EXPOR_DOCS=true`), erros 500 sem detalhes, `Cache-Control: no-store`.
- Banco: sem SQL montado por texto (só ORM e consultas fixas com parâmetros).
- Design: pulso de confirmação, troca de ícones com blur, efeito elástico nas bordas da rolagem, login em etapas, alvos de 44 px, opções avançadas recolhidas, retorno visual imediato (< 100 ms), respeita "reduzir movimento".

### Complemento do reforço (11/12/2026)
Duas sessões fizeram o mesmo reforço ao mesmo tempo; ficou a versão de `bd77e96` (tentativas no banco, códigos de recuperação, papéis). A minha ficou só no branch local `backup/seguranca-claude-local`. Completei o que faltava nela:
- Gestão desliga o autenticador de quem perdeu o celular e os códigos (`POST /api/usuarios/{id}/2fa/remover`, botão na Equipe; derruba as sessões; só administrador mexe em administrador).
- Senha trocada pela gestão derruba as sessões abertas daquela pessoa.
- "Repita a senha" também no cadastro da equipe.
- Content-Security-Policy e HSTS no nginx.
Pontos de atenção: `/api/eu/2fa/iniciar` não pede a senha (quem roubar uma sessão aberta pode ligar o autenticador, mas a gestão agora consegue remover); sem `IA_CHAVE_CRIPTOGRAFIA`, o segredo do autenticador é cifrado com chave derivada do endereço do banco (o instalar.sh sempre gera a chave); o bloqueio por e-mail permite que alguém trave a conta de outra pessoa por 15 min errando a senha de propósito.

### Design: princípios aplicados (11/12/2026)
Base criada pela sessão da nuvem (`Confirmado`, `IconeTroca`, `Elastico`, classes em `index.css`). Aplicado no resto do painel:
- Pulso de sucesso (`Confirmado`) em todo "Salvo" (configurações, IA, base de conhecimento, memória, WhatsApp Oficial, campanhas, avaliação de resposta).
- Troca de ícone com desfoque: botão Enviar vira ✓ por 0,9 s depois do envio.
- Elástico ao passar das bordas: lista de conversas e mensagens (`Elastico principal={false}` para não repetir `<main>`).
- Foco por etapas: janelas (`Modal`) entram com animação, fundo desfocado, fecham com Esc e têm `role="dialog"`.
- Fitts: botões só de ícone com alvo de 40 px (`.alvo`): fechar janela, sair, 👍/👎; Responder/Nota maiores.
- Hick: no cabeçalho da conversa fica uma ação principal (Assumir ou Transferir); Devolver, Modelo do WhatsApp e Encerrar ficam em "Mais".
- Doherty (< 400 ms): mensagem aparece na hora (envio otimista, fica clara ao confirmar; volta para o campo se falhar) e esqueleto animado no lugar de "Carregando…".

### Organização do painel (11/12/2026, pedido do William)
- Instalação sem "tipo de negócio": sempre começa neutra (modelo `padrao`: uma fila "Atendimento", mensagens genéricas). Cada venda é ajustada no painel. Os outros modelos seguem em `modelos_prontos.py` só para testes.
- Depois de instalar, abre `/primeiros-passos`: guia em ordem (empresa, filas, equipe, teste no simulador, WhatsApp, autenticador, IA opcional). Alguns passos se marcam sozinhos (WhatsApp conectado, equipe com mais de 1 pessoa, autenticador ligado); os outros a pessoa marca (guardado no navegador).
- Configurações em áreas com menu lateral (`/configuracoes/:secao`): Empresa, Respostas rápidas, Modo teste, WhatsApp (QR Code com passo a passo + API oficial), Integrações, Assistentes de IA, Base de conhecimento, Licença. Cada área aparece só para quem tem a permissão.
- Equipe em abas (`/equipe/pessoas|filas|papeis`): tabela de pessoas com busca, filas com quem está nelas, papéis com "Duplicar", permissões agrupadas (Atendimento, Marketing e automação, IA, Gestão, Administração) e tabela "quem pode o quê" (modelo Zendesk/Freshdesk/Chatwoot).
- Permissões novas: `respostas_rapidas` (antes exigia `configuracoes`) e `integracoes` (antes exigia `canais`). Papéis já criados que tinham `canais` precisam ganhar `integracoes` na tela de papéis.
- Atendimento: lista ocupa a altura toda, abas Minhas/Fila/Bot/Todas, botão "Encerradas", telas vazias com orientação.
- Modo escuro: botão lua/sol no menu; segue o sistema até a pessoa escolher (`lib/tema.ts`, variáveis de cor em `index.css`).

### Tema visual (11/12)
William escolheu o tema **Oceano** (azul-petróleo #0e8f9a, neutros frios; modo escuro azul-marinho). Hover de abas e menu só muda a cor, em 320 ms. A cor da marca de cada empresa continua configurável em Configurações > Empresa; a migração 0019 troca as cores padrão antigas (#0f766e e #4f46e5) pela nova.

### Paleta do produto (11/12/2026)
- A cor deixou de ser escolha da empresa: o painel usa a paleta do produto, a mesma para todos (o campo `cor_primaria` continua no banco, mas a tela não mostra nem aplica).
- William escolheu "Índigo suave" entre 10 mockups (https://claude.ai/artifact/UiYR1SoLsMWqqjr8DCt75g): índigo `#5b5fd6` (escuro `#7175ea`), neutros levemente lavanda. Tudo em `frontend/src/index.css`.

### Movimento (11/12/2026, pedido do William)
- Mola (`--mola`, `--mola-suave` em `index.css`, curvas `linear()`): janelas, cartões e telas entram com leve passada do ponto.
- Microinterações: botão magnético (`lib/movimento.ts`), contador que estica (`Contador`), segurar para confirmar (`SegurarParaConfirmar`: encerrar conversa, apagar papel), arrastar janela para baixo para fechar (`Modal`), abas arrastáveis com pílula deslizante (`Deslizante`).
- Navegação: View Transitions (`viewTransition` nos links do menu, configurações e equipe; o menu fica parado e o conteúdo desliza).
- Rolagem: `.revelar` (aparece ao entrar na tela, `animation-timeline: view()`); números dos relatórios correm até o valor.
- Tudo respeita "reduzir movimento" do sistema.
