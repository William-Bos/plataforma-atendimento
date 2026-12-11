import { readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { BufferJSON, initAuthCreds, proto } from "@whiskeysockets/baileys";

const caminho = "/sessao/credenciais.json";

export function carregarSessao() {
  let dados;
  try {
    dados = JSON.parse(readFileSync(caminho, "utf8"), BufferJSON.reviver);
  } catch (erro) {
    if (erro.code !== "ENOENT") throw erro;
    dados = { creds: initAuthCreds(), chaves: {}, contaEsperada: null };
  }

  function salvar() {
    writeFileSync(caminho + ".tmp", JSON.stringify(dados, BufferJSON.replacer), { mode: 0o600 });
    renameSync(caminho + ".tmp", caminho);
  }

  return {
    dados,
    salvar,
    apagar: () => rmSync(caminho, { force: true }),
    auth: {
      creds: dados.creds,
      keys: {
        async get(tipo, ids) {
          return Object.fromEntries(ids.map((id) => {
            let chave = dados.chaves[tipo]?.[id];
            if (chave && tipo === "app-state-sync-key") {
              chave = proto.Message.AppStateSyncKeyData.fromObject(chave);
            }
            return [id, chave];
          }));
        },
        async set(alteracoes) {
          for (const [tipo, itens] of Object.entries(alteracoes)) {
            const chaves = dados.chaves[tipo] ??= {};
            for (const [id, valor] of Object.entries(itens)) {
              if (valor) chaves[id] = valor;
              else delete chaves[id];
            }
          }
          salvar();
        },
      },
    },
  };
}
