import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import Modal from "./Modal";

const ROTA = "/assistentes-ia";
const PROVEDORES = {
  groq: "Groq",
  openai_compativel: "OpenAI compatível",
  ollama: "Ollama",
};
type Provedor = keyof typeof PROVEDORES;
type Assistente = {
  id: number;
  nome: string;
  provedor: Provedor;
  modelo: string;
  prompt: string;
  tom: string;
  temChave: boolean;
};
type DadosAssistente = Omit<Assistente, "id" | "temChave"> & { chave?: string | null };
type Resposta = { texto: string; tokensEntrada: number | null; tokensSaida: number | null };

export default function AssistentesIA() {
  const cliente = useQueryClient();
  const [id, selecionar] = useState<number | null>(null);
  const { data: assistentes = [], isPending, error } = useQuery({
    queryKey: ["assistentes-ia"],
    queryFn: () => api<Assistente[]>(ROTA),
  });
  const assistente = assistentes.find((item) => item.id === id);

  async function atualizar(novoId: number | null) {
    await cliente.invalidateQueries({ queryKey: ["assistentes-ia"] });
    selecionar(novoId);
  }

  return (
    <section className="space-y-4 rounded-xl border border-stone-200 bg-white p-6">
      <h2 className="font-semibold">Assistentes de IA</h2>
      {isPending && <p className="text-sm text-stone-500" role="status">Carregando assistentes…</p>}
      {error && <p className="text-sm text-red-600" role="alert">{error.message}</p>}
      {!isPending && !error && (
        <>
          <label className="block">
            <span className="rotulo">Assistente</span>
            <select className="campo" value={assistente?.id ?? ""} onChange={(evento) => selecionar(Number(evento.target.value) || null)}>
              <option value="">Novo assistente</option>
              {assistentes.map((item) => <option key={item.id} value={item.id}>{item.nome}</option>)}
            </select>
          </label>
          <Editor key={assistente?.id ?? "novo"} assistente={assistente} aoSalvar={atualizar} />
          {assistente && <TesteAssistente key={assistente.id} assistente={assistente} />}
        </>
      )}
    </section>
  );
}

function Editor({ assistente, aoSalvar }: { assistente?: Assistente; aoSalvar: (id: number | null) => Promise<void> }) {
  const [provedor, setProvedor] = useState(assistente?.provedor ?? "groq");
  const [confirmar, setConfirmar] = useState(false);
  const caminho = assistente ? `${ROTA}/${assistente.id}` : ROTA;
  const salvar = useMutation({
    mutationFn: (corpo: DadosAssistente) => api<Assistente>(caminho, { metodo: assistente ? "PUT" : "POST", corpo }),
    onSuccess: (salvo) => aoSalvar(salvo.id),
  });
  const remover = useMutation({
    mutationFn: () => api(caminho, { metodo: "DELETE" }),
    onSuccess: () => aoSalvar(null),
  });
  const temChave = assistente?.provedor === provedor && assistente.temChave;

  function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const campos = new FormData(formulario);
    const chave = String(campos.get("chave") ?? "").trim();
    salvar.mutate({
      nome: String(campos.get("nome")),
      provedor,
      modelo: String(campos.get("modelo")),
      tom: String(campos.get("tom")),
      prompt: String(campos.get("prompt")),
      ...(chave ? { chave } : campos.has("removerChave") ? { chave: null } : {}),
    }, {
      onSuccess: () => {
        const entrada = formulario.elements.namedItem("chave");
        if (entrada instanceof HTMLInputElement) entrada.value = "";
        const limpar = formulario.elements.namedItem("removerChave");
        if (limpar instanceof HTMLInputElement) limpar.checked = false;
      },
    });
  }

  return (
    <form className="space-y-4" onSubmit={enviar}>
      <div className="grid gap-4 sm:grid-cols-2">
        <label><span className="rotulo">Nome</span><input className="campo" name="nome" required maxLength={100} defaultValue={assistente?.nome} /></label>
        <label>
          <span className="rotulo">Provedor</span>
          <select className="campo" value={provedor} onChange={(evento) => setProvedor(evento.target.value as Provedor)}>
            {Object.entries(PROVEDORES).map(([valor, nome]) => <option key={valor} value={valor}>{nome}</option>)}
          </select>
        </label>
        <label><span className="rotulo">Modelo</span><input className="campo" name="modelo" required maxLength={150} defaultValue={assistente?.modelo} /></label>
        <label><span className="rotulo">Tom de voz</span><input className="campo" name="tom" required maxLength={160} defaultValue={assistente?.tom} /></label>
      </div>
      <label className="block">
        <span className="rotulo">Instruções do assistente</span>
        <textarea className="campo" name="prompt" required rows={4} maxLength={12000} defaultValue={assistente?.prompt} />
      </label>
      <label className="block">
        <span className="rotulo">Chave do provedor</span>
        <input type="password" autoComplete="new-password" className="campo" name="chave" maxLength={2048} placeholder={temChave ? "Chave salva" : provedor === "ollama" ? "Opcional" : undefined} />
      </label>
      {temChave && <label className="flex items-center gap-2 text-sm"><input type="checkbox" name="removerChave" /> Remover chave salva</label>}
      <div className="flex flex-wrap items-center gap-3">
        <button className="botao" disabled={salvar.isPending}>Salvar assistente</button>
        {assistente && <button type="button" className="botao-leve" onClick={() => setConfirmar(true)}>Remover</button>}
        {salvar.isSuccess && <span className="text-sm text-emerald-700" role="status">Salvo.</span>}
        {salvar.error && <span className="text-sm text-red-600" role="alert">{salvar.error.message}</span>}
      </div>
      {confirmar && (
        <Modal titulo="Remover assistente" aoFechar={() => setConfirmar(false)}>
          <p className="text-sm">Remover {assistente?.nome} e a credencial salva?</p>
          <div className="mt-4 flex gap-3">
            <button type="button" className="botao-leve" onClick={() => setConfirmar(false)}>Cancelar</button>
            <button type="button" className="botao" onClick={() => remover.mutate()} disabled={remover.isPending}>Remover assistente</button>
          </div>
          {remover.error && <p className="mt-2 text-sm text-red-600" role="alert">{remover.error.message}</p>}
        </Modal>
      )}
    </form>
  );
}

function TesteAssistente({ assistente }: { assistente: Assistente }) {
  const testar = useMutation({
    mutationFn: (pergunta: string) => api<Resposta>(`${ROTA}/${assistente.id}/testar`, { corpo: { pergunta } }),
  });
  return (
    <form className="space-y-3 border-t border-stone-200 pt-4" onSubmit={(evento) => {
      evento.preventDefault();
      testar.mutate(String(new FormData(evento.currentTarget).get("pergunta")));
    }}>
      <label className="block">
        <span className="rotulo">Testar com as configurações salvas</span>
        <textarea name="pergunta" className="campo" rows={2} required maxLength={6000} placeholder="Escreva uma pergunta de teste" />
      </label>
      <button className="botao-leve" disabled={testar.isPending}>{testar.isPending ? "Aguardando resposta…" : "Testar assistente"}</button>
      {testar.error && <p className="text-sm text-red-600" role="alert">{testar.error.message}</p>}
      {testar.data && (
        <div className="space-y-2 rounded-lg bg-stone-50 p-3 text-sm" role="status">
          <p className="whitespace-pre-wrap">{testar.data.texto}</p>
          {testar.data.tokensEntrada !== null && testar.data.tokensSaida !== null && (
            <p className="text-stone-500">Tokens: {testar.data.tokensEntrada} de entrada e {testar.data.tokensSaida} de saída.</p>
          )}
        </div>
      )}
    </form>
  );
}
