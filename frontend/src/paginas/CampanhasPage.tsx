import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Navigate } from "react-router-dom";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";

const ROTA = "/campanhas";
type Canal = { id: number; nome: string; tipo: "OFICIAL" | "CONECTA" };
type Modelo = { nome: string; idioma: string; texto: string };
type Previa = { importados: number; aptosAgora: number; invalidos: number; semConsentimento: number; duplicados: number; amostra: { nome: string; telefoneFinal: string }[] };
type Campanha = { id: number; titulo: string; canal: string; estado: string; total: number; enviadas: number; falhas: number; ignoradas: number };
const ESTADOS: Record<string, string> = { rascunho: "Rascunho", ativa: "Ativa", pausada: "Pausada", cancelada: "Cancelada", concluida: "Concluída" };

export default function CampanhasPage() {
  const { usuario } = useSessao();
  const gestor = usuario?.perfil === "GESTOR";
  const cliente = useQueryClient();
  const [csv, setCsv] = useState("");
  const [erroArquivo, setErroArquivo] = useState("");
  const [canalId, setCanalId] = useState<number | null>(null);
  const [modeloId, setModeloId] = useState(-1);
  const [confirmada, confirmar] = useState(false);
  const { data: canais = [], error: erroCanais } = useQuery({
    queryKey: ["campanhas-canais"], queryFn: () => api<Canal[]>(ROTA + "/canais"), enabled: gestor,
  });
  const canal = canais.find((item) => item.id === canalId);
  const { data: modelos = [], error: erroModelos } = useQuery({
    queryKey: ["campanhas-modelos", canalId],
    queryFn: () => api<Modelo[]>(`${ROTA}/canais/${canalId}/modelos`), enabled: canal?.tipo === "OFICIAL",
  });
  const { data: campanhas, error: erroCampanhas } = useQuery({
    queryKey: ["campanhas"], queryFn: () => api<Campanha[]>(ROTA), enabled: gestor, refetchInterval: 5000,
  });
  const previa = useMutation({
    mutationFn: (conteudo: string) => api<Previa>(ROTA + "/previa", { corpo: { csv: conteudo } }),
  });
  const salvar = useMutation({
    mutationFn: (corpo: object) => api(ROTA, { corpo }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["campanhas"] }),
  });
  const agir = useMutation({
    mutationFn: ({ id, acao }: { id: number; acao: "iniciar" | "pausar" | "cancelar" }) =>
      api(`${ROTA}/${id}/acao`, { corpo: { acao } }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["campanhas"] }),
  });
  if (!gestor) return <Navigate to="/" replace />;

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6 sm:p-8">
      <h1 className="text-2xl font-semibold">Campanhas</h1>
      <form className="space-y-4 rounded-xl border border-stone-200 bg-white p-5" onSubmit={(evento) => {
        evento.preventDefault();
        if (!canal || !previa.data || !confirmada) return;
        const formulario = evento.currentTarget;
        const campos = new FormData(formulario);
        const modelo = modelos[modeloId];
        salvar.mutate({
          titulo: String(campos.get("titulo")), canalId: canal.id, intervalo: Number(campos.get("intervalo")),
          texto: String(campos.get("texto") ?? ""), csv, modeloNome: modelo?.nome, modeloIdioma: modelo?.idioma,
        }, { onSuccess: () => { formulario.reset(); setCsv(""); confirmar(false); previa.reset(); } });
      }}>
        <h2 className="font-medium">Nova campanha</h2>
        <div className="grid gap-3 md:grid-cols-[1fr_1fr_10rem]">
          <label><span className="rotulo">Título</span><input className="campo" name="titulo" required maxLength={100} /></label>
          <label>
            <span className="rotulo">Canal de WhatsApp</span>
            <select className="campo" value={canalId ?? ""} required onChange={(evento) => { setCanalId(Number(evento.target.value) || null); setModeloId(-1); }}>
              <option value="">Selecione</option>
              {canais.map((item) => <option key={item.id} value={item.id}>{item.nome}</option>)}
            </select>
          </label>
          <label><span className="rotulo">Intervalo (segundos)</span><input className="campo" name="intervalo" type="number" min={5} max={3600} required defaultValue={30} /></label>
        </div>
        {canal?.tipo === "CONECTA" && (
          <label className="block"><span className="rotulo">Mensagem</span><textarea className="campo" name="texto" maxLength={1800} required rows={4} placeholder="Use {{nome}} para personalizar a saudação." /></label>
        )}
        {canal?.tipo === "OFICIAL" && (
          <>
            <label className="block">
              <span className="rotulo">Modelo aprovado pela Meta, sem parâmetros</span>
              <select className="campo" value={modeloId < 0 ? "" : modeloId} required onChange={(evento) => setModeloId(evento.target.value === "" ? -1 : Number(evento.target.value))}>
                <option value="">Selecione</option>
                {modelos.map((modelo, i) => <option key={modelo.nome + modelo.idioma} value={i}>{modelo.nome} ({modelo.idioma})</option>)}
              </select>
            </label>
            {modelos[modeloId] && <p className="whitespace-pre-wrap rounded-lg bg-stone-50 p-3 text-sm">{modelos[modeloId].texto}</p>}
          </>
        )}
        <label className="block">
          <span className="rotulo">Planilha CSV em UTF-8</span>
          <input type="file" accept=".csv,text/csv" onChange={async (evento) => {
            const arquivo = evento.currentTarget.files?.[0];
            confirmar(false);
            previa.reset();
            setCsv("");
            setErroArquivo("");
            if (!arquivo) return;
            try {
              if (!arquivo.name.toLowerCase().endsWith(".csv") || arquivo.size > 180000) throw new Error();
              setCsv(new TextDecoder("utf-8", { fatal: true }).decode(await arquivo.arrayBuffer()));
            } catch {
              setErroArquivo("Escolha um CSV em UTF-8 de até 180 KB.");
            }
          }} />
        </label>
        <p className="text-sm text-stone-600">Colunas: telefone, nome, consentimento, origem. Inclua o DDI e use “sim” apenas para contatos que autorizaram campanhas.</p>
        <button type="button" className="botao-leve" disabled={!csv || previa.isPending} onClick={() => { confirmar(false); previa.mutate(csv); }}>Conferir destinatários</button>
        {previa.data && (
          <div className="space-y-2 rounded-lg bg-stone-50 p-3 text-sm">
            <p>{previa.data.aptosAgora} aptos agora, de {previa.data.importados} importados com consentimento.</p>
            <p>{previa.data.invalidos} inválidos · {previa.data.semConsentimento} sem consentimento · {previa.data.duplicados} duplicados</p>
            {previa.data.amostra.length > 0 && <p>Amostra: {previa.data.amostra.map((item) => `${item.nome || "Contato"} (final ${item.telefoneFinal})`).join(", ")}.</p>}
            <label className="flex items-center gap-2"><input type="checkbox" checked={confirmada} onChange={(evento) => confirmar(evento.target.checked)} /> Revisei o consentimento e a lista</label>
          </div>
        )}
        <button className="botao" disabled={!previa.data?.importados || !confirmada || salvar.isPending}>Salvar rascunho</button>
        {salvar.isSuccess && <p className="text-sm text-emerald-700" role="status">Rascunho salvo.</p>}
        {(erroCanais || erroModelos || previa.error || salvar.error || erroArquivo) && (
          <p className="text-sm text-red-600" role="alert">{(erroCanais || erroModelos || previa.error || salvar.error)?.message || erroArquivo}</p>
        )}
      </form>
      <section className="space-y-3">
        <h2 className="font-medium">Campanhas salvas</h2>
        {(erroCampanhas || agir.error) && <p className="text-sm text-red-600" role="alert">{(erroCampanhas || agir.error)?.message}</p>}
        {campanhas?.length === 0 && <p className="text-sm text-stone-500">Nenhuma campanha salva.</p>}
        {campanhas?.map((item) => (
          <article key={item.id} className="space-y-2 rounded-xl border border-stone-200 bg-white p-4">
            <h3 className="font-medium">{item.titulo}</h3>
            <p className="text-sm text-stone-600">{item.canal} · {ESTADOS[item.estado]}</p>
            <p className="text-sm text-stone-600">{item.total} destinatários · {item.enviadas} enviadas · {item.falhas} sem confirmação ou com falha · {item.ignoradas} ignoradas</p>
            <div className="flex gap-2">
              {["rascunho", "pausada"].includes(item.estado) && <button className="botao" disabled={agir.isPending} onClick={() => {
                if (window.confirm("Iniciar o envio da campanha aos contatos autorizados?")) agir.mutate({ id: item.id, acao: "iniciar" });
              }}>{item.estado === "pausada" ? "Retomar" : "Iniciar"}</button>}
              {item.estado === "ativa" && <button className="botao-leve" disabled={agir.isPending} onClick={() => agir.mutate({ id: item.id, acao: "pausar" })}>Pausar</button>}
              {!["cancelada", "concluida"].includes(item.estado) && <button className="botao-leve" disabled={agir.isPending} onClick={() => {
                if (window.confirm("Cancelar os envios que ainda não começaram?")) agir.mutate({ id: item.id, acao: "cancelar" });
              }}>Cancelar</button>}
            </div>
          </article>
        ))}
      </section>
    </div>
  );
}
