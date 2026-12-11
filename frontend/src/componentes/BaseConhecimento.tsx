import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Confirmado from "./Confirmado";
import Esqueleto from "./Esqueleto";
import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import Modal from "./Modal";

const ROTA = "/conhecimento";
const TIPOS = { faq: "Pergunta frequente", documento: "Documento de texto", site: "Página de site" };
type Tipo = keyof typeof TIPOS;
type Fonte = { id: number; titulo: string; tipo: Tipo; referencia: string | null };
type FonteDetalhe = Fonte & { conteudo: string };
type Trecho = { fonte: Fonte; texto: string };

export default function BaseConhecimento() {
  const cliente = useQueryClient();
  const [id, setId] = useState<number | null>(null);
  const { data: fontes = [], error: erroFontes } = useQuery({
    queryKey: ["conhecimento"],
    queryFn: () => api<Fonte[]>(ROTA),
  });
  const detalhe = useQuery({
    queryKey: ["fonte-conhecimento", id],
    queryFn: () => api<FonteDetalhe>(`${ROTA}/${id}`),
    enabled: id !== null,
  });
  const busca = useMutation({
    mutationFn: (pergunta: string) => api<Trecho[]>(`${ROTA}/buscar?pergunta=${encodeURIComponent(pergunta)}`),
  });
  async function atualizar(novoId: number | null) {
    await cliente.invalidateQueries({ queryKey: ["conhecimento"] });
    await cliente.invalidateQueries({ queryKey: ["fonte-conhecimento"] });
    busca.reset();
    setId(novoId);
  }
  return (
    <section className="space-y-4 rounded-xl border border-stone-200 bg-white p-6">
      <h2 className="font-semibold">Base de conhecimento</h2>
      <label className="block">
        <span className="rotulo">Fonte</span>
        <select className="campo" value={id ?? ""} onChange={(evento) => setId(Number(evento.target.value) || null)}>
          <option value="">Nova fonte</option>
          {fontes.map((fonte) => <option key={fonte.id} value={fonte.id}>{fonte.titulo}</option>)}
        </select>
      </label>
      {(erroFontes || detalhe.error) && <p className="text-sm text-red-600" role="alert">{(erroFontes || detalhe.error)?.message}</p>}
      {id && detalhe.isPending && <Esqueleto rotulo="Carregando fonte" />}
      {(id === null || detalhe.data) && <EditorFonte key={id ?? "nova"} fonte={detalhe.data} aoSalvar={atualizar} />}
      <form className="space-y-3 border-t border-stone-200 pt-4" onSubmit={(evento) => {
        evento.preventDefault();
        busca.mutate(String(new FormData(evento.currentTarget).get("pergunta")));
      }}>
        <label className="block">
          <span className="rotulo">Buscar na base</span>
          <input name="pergunta" className="campo" required maxLength={400} placeholder="Ex.: prazo de entrega" />
        </label>
        <button className="botao-leve" disabled={busca.isPending}>{busca.isPending ? "Buscando…" : "Buscar"}</button>
        {busca.error && <p className="text-sm text-red-600" role="alert">{busca.error.message}</p>}
        {busca.data?.length === 0 && <p className="text-sm text-stone-500" role="status">Nenhuma fonte encontrada.</p>}
        {busca.data && busca.data.length > 0 && (
          <ul className="space-y-2" aria-label="Resultados da busca">
            {busca.data.map(({ fonte, texto }) => (
              <li className="space-y-1 rounded-lg bg-stone-50 p-3 text-sm" key={fonte.id}>
                <button type="button" className="font-medium text-marca" onClick={() => setId(fonte.id)}>{fonte.titulo}</button>
                {fonte.referencia && <p className="break-all text-xs text-stone-500">{fonte.referencia}</p>}
                <p className="whitespace-pre-wrap">{texto.split("\n\n").slice(1).join("\n\n")}</p>
              </li>
            ))}
          </ul>
        )}
      </form>
    </section>
  );
}

function EditorFonte({ fonte, aoSalvar }: { fonte?: FonteDetalhe; aoSalvar: (id: number | null) => Promise<void> }) {
  const [tipo, setTipo] = useState(fonte?.tipo ?? "faq");
  const [conteudo, setConteudo] = useState(fonte?.conteudo ?? "");
  const [arquivo, setArquivo] = useState("");
  const [erroArquivo, setErroArquivo] = useState("");
  const [confirmar, setConfirmar] = useState(false);
  const caminho = fonte ? `${ROTA}/${fonte.id}` : ROTA;
  const salvar = useMutation({
    mutationFn: (corpo: { tipo: Tipo; titulo: string; referencia: string | null; conteudo: string }) =>
      api<Fonte>(caminho, { metodo: fonte ? "PUT" : "POST", corpo }),
    onSuccess: (salva) => aoSalvar(salva.id),
  });
  const remover = useMutation({
    mutationFn: () => api(caminho, { metodo: "DELETE" }),
    onSuccess: () => aoSalvar(null),
  });
  function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const dados = new FormData(evento.currentTarget);
    salvar.mutate({
      tipo, titulo: String(dados.get("titulo")),
      referencia: tipo === "site" ? String(dados.get("url")) : tipo === "documento" ? (arquivo || fonte?.referencia || null) : null,
      conteudo: tipo === "site" ? "" : conteudo,
    });
  }
  async function lerArquivo(selecionado?: File) {
    if (!selecionado) return;
    try {
      if (!/\.(txt|md)$/i.test(selecionado.name) || selecionado.size > 240000) throw new Error();
      const texto = new TextDecoder("utf-8", { fatal: true }).decode(await selecionado.arrayBuffer());
      if (texto.length > 60000) throw new Error();
      setConteudo(texto);
      setArquivo(selecionado.name);
      setErroArquivo("");
    } catch {
      setErroArquivo("Escolha um arquivo TXT ou Markdown em UTF-8, com até 60 mil caracteres.");
    }
  }
  return (
    <>
      <form className="space-y-3" onSubmit={enviar}>
        <div className="grid gap-3 sm:grid-cols-2">
          <label><span className="rotulo">{tipo === "faq" ? "Pergunta" : "Título"}</span><input name="titulo" className="campo" maxLength={160} required defaultValue={fonte?.titulo} /></label>
          <label>
            <span className="rotulo">Tipo</span>
            <select className="campo" value={tipo} onChange={(evento) => setTipo(evento.target.value as Tipo)}>
              {Object.entries(TIPOS).map(([valor, nome]) => <option value={valor} key={valor}>{nome}</option>)}
            </select>
          </label>
        </div>
        {tipo === "documento" && (
          <label className="block">
            <span className="rotulo">Carregar TXT ou Markdown</span>
            <input type="file" accept=".txt,.md" onChange={(evento) => void lerArquivo(evento.currentTarget.files?.[0])} />
          </label>
        )}
        {tipo === "site" ? (
          <label className="block"><span className="rotulo">Endereço da página</span><input name="url" className="campo" type="url" required maxLength={1000} defaultValue={fonte?.tipo === "site" ? fonte.referencia ?? "" : ""} /></label>
        ) : (
          <label className="block">
            <span className="rotulo">{tipo === "faq" ? "Resposta" : "Conteúdo do documento"}</span>
            <textarea className="campo" required rows={4} maxLength={60000} value={conteudo} onChange={(evento) => setConteudo(evento.target.value)} />
          </label>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <button className="botao" disabled={salvar.isPending}>{tipo === "site" ? "Importar página" : "Salvar fonte"}</button>
          {fonte && <button type="button" className="botao-leve" onClick={() => setConfirmar(true)}>Remover</button>}
          {salvar.isSuccess && <Confirmado texto="Fonte salva." />}
        </div>
        {(salvar.error || erroArquivo) && <p role="alert" className="text-sm text-red-600">{salvar.error?.message || erroArquivo}</p>}
      </form>
      {confirmar && (
        <Modal titulo="Remover fonte" aoFechar={() => setConfirmar(false)}>
          <p className="text-sm">Remover {fonte?.titulo} e seus trechos da busca?</p>
          <button className="botao mt-3" type="button" disabled={remover.isPending} onClick={() => remover.mutate()}>Remover fonte</button>
          {remover.error && <p role="alert" className="mt-2 text-sm text-red-600">{remover.error.message}</p>}
        </Modal>
      )}
    </>
  );
}
