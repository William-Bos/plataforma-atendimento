const { chromium } = require('playwright');
const B = 'http://localhost:5173';
const P = '/tmp/prints/';
(async () => {
  const navegador = await chromium.launch();
  const ctx = await navegador.newContext({ viewport: { width: 1440, height: 860 }, deviceScaleFactor: 2 });
  const p = await ctx.newPage();
  const erros = [];
  p.on('pageerror', e => erros.push(e.message));
  p.on('console', m => { if (m.type() === 'error') erros.push(m.text()); });

  await p.goto(B);
  await p.getByText('Vamos configurar').waitFor();
  const campos = p.locator('form input');
  await campos.nth(0).fill('Clínica Sorriso Pleno');
  await p.getByText('Clínica ou consultório').click();
  await p.locator('form input').nth(1).fill('Helena Prado');
  await p.locator('form input').nth(2).fill('helena@sorrisopleno.com.br');
  await p.locator('form input').nth(3).fill('senha-forte-1');
  await p.screenshot({ path: P + '01-primeira-configuracao.png' });
  await p.getByRole('button', { name: 'Começar' }).click();
  await p.getByText('Escolha uma conversa').waitFor();

  // cria atendente pela API com o token do navegador
  const token = await p.evaluate(() => localStorage.getItem('atendimento.token'));
  const api = async (metodo, caminho, corpo) => p.evaluate(async ([m, c, b, t]) => {
    const r = await fetch('/api' + c, { method: m, headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + t }, body: b ? JSON.stringify(b) : undefined });
    return r.json();
  }, [metodo, caminho, corpo, token]);
  await api('POST', '/usuarios', { nome: 'Ana Lima', email: 'ana@sorrisopleno.com.br', perfil: 'ATENDENTE', senha: 'senha-forte-2', filas: [2], limiteConversas: 4 });
  await api('POST', '/usuarios', { nome: 'Bruno Reis', email: 'bruno@sorrisopleno.com.br', perfil: 'ATENDENTE', senha: 'senha-forte-2', filas: [1, 3], limiteConversas: 4 });

  // cliente no simulador
  await p.getByRole('link', { name: 'Testar como cliente' }).click();
  await p.locator('input[placeholder="Mensagem"]').fill('Oi, boa tarde! Queria marcar uma limpeza');
  await p.keyboard.press('Enter');
  await p.getByRole('button', { name: 'Agendamento' }).first().waitFor();
  await p.getByRole('button', { name: 'Agendamento' }).last().click();
  await p.getByText('Aqui é Helena').waitFor();
  await p.screenshot({ path: P + '02-testar-como-cliente.png' });

  // outros clientes em fila (Helena fica ausente)
  await p.locator('select').selectOption('AUSENTE');
  await api('POST', '/simulador/mensagens', { telefone: '5511977776666', nome: 'Carlos Mendes', texto: 'Olá' });
  await api('POST', '/simulador/mensagens', { telefone: '5511977776666', nome: 'Carlos Mendes', texto: '2' });
  await api('POST', '/simulador/mensagens', { telefone: '5521966665555', nome: 'Juliana Prates', texto: 'Bom dia' });
  await api('POST', '/simulador/mensagens', { telefone: '5521966665555', nome: 'Juliana Prates', texto: 'Dúvidas' });

  // painel
  await p.getByRole('link', { name: /Atendimento/ }).click();
  await p.getByText('Marina Souza').first().click();
  await p.locator('textarea').first().fill('Olá, Marina! Temos horário quinta às 14h ou sexta às 9h. Qual prefere?');
  await p.keyboard.press('Enter');
  await p.getByText('Qual prefere?').first().waitFor();
  await p.getByRole('button', { name: /Nota interna/ }).click();
  await p.locator('textarea').first().fill('Paciente prefere horários à tarde.');
  await p.keyboard.press('Enter');
  await p.getByText('Nota de Helena Prado').waitFor();
  await p.screenshot({ path: P + '03-atendimento.png' });

  await p.getByRole('button', { name: /^Na fila/ }).click();
  await p.getByText('Carlos Mendes').first().waitFor();
  await p.screenshot({ path: P + '04-fila.png' });

  await p.getByRole('button', { name: /Todas/ }).click();
  await p.getByText('Marina Souza').first().click();
  await p.getByRole('button', { name: 'Transferir' }).click();
  await p.getByText('Para uma pessoa').waitFor();
  await p.screenshot({ path: P + '05-transferir.png' });
  await p.keyboard.press('Escape');
  await p.mouse.click(10, 10);

  await p.getByRole('link', { name: 'Equipe e filas' }).click();
  await p.getByText('Ana Lima').waitFor();
  await p.screenshot({ path: P + '06-equipe-filas.png' });
  await p.screenshot({ path: '/tmp/antes-config.png' });
  await p.getByRole('link', { name: 'Configurações' }).click();
  await p.getByRole('heading', { name: 'Horário de atendimento' }).waitFor();
  await p.screenshot({ path: P + '07-configuracoes.png', fullPage: true });
  await p.getByRole('link', { name: 'Contatos' }).click();
  await p.getByText('Juliana Prates').waitFor();
  await p.screenshot({ path: P + '08-contatos.png' });

  // atendente entra e recebe da fila ao ficar disponível
  const p2 = await (await navegador.newContext({ viewport: { width: 1440, height: 860 }, deviceScaleFactor: 2 })).newPage();
  await p2.goto(B + '/login');
  await p2.screenshot({ path: P + '00-login.png' });
  await p2.locator('input[type=email]').fill('ana@sorrisopleno.com.br');
  await p2.locator('input[type=password]').fill('senha-forte-2');
  await p2.getByRole('button', { name: 'Entrar' }).click();
  await p2.getByText('Escolha uma conversa').waitFor();
  await p2.locator('select').selectOption('ONLINE');
  await p2.getByText('Carlos Mendes').first().waitFor({ timeout: 5000 });
  await p2.getByText('Carlos Mendes').first().click();
  await p2.getByText('Aqui é Ana').first().waitFor();
  await p2.screenshot({ path: P + '09-atendente-recebe-da-fila.png' });

  console.log('erros:', JSON.stringify(erros));
  await navegador.close();
})().catch(async e => { console.error(e.message.slice(0,300)); process.exit(1); });
