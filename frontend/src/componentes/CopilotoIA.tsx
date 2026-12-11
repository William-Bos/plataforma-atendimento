import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../lib/api";

type Acao = "resumir" | "rascunhar";
type Sugestao = { texto: string; modelo: string; duracaoMs: number };

export default function CopilotoIA({
  conversaId, podeRascunhar, usarRascunho,
}: { conversaId: number; podeRascunhar: boolean; usarRascunho: (texto: string) => void }) {
  const caminho = `/conversas/${conversaId}/copiloto`;
  const [assistente, setAssistente] = useState<number | null>(null);
  const { data, error } = useQuery({
    queryKey: ["copiloto-assistentes", conversaId],
    queryFn: () => api<{ id: number; nome: string }[]>(caminho + "/assistentes"),
  });
  const gerar = useMutation({
    mutationFn: ({ acao, assistenteId }: { acao: Acao; assistenteId: number }) =>
      api<Sugestao>(caminho, { corpo: { acao, assistenteId } }),
  });
  if (error) return <p className="text-sm text-red-600" role="alert">{error.message}</p>;
  if (!data?.length) return null;
  const selecionado = data.find((item) => item.id === assistente)?.id ?? data[0].id;
  const sugestao = gerar.data;
  return (
    <details className="border-b border-stone-200 bg-white px-5 py-2 text-sm">
      <summary className="cursor-pointer font-medium">Copiloto de IA</summary>
      <div className="max-w-xl space-y-3 pt-3">
        <label className="block">
          <span className="rotulo">Assistente</span>
          <select className="campo" value={selecionado} onChange={(evento) => setAssistente(Number(evento.target.value))}>
            {data.map((item) => <option key={item.id} value={item.id}>{item.nome}</option>)}
          </select>
        </label>
        <div className="flex flex-wrap gap-2">
          <button className="botao-leve" disabled={gerar.isPending} onClick={() => gerar.mutate({ acao: "resumir", assistenteId: selecionado })}>Resumir conversa</button>
          {podeRascunhar && <button className="botao-leve" disabled={gerar.isPending} onClick={() => gerar.mutate({ acao: "rascunhar", assistenteId: selecionado })}>Gerar rascunho</button>}
        </div>
        {gerar.isPending && <p className="text-stone-600" role="status">Aguardando o assistente…</p>}
        {gerar.error && <p className="text-red-600" role="alert">{gerar.error.message}</p>}
        {sugestao && (
          <div className="space-y-2 rounded-lg bg-stone-50 p-3" role="status">
            <p className="whitespace-pre-wrap">{sugestao.texto}</p>
            <p className="text-xs text-stone-500">{sugestao.modelo} · {(sugestao.duracaoMs / 1000).toFixed(1)} s</p>
            {podeRascunhar && gerar.variables?.acao === "rascunhar" && (
              <button className="botao-leve" onClick={() => usarRascunho(sugestao.texto)}>Inserir no campo de resposta</button>
            )}
          </div>
        )}
      </div>
    </details>
  );
}
