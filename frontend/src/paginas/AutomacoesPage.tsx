import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import Modal from "../componentes/Modal";
import { api } from "../lib/api";
import type { FluxoCompleto, FluxoResumo } from "../lib/fluxo";
import { useSessao } from "../lib/sessao";

export function descreverGatilho(f: Pick<FluxoResumo, "gatilho">): string {
  const g = f.gatilho;
  if (g.tipo === "palavra_chave") return g.palavras.length ? `Quando falar: ${g.palavras.join(", ")}` : "Sem palavra-chave";
  if (g.tipo === "primeira_mensagem") return "Na primeira mensagem do cliente";
  if (g.tipo === "fora_horario") return "Quando chamar fora do horário";
  return "A qualquer mensagem";
}

export function descreverPublico(f: Pick<FluxoResumo, "publico">): string {
  const { numeros, etiquetas } = f.publico;
  const partes = [];
  if (numeros.length) partes.push(`${numeros.length} ${numeros.length === 1 ? "número" : "números"}`);
  if (etiquetas.length) partes.push(`etiqueta ${etiquetas.join(", ")}`);
  return partes.length ? `Só para ${partes.join(" e ")}` : "Para todos os contatos";
}

export default function AutomacoesPage() {
  const { usuario } = useSessao();
  const gestao = usuario?.perfil === "GESTOR";
  const cliente = useQueryClient();
  const navegar = useNavigate();
  const { data: fluxos = [] } = useQuery({ queryKey: ["fluxos"], queryFn: () => api<FluxoResumo[]>("/fluxos") });
  const [criando, setCriando] = useState(false);
  const [nome, setNome] = useState("");
  const [erro, setErro] = useState<string | null>(null);

  const criar = useMutation({
    mutationFn: () => api<FluxoCompleto>("/fluxos", { corpo: { nome } }),
    onSuccess: (f) => navegar(`/automacoes/${f.id}`),
    onError: (e) => setErro(e.message),
  });
  const ativar = useMutation({
    mutationFn: (f: FluxoResumo) => api(`/fluxos/${f.id}/ativo`, { metodo: "PUT", corpo: { ativo: !f.ativo } }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["fluxos"] }),
    onError: (e) => setErro(e.message),
  });
  const duplicar = useMutation({
    mutationFn: (id: number) => api<FluxoCompleto>(`/fluxos/${id}/duplicar`, { metodo: "POST" }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["fluxos"] }),
  });
  const apagar = useMutation({
    mutationFn: (id: number) => api(`/fluxos/${id}`, { metodo: "DELETE" }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["fluxos"] }),
    onError: (e) => setErro(e.message),
  });

  function enviar(e: FormEvent) {
    e.preventDefault();
    criar.mutate();
  }

  return (
    <div className="mx-auto max-w-5xl p-8">
      <div className="mb-6 flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Automações</h1>
          <p className="text-sm text-stone-500">Monte, com blocos, o que o bot faz em cada situação: condições, repetições, esperas e muito mais.</p>
        </div>
        {gestao && (
          <button className="botao" onClick={() => setCriando(true)}>
            Nova automação
          </button>
        )}
      </div>
      {erro && <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-700">{erro}</p>}
      <div className="space-y-3">
        {fluxos.map((f) => (
          <div key={f.id} className="flex items-center gap-4 rounded-xl border border-stone-200 bg-white p-4">
            <button className="min-w-0 flex-1 text-left" onClick={() => navegar(`/automacoes/${f.id}`)}>
              <p className="flex items-center gap-2 font-medium">
                {f.nome}
                <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${f.ativo ? "bg-emerald-100 text-emerald-700" : "bg-stone-100 text-stone-500"}`}>
                  {f.ativo ? "Ativa" : f.versao ? "Desativada" : "Rascunho"}
                </span>
                {f.versao > 0 && !f.publicadoEmDia && <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] text-amber-800">Mudanças não publicadas</span>}
              </p>
              <p className="text-xs text-stone-500">
                {descreverGatilho(f)} · {descreverPublico(f)}
              </p>
            </button>
            {gestao && (
              <div className="flex items-center gap-2 text-sm">
                <button className="botao-leve" disabled={!f.versao} onClick={() => ativar.mutate(f)}>
                  {f.ativo ? "Desativar" : "Ativar"}
                </button>
                <button className="botao-leve" onClick={() => duplicar.mutate(f.id)}>
                  Duplicar
                </button>
                <button className="px-2 text-stone-400 hover:text-red-600" onClick={() => window.confirm(`Apagar “${f.nome}”?`) && apagar.mutate(f.id)}>
                  Apagar
                </button>
              </div>
            )}
          </div>
        ))}
        {fluxos.length === 0 && <p className="rounded-xl border border-dashed border-stone-300 p-10 text-center text-sm text-stone-400">Nenhuma automação ainda. Crie a primeira.</p>}
      </div>
      {criando && (
        <Modal titulo="Nova automação" aoFechar={() => setCriando(false)}>
          <form onSubmit={enviar} className="space-y-4">
            <label className="block">
              <span className="rotulo">Nome</span>
              <input className="campo" value={nome} onChange={(e) => setNome(e.target.value)} placeholder="ex.: Promoção de dezembro" required minLength={2} autoFocus />
            </label>
            {erro && <p className="text-sm text-red-600">{erro}</p>}
            <button className="botao w-full" disabled={criar.isPending}>
              Criar e abrir o editor
            </button>
          </form>
        </Modal>
      )}
    </div>
  );
}
