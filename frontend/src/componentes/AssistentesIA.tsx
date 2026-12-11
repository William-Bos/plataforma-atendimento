import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Confirmado from "./Confirmado";
import Esqueleto from "./Esqueleto";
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
  reservaId: number | null;
};
type DadosAssistente = Omit<Assistente, "id" | "temChave"> & { chave?: string | null };
type Resposta = { texto: string; tokensEntrada: number | null; tokensSaida: number | null; orientacoes: string[]; fontes: string[] };
type Orientacao = { palavras: string[]; instrucao: string };
type VersoesOrientacoes = { rascunho: Orientacao[]; publicadas: Orientacao[] };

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
      {isPending && <Esqueleto rotulo="Carregando assistentes" />}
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
          <Editor key={assistente?.id ?? "novo"} assistente={assistente} assistentes={assistentes} aoSalvar={atualizar} />
          {assistente && <OrientacoesAssistente key={assistente.id} id={assistente.id} />}
          {assistente && <TesteAssistente key={assistente.id} assistente={assistente} />}
        </>
      )}
      <DesempenhoIA />
    </section>
  );
}

function Editor({ assistente, assistentes, aoSalvar }: {
  assistente?: Assistente; assistentes: Assistente[]; aoSalvar: (id: number | null) => Promise<void>;
}) {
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
      reservaId: Number(campos.get("reserva")) || null,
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
        <span className="rotulo">Assistente de reserva</span>
        <select name="reserva" className="campo" defaultValue={assistente?.reservaId ?? ""}>
          <option value="">Sem reserva</option>
          {assistentes.filter((item) => item.id !== assistente?.id).map((item) => <option value={item.id} key={item.id}>{item.nome}</option>)}
        </select>
      </label>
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
        {salvar.isSuccess && <Confirmado texto="Salvo." />}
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

type Medicao = {
  modelo: string | null; provedor: string | null; reserva: boolean | null; duracaoMs: number | null;
  tokensEntrada: number | null; tokensSaida: number | null; falha: boolean | null;
};

function DesempenhoIA() {
  const [aberto, setAberto] = useState(false);
  const { data, error } = useQuery({
    queryKey: ["desempenho-ia"],
    queryFn: () => api<Medicao[]>(ROTA + "/desempenho"),
    enabled: aberto,
  });
  return (
    <details className="border-t border-stone-200 pt-3" onToggle={(evento) => setAberto(evento.currentTarget.open)}>
      <summary className="cursor-pointer text-sm font-medium">Desempenho recente</summary>
      {error && <p className="mt-2 text-sm text-red-600" role="alert">{error.message}</p>}
      {data?.length === 0 && <p className="mt-2 text-sm text-stone-500">Nenhuma execução registrada.</p>}
      {data && data.length > 0 && (
        <div className="overflow-x-auto">
          <table className="mt-2 w-full text-left text-sm">
            <thead><tr><th>Modelo</th><th>Tempo</th><th>Tokens</th><th>Resultado</th></tr></thead>
            <tbody>
              {data.map((item, indice) => (
                <tr className="border-t border-stone-200" key={indice}>
                  <td className="py-2">{item.modelo || "Memória aprovada"}</td>
                  <td>{item.duracaoMs === null ? "—" : `${(item.duracaoMs / 1000).toFixed(1)} s`}</td>
                  <td>{item.tokensEntrada === null || item.tokensSaida === null ? "—" : item.tokensEntrada + item.tokensSaida}</td>
                  <td>{item.falha ? "Falha" : item.reserva ? "Reserva usada" : "Concluído"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </details>
  );
}

function OrientacoesAssistente({ id }: { id: number }) {
  const caminho = `${ROTA}/${id}/orientacoes`;
  const { data, error } = useQuery({
    queryKey: ["orientacoes-ia", id],
    queryFn: () => api<VersoesOrientacoes>(caminho),
  });
  if (error) return <p role="alert" className="text-sm text-red-600">{error.message}</p>;
  if (!data) return null;
  return <EditorOrientacoes id={id} versoes={data} />;
}

function EditorOrientacoes({ id, versoes }: { id: number; versoes: VersoesOrientacoes }) {
  const cliente = useQueryClient();
  const caminho = `${ROTA}/${id}/orientacoes`;
  const paraCampos = (lista: Orientacao[]) => lista.map((regra) => ({
    palavras: regra.palavras.join(", "), instrucao: regra.instrucao,
  }));
  const [regras, setRegras] = useState(() => paraCampos(versoes.rascunho));
  const alterado = JSON.stringify(regras) !== JSON.stringify(paraCampos(versoes.rascunho));
  const salvar = useMutation({
    mutationFn: () => api<VersoesOrientacoes>(caminho, { metodo: "PUT", corpo: {
      orientacoes: regras.map(({ palavras, instrucao }) => ({
        palavras: palavras.split(",").map((palavra) => palavra.trim()).filter(Boolean), instrucao,
      })),
    } }),
    onSuccess: (dados) => {
      setRegras(paraCampos(dados.rascunho));
      cliente.setQueryData(["orientacoes-ia", id], dados);
    },
  });
  const publicar = useMutation({
    mutationFn: () => api<VersoesOrientacoes>(caminho + "/publicar", { metodo: "POST" }),
    onSuccess: (dados) => cliente.setQueryData(["orientacoes-ia", id], dados),
  });
  function alterar(indice: number, dados: Partial<(typeof regras)[number]>) {
    setRegras((atuais) => atuais.map((regra, i) => i === indice ? { ...regra, ...dados } : regra));
  }
  return (
    <form className="space-y-3 border-t border-stone-200 pt-4" onSubmit={(evento) => { evento.preventDefault(); salvar.mutate(); }}>
      <h3 className="font-medium">Orientações com gatilho</h3>
      <p className="text-sm text-stone-500" role="status">Orientações publicadas: {versoes.publicadas.length}</p>
      {regras.map(({ palavras, instrucao }, i) => (
        <div key={i} className="space-y-2 rounded-lg border border-stone-200 p-3">
          <label className="block">
            <span className="rotulo">Palavras que ativam a orientação</span>
            <input className="campo" value={palavras} placeholder="Separe por vírgulas. Vazio vale para qualquer pergunta." onChange={(evento) => alterar(i, { palavras: evento.target.value })} />
          </label>
          <label className="block">
            <span className="rotulo">Instrução</span>
            <textarea className="campo" rows={2} maxLength={2000} required value={instrucao} onChange={(evento) => alterar(i, { instrucao: evento.target.value })} />
          </label>
          <button type="button" className="text-sm text-red-700" onClick={() => setRegras(regras.filter((_, indice) => indice !== i))}>Remover orientação</button>
        </div>
      ))}
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className="botao-leve" disabled={regras.length >= 20} onClick={() => setRegras([...regras, { palavras: "", instrucao: "" }])}>Adicionar orientação</button>
        <button className="botao-leve" disabled={!alterado || salvar.isPending}>Salvar rascunho</button>
        <button type="button" className="botao" disabled={alterado || publicar.isPending || JSON.stringify(versoes.rascunho) === JSON.stringify(versoes.publicadas)} onClick={() => publicar.mutate()}>Publicar orientações</button>
      </div>
      {(salvar.error || publicar.error) && <p role="alert" className="text-sm text-red-600">{(salvar.error || publicar.error)?.message}</p>}
    </form>
  );
}

function TesteAssistente({ assistente }: { assistente: Assistente }) {
  const testar = useMutation({
    mutationFn: (corpo: { pergunta: string; rascunho: boolean }) =>
      api<Resposta>(`${ROTA}/${assistente.id}/testar`, { corpo }),
  });
  return (
    <form className="space-y-3 border-t border-stone-200 pt-4" onSubmit={(evento) => {
      evento.preventDefault();
      const dados = new FormData(evento.currentTarget);
      testar.mutate({ pergunta: String(dados.get("pergunta")), rascunho: dados.has("rascunho") });
    }}>
      <label className="block">
        <span className="rotulo">Testar com as configurações salvas</span>
        <textarea name="pergunta" className="campo" rows={2} required maxLength={6000} placeholder="Escreva uma pergunta de teste" />
      </label>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" name="rascunho" /> Usar rascunho salvo das orientações</label>
      <button className="botao-leve" disabled={testar.isPending}>{testar.isPending ? "Aguardando resposta…" : "Testar assistente"}</button>
      {testar.error && <p className="text-sm text-red-600" role="alert">{testar.error.message}</p>}
      {testar.data && (
        <div className="space-y-2 rounded-lg bg-stone-50 p-3 text-sm" role="status">
          <p className="whitespace-pre-wrap">{testar.data.texto}</p>
          {testar.data.fontes.length > 0 && <p>Fontes: {testar.data.fontes.join(", ")}.</p>}
          {testar.data.orientacoes.length > 0 && <p>Orientações aplicadas: {testar.data.orientacoes.length}.</p>}
          {testar.data.tokensEntrada !== null && testar.data.tokensSaida !== null && (
            <p className="text-stone-500">Tokens: {testar.data.tokensEntrada} de entrada e {testar.data.tokensSaida} de saída.</p>
          )}
        </div>
      )}
    </form>
  );
}
