import { createHash, timingSafeEqual } from "node:crypto";
import { createServer } from "node:http";
import { setTimeout as esperar } from "node:timers/promises";
import makeWASocket, { DisconnectReason, normalizeMessageContent } from "@whiskeysockets/baileys";
import pino from "pino";
import QRCode from "qrcode";
import { carregarSessao } from "./sessao.js";

const token = process.env.CONECTA_TOKEN;
const api = process.env.CONECTA_API ?? "http://api:8000";
const logger = pino({ level: "silent" });
const hash = (texto) => createHash("sha256").update(texto).digest();
let sessao = carregarSessao();
let conexao;
let conta;
let qr;
let estado = "desconectado";
let falhas = 0;

function telefone(jid) {
  return /^(\d{8,15})(?::\d+)?@s\.whatsapp\.net$/.exec(jid ?? "")?.[1];
}

async function encaminhar(mensagem, numeroConta) {
  const { key, pushName } = mensagem;
  const numero = telefone(key.remoteJid) ?? telefone(key.remoteJidAlt);
  const conteudo = normalizeMessageContent(mensagem.message);
  const texto = conteudo?.conversation ?? conteudo?.extendedTextMessage?.text;
  if (key.fromMe || !numero || !key.id || !texto?.trim()) return;
  const corpo = JSON.stringify({ id: key.id, conta: numeroConta, telefone: numero, nome: (pushName ?? "").slice(0, 120), texto });
  for (const intervalo of [0, 1000, 3000, 10000]) {
    await esperar(intervalo);
    try {
      const resposta = await fetch(api + "/api/conecta/entrada", {
        method: "POST",
        headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
        body: corpo,
        signal: AbortSignal.timeout(10000),
      });
      if (resposta.ok) return;
      if (resposta.status < 500) break;
    } catch {
      // Tenta novamente com o mesmo identificador.
    }
  }
  console.error("Não foi possível encaminhar uma mensagem recebida.");
}

function conectar() {
  if (conexao) return;
  estado = "conectando";
  qr = undefined;
  const atual = makeWASocket({ auth: sessao.auth, logger, markOnlineOnConnect: false });
  conexao = atual;
  atual.ev.on("creds.update", sessao.salvar);
  let geracaoQr = 0;
  atual.ev.on("connection.update", async (evento) => {
    if (conexao !== atual) return;
    if (evento.qr) {
      const geracao = ++geracaoQr;
      qr = undefined;
      const imagem = await QRCode.toDataURL(evento.qr);
      if (conexao === atual && geracao === geracaoQr && estado !== "conectado") {
        qr = imagem;
        estado = "aguardando_qr";
      }
    }
    if (evento.connection === "open") {
      conta = telefone(atual.user?.id);
      qr = undefined;
      if (!conta || (sessao.dados.contaEsperada && conta !== sessao.dados.contaEsperada)) {
        estado = "conectando";
        try {
          await atual.logout();
        } catch {
          atual.end(undefined);
        } finally {
          conexao = undefined;
          sessao.apagar();
          sessao = carregarSessao();
          estado = "numero_diferente";
        }
        return;
      }
      sessao.dados.contaEsperada = conta;
      sessao.salvar();
      falhas = 0;
      estado = "conectado";
    }
    if (evento.connection === "close") {
      conexao = undefined;
      conta = qr = undefined;
      const motivo = evento.lastDisconnect?.error?.output?.statusCode;
      if ([DisconnectReason.loggedOut, DisconnectReason.connectionReplaced,
           DisconnectReason.badSession, DisconnectReason.forbidden].includes(motivo)) {
        sessao.apagar();
        sessao = carregarSessao();
        estado = "desconectado";
        return;
      }
      if (motivo === DisconnectReason.timedOut && !sessao.dados.creds.registered) {
        estado = "desconectado";
        return;
      }
      estado = "reconectando";
      const atraso = motivo === DisconnectReason.restartRequired ? 0 : Math.min(60000, 1000 * 2 ** falhas++);
      setTimeout(() => { if (estado === "reconectando") conectar(); }, atraso);
    }
  });
  let entradas = Promise.resolve();
  atual.ev.on("messages.upsert", ({ type, messages }) => {
    if (type !== "notify" || conexao !== atual || estado !== "conectado") return;
    const numeroConta = conta;
    entradas = entradas.then(async () => {
      for (const mensagem of messages) await encaminhar(mensagem, numeroConta);
    }).catch(() => console.error("Falha ao processar mensagens recebidas."));
  });
}

function responder(resposta, status, dados) {
  resposta.writeHead(status, { "Content-Type": "application/json", "Cache-Control": "no-store" });
  resposta.end(JSON.stringify(dados));
}

async function ler(requisicao) {
  let corpo = "";
  for await (const parte of requisicao) {
    corpo += parte;
    if (corpo.length > 262144) throw new Error("Corpo acima do limite");
  }
  return JSON.parse(corpo);
}

async function enviar(dados) {
  const { id, telefone: destino, texto, opcoes, digitando } = dados;
  const linhas = (opcoes ?? []).map(({ texto: rotulo }, i) => `${i + 1}. ${rotulo}`);
  const faltantes = linhas.filter((linha) => !texto.split("\n").includes(linha));
  const mensagem = [texto, ...faltantes].join("\n");
  const jid = `${destino}@s.whatsapp.net`;
  const atual = conexao;
  if (digitando) {
    try {
      await atual.sendPresenceUpdate("composing", jid);
      await esperar(800);
      await atual.sendPresenceUpdate("paused", jid);
    } catch {
      // Falha de presença não impede o envio do texto.
    }
  }
  if (atual !== conexao || estado !== "conectado") throw new Error("Número desconectado");
  await atual.sendMessage(jid, { text: mensagem }, {
    messageId: hash(`conecta:${dados.conta}:${id}`).toString("hex").slice(0, 32).toUpperCase(),
  });
}

createServer(async (requisicao, resposta) => {
  if (!token || !timingSafeEqual(hash(requisicao.headers.authorization ?? ""), hash("Bearer " + token))) {
    return responder(resposta, 401, { erro: "Credencial inválida" });
  }
  const estadoAtual = () => ({ estado, qr, conta });
  try {
    if (requisicao.method === "GET" && requisicao.url === "/estado") return responder(resposta, 200, estadoAtual());
    if (requisicao.method === "POST" && requisicao.url === "/parear") {
      const { conta: esperada } = await ler(requisicao);
      if (!conexao) {
        sessao.dados.contaEsperada = esperada;
        sessao.salvar();
        conectar();
      }
      return responder(resposta, 200, estadoAtual());
    }
    if (requisicao.method === "POST" && requisicao.url === "/enviar") {
      const dados = await ler(requisicao);
      if (estado !== "conectado" || dados.conta !== conta) {
        return responder(resposta, 503, { erro: "Número desconectado" });
      }
      try {
        await enviar(dados);
      } catch {
        if (estado !== "conectado") return responder(resposta, 503, { erro: "Número desconectado" });
        // 502: o WhatsApp recusou esta mensagem; a API marca como falha e segue para a próxima
        return responder(resposta, 502, { erro: "Falha ao enviar a mensagem" });
      }
      return responder(resposta, 200, { ok: true });
    }
    responder(resposta, 404, { erro: "Rota inexistente" });
  } catch {
    responder(resposta, 503, { erro: "Falha na operação do WhatsApp" });
  }
}).listen(3000);

if (token && sessao.dados.creds.registered) conectar();
