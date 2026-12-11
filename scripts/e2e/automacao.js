const { chromium } = require('playwright');
const B = 'http://localhost:5173', P = '/tmp/prints2/';
(async () => {
  require('fs').mkdirSync(P, { recursive: true });
  const nav = await chromium.launch();
  const p = await (await nav.newContext({ viewport: { width: 1440, height: 860 }, deviceScaleFactor: 2 })).newPage();
  const erros = []; p.on('pageerror', e => erros.push(e.message)); p.on('console', m => { if (m.type() === 'error') erros.push(m.text()); });
  await p.goto(B); await p.getByText('Vamos configurar').waitFor();
  await p.locator('form input').nth(0).fill('Clínica Sorriso Pleno');
  await p.locator('form input').nth(1).fill('Helena Prado'); await p.locator('form input').nth(2).fill('helena@sorrisopleno.com.br'); await p.locator('form input').nth(3).fill('senha-forte-1');
  await p.getByRole('button', { name: 'Começar' }).click(); await p.getByText('Escolha uma conversa').waitFor();

  await p.getByRole('link', { name: 'Automações' }).click();
  await p.getByRole('button', { name: 'Nova automação' }).click();
  await p.locator('input[placeholder^="ex.: Promo"]').fill('Promoção de dezembro');
  await p.getByRole('button', { name: 'Criar e abrir o editor' }).click();
  await p.getByRole('button', { name: /Publicar/ }).waitFor();

  await p.getByText('alterar').click();
  await p.locator('input[placeholder^="palavras"]').fill('promo, desconto');
  await p.locator('textarea[placeholder^="Só estes"]').fill('5511988887777');
  await p.getByRole('button', { name: 'Aplicar' }).click();

  const painel = () => p.locator('aside').last();
  const bloco = (t) => p.locator('.react-flow__node').filter({ hasText: t }).first();
  const add = (nome) => p.locator('aside').first().getByRole('button', { name: nome, exact: true }).click();

  await bloco('Olá, {{nome}}').click();
  await painel().locator('textarea').fill('Oi {{nome}}! Que bom te ver. Vou te fazer uma pergunta rápida.');
  // apaga o Fim inicial
  await p.locator('.react-flow__node').filter({ hasText: 'Fim' }).first().click();
  await p.getByText('Apagar este bloco').click();
  await bloco('Oi {{nome}}').click();
  await add('Pergunta');
  await painel().locator('textarea').fill('Qual a sua idade?');
  await painel().locator('input').fill('idade');
  await painel().locator('select').selectOption('numero');
  await add('Condição');
  await painel().locator('input[list]').fill('idade');
  await painel().locator('select').first().selectOption('maior');
  await painel().locator('textarea').fill('17');
  await add('Mensagem');
  await painel().locator('textarea').fill('Maior de idade: aproveite 10% off, {{nome}}!');
  await add('Etiqueta');
  await painel().locator('input').fill('Promo dezembro');
  await add('Fim');
  await bloco('idade é maior').click();
  await add('Mensagem');
  await painel().locator('textarea').fill('Para menores, fale com um responsável.');
  await p.locator('.react-flow__controls-fitview').click();
  await p.waitForTimeout(400);
  await p.screenshot({ path: P + '04-editor-completo.png' });

  await p.getByRole('button', { name: 'Publicar' }).click();
  await p.getByText(/Publicada/).waitFor();
  await p.screenshot({ path: P + '05-publicada.png' });
  await p.getByRole('link', { name: '← Automações' }).click();
  await p.getByText('Promoção de dezembro').waitFor();
  await p.screenshot({ path: P + '01-lista-de-automacoes.png' });

  // teste real no simulador: Marina (no público) e Carlos (fora do público)
  await p.getByRole('link', { name: 'Testar como cliente' }).click();
  await p.locator('input[placeholder="Mensagem"]').fill('Oi, vi a promo de vocês');
  await p.keyboard.press('Enter');
  await p.getByText('Qual a sua idade?').waitFor();
  await p.locator('input[placeholder="Mensagem"]').fill('dezoito');
  await p.keyboard.press('Enter');
  await p.getByText('Não consegui entender').waitFor();
  await p.locator('input[placeholder="Mensagem"]').fill('29');
  await p.keyboard.press('Enter');
  await p.getByText('aproveite 10% off').waitFor();
  await p.screenshot({ path: P + '06-automacao-rodando.png' });
  await p.getByRole('button', { name: 'Carlos Mendes' }).click();
  await p.locator('input[placeholder="Mensagem"]').fill('promo');
  await p.keyboard.press('Enter');
  await p.getByText('Com qual setor').waitFor();
  console.log('Carlos (fora do público) recebeu o menu padrão: ok');

  // testar rascunho pelo editor
  await p.getByRole('link', { name: 'Automações' }).click();
  await p.getByText('Promoção de dezembro').click();
  await p.getByRole('button', { name: 'Testar' }).click();
  await p.getByText('Testando o rascunho').waitFor();
  await p.getByRole('button', { name: 'Nova conversa deste cliente' }).click();
  await p.getByRole('button', { name: 'Carlos Mendes' }).click();
  await p.getByRole('button', { name: 'Nova conversa deste cliente' }).click();
  await p.locator('input[placeholder="Mensagem"]').fill('qualquer coisa');
  await p.keyboard.press('Enter');
  await p.getByText('Qual a sua idade?').waitFor();
  await p.screenshot({ path: P + '07-testar-rascunho.png' });
  console.log('erros:', JSON.stringify(erros));
  await nav.close();
})().catch(e => { console.error(e.message.slice(0, 500)); process.exit(1); });
