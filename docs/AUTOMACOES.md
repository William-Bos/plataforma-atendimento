# Automações (construtor de blocos)

Código: `backend/app/servicos/fluxos.py` (motor e validação), `backend/app/rotas/fluxos.py` (API), tabela `fluxo`, campos `fluxo_*` da `conversa`.

## Conceitos
- **Fluxo** = grafo de blocos. `rascunho` é o que se edita; `publicado` é o que roda (publicar valida o desenho).
- **Gatilho** (`fluxo.gatilho`): `palavra_chave` (`palavras`), `primeira_mensagem`, `fora_horario`, `qualquer`. Só dispara com a conversa no estado BOT e sem outra automação rodando. Maior `prioridade` primeiro.
- **Público** (`fluxo.publico`): `numeros` (compara os 8 últimos dígitos, ignora o 9 extra) e `etiquetas`. Vazio = todos. Serve para automações "só para estes números".
- **Estado na conversa**: `fluxo_id`, `fluxo_no` (bloco atual), `fluxo_estado` (`variaveis`, `loops`, `tentativas`, `rascunho`), `fluxo_espera_ate`. Qualquer mudança de estado da conversa (fila, humano, encerrada) encerra a automação.

## Grafo
`{"nos": [{"id", "tipo", "dados", "posicao": {"x","y"}}], "ligacoes": [{"id", "de", "saida", "para"}]}`

| Bloco | Dados | Saídas |
| --- | --- | --- |
| `inicio` | | `padrao` |
| `mensagem` | `texto` | `padrao` |
| `responder_ia` | `assistente_id`, `pergunta` (pode usar `{{mensagem}}`), `exigir_fontes` (padrão: sim) | `ok`, `sem_contexto`, `erro` |
| `agenda` | `recurso` opcional, `texto` de apresentação | `ok`, `indisponivel` |
| `botoes` | `texto`, `opcoes: [{id, texto}]` | id de cada opção, `outro` |
| `pergunta` | `texto`, `variavel`, `validacao` (nenhuma/numero/email/telefone) | `ok`, `invalido` (após 3 erros) |
| `condicao` | `regras: [{variavel, operador, valor}]`, `combinador` (e/ou) | `sim`, `nao` |
| `loop` | `modo` (`vezes` + `vezes`, ou `enquanto` + `regras`) | `corpo` (volta ao loop), `fim` |
| `esperar` | `quantidade`, `unidade` (minutos/horas/dias) | `padrao` |
| `definir_variavel` | `variavel`, `valor`, `operacao` (definir/somar) | `padrao` |
| `etiquetar` | `acao` (adicionar/remover), `etiqueta` | `padrao` |
| `webhook` | `url`, `metodo`, `corpo`, `variavel`, `campo` | `ok`, `erro` |
| `transferir_fila` | `fila_id` | (fim) |
| `encerrar` | `mensagem` | (fim) |
| `fim` | | (fim) |

Operadores: `igual`, `diferente`, `contem`, `nao_contem`, `comeca_com`, `maior`, `menor`, `vazio`, `nao_vazio`, `em_lista` (lista separada por vírgula; números de telefone comparam pelos 8 últimos dígitos).

O bloco Webhook só chama origens autorizadas em `INTEGRACOES_ORIGENS`, mesmo depois de interpolar a URL. Respostas de redirecionamento seguem pelo caminho de erro.

## Variáveis (usar como `{{nome}}` nos textos)
Do contato e do momento: `nome`, `contato.nome`, `telefone`, `contato.email`, `contato.etiquetas`, `hora` (HH:MM), `dia_semana` (seg..dom), `horario_comercial` (sim/nao), `empresa`, `canal`. Da conversa: `mensagem` (última do contato), `opcao` (texto do botão escolhido), `repeticao` (volta atual do loop). As criadas pelo fluxo (Pergunta, Variável, Webhook) também.

## Regras do motor
- Trava de 200 blocos por rodada (evita loop infinito); `enquanto` para em 100 voltas.
- Esperas são retomadas por `retomar_esperas` em lotes de até 20 no trabalhador, com intervalo de 5 s. Em desenvolvimento sem Compose, a API roda o trabalhador localmente por padrão. Mensagens do contato durante a espera não andam o fluxo.
- Teste de rascunho: o simulador pode forçar um fluxo (`fluxoId`) mesmo com público/gatilho que não conferem; a conversa guarda `rascunho: true`.
- O bloco Responder com IA usa as orientações publicadas no canal real. O gestor pode testar o bloco com as orientações em rascunho pelo simulador. O motor permite uma chamada ao assistente por rodada e segue pelo caminho de falha ou de falta de fonte quando aplicável.
- O bloco Agenda apresenta até cinco horários livres no fuso da empresa. Ao escolher, a conversa segue por `ok` e recebe as variáveis `agenda_id` e `agenda_horario`. Se a vaga já tiver sido ocupada, o fluxo segue por `indisponivel`. No simulador, a escolha percorre o fluxo sem ocupar a vaga real.
- Eventos gravados: `fluxo_iniciado`, `fluxo_terminou` (com `motivo`).
