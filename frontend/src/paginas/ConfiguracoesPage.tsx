import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { api } from "../lib/api";
import type { Empresa, RespostaRapida } from "../lib/tipos";

const DIAS: [string, string][] = [
  ["seg", "Segunda"], ["ter", "Terça"], ["qua", "Quarta"], ["qui", "Quinta"], ["sex", "Sexta"], ["sab", "Sábado"], ["dom", "Domingo"],
];

export default function ConfiguracoesPage() {
  const cliente = useQueryClient();
  const { data: empresa } = useQuery({ queryKey: ["empresa"], queryFn: () => api<Empresa>("/empresa") });
  const [dados, setDados] = useState<Empresa | null>(null);
  useEffect(() => {
    if (empresa) setDados(empresa);
  }, [empresa]);
  const salvar = useMutation({
    mutationFn: (corpo: Empresa) => api<Empresa>("/empresa", { metodo: "PUT", corpo }),
    onSuccess: (e) => cliente.setQueryData(["empresa"], e),
  });
  if (!dados) return null;

  function enviar(e: FormEvent) {
    e.preventDefault();
    if (dados) salvar.mutate(dados);
  }
  const mudarDia = (dia: string, faixa: [string, string] | null) => setDados({ ...dados, horario: { ...dados.horario, [dia]: faixa } });

  return (
    <div className="mx-auto max-w-4xl space-y-8 p-8">
      <div>
        <h1 className="text-2xl font-semibold">Configurações</h1>
        <p className="text-sm text-stone-500">Marca, horário de atendimento e mensagens automáticas.</p>
      </div>
      <form onSubmit={enviar} className="space-y-6 rounded-xl border border-stone-200 bg-white p-6">
        <h2 className="font-semibold">Marca</h2>
        <div className="grid gap-4 sm:grid-cols-[1fr_10rem]">
          <label className="block">
            <span className="rotulo">Nome da empresa</span>
            <input className="campo" value={dados.nome} onChange={(e) => setDados({ ...dados, nome: e.target.value })} required minLength={2} />
          </label>
          <label className="block">
            <span className="rotulo">Cor principal</span>
            <div className="flex items-center gap-2">
              <input type="color" className="h-10 w-12 cursor-pointer rounded border border-stone-300" value={dados.corPrimaria} onChange={(e) => setDados({ ...dados, corPrimaria: e.target.value })} />
              <input className="campo" value={dados.corPrimaria} onChange={(e) => setDados({ ...dados, corPrimaria: e.target.value })} pattern="^#[0-9a-fA-F]{6}$" />
            </div>
          </label>
        </div>
        <label className="block">
          <span className="rotulo">Endereço da logo (URL da imagem)</span>
          <input className="campo" value={dados.logoUrl ?? ""} onChange={(e) => setDados({ ...dados, logoUrl: e.target.value || null })} placeholder="https://…" />
        </label>

        <h2 className="pt-2 font-semibold">Horário de atendimento</h2>
        <div className="space-y-2">
          {DIAS.map(([dia, nome]) => {
            const faixa = dados.horario[dia] ?? null;
            return (
              <div key={dia} className="flex items-center gap-3 text-sm">
                <label className="flex w-28 shrink-0 items-center gap-2">
                  <input type="checkbox" checked={!!faixa} onChange={(e) => mudarDia(dia, e.target.checked ? ["08:00", "18:00"] : null)} />
                  {nome}
                </label>
                {faixa ? (
                  <>
                    <input type="time" className="campo w-36!" value={faixa[0]} onChange={(e) => mudarDia(dia, [e.target.value, faixa[1]])} />
                    <span className="text-stone-400">até</span>
                    <input type="time" className="campo w-36!" value={faixa[1]} onChange={(e) => mudarDia(dia, [faixa[0], e.target.value])} />
                  </>
                ) : (
                  <span className="text-stone-400">Fechado</span>
                )}
              </div>
            );
          })}
        </div>

        <h2 className="pt-2 font-semibold">Mensagens automáticas</h2>
        <label className="block">
          <span className="rotulo">Boas-vindas ({"{nome}"} vira o primeiro nome do cliente)</span>
          <textarea className="campo" rows={2} value={dados.mensagemBoasVindas} onChange={(e) => setDados({ ...dados, mensagemBoasVindas: e.target.value })} required />
        </label>
        <label className="block">
          <span className="rotulo">Fora do horário</span>
          <textarea className="campo" rows={2} value={dados.mensagemForaHorario} onChange={(e) => setDados({ ...dados, mensagemForaHorario: e.target.value })} required />
        </label>
        <div className="flex items-center gap-3">
          <button className="botao" disabled={salvar.isPending}>
            Salvar configurações
          </button>
          {salvar.isSuccess && <span className="text-sm text-emerald-700">Salvo.</span>}
          {salvar.error && <span className="text-sm text-red-600">{salvar.error.message}</span>}
        </div>
      </form>
      <RespostasRapidas />
    </div>
  );
}

function RespostasRapidas() {
  const cliente = useQueryClient();
  const { data: respostas = [] } = useQuery({ queryKey: ["respostas-rapidas"], queryFn: () => api<RespostaRapida[]>("/respostas-rapidas") });
  const [nova, setNova] = useState({ atalho: "", texto: "" });
  const criar = useMutation({
    mutationFn: () => api("/respostas-rapidas", { corpo: nova }),
    onSuccess: () => {
      setNova({ atalho: "", texto: "" });
      cliente.invalidateQueries({ queryKey: ["respostas-rapidas"] });
    },
  });
  const apagar = useMutation({
    mutationFn: (id: number) => api(`/respostas-rapidas/${id}`, { metodo: "DELETE" }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["respostas-rapidas"] }),
  });

  return (
    <section className="space-y-4 rounded-xl border border-stone-200 bg-white p-6">
      <div>
        <h2 className="font-semibold">Respostas rápidas</h2>
        <p className="text-sm text-stone-500">Na conversa, digite / e o atalho para usar.</p>
      </div>
      <ul className="divide-y divide-stone-100">
        {respostas.map((r) => (
          <li key={r.id} className="flex items-start gap-3 py-2 text-sm">
            <span className="w-28 shrink-0 font-medium text-marca">/{r.atalho}</span>
            <span className="flex-1 text-stone-600">{r.texto}</span>
            <button className="text-xs text-stone-400 hover:text-red-600" onClick={() => apagar.mutate(r.id)}>
              Remover
            </button>
          </li>
        ))}
      </ul>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          criar.mutate();
        }}
      >
        <input className="campo w-36" placeholder="atalho" value={nova.atalho} onChange={(e) => setNova({ ...nova, atalho: e.target.value.replace(/\s/g, "") })} required />
        <input className="campo flex-1" placeholder="Texto da resposta" value={nova.texto} onChange={(e) => setNova({ ...nova, texto: e.target.value })} required />
        <button className="botao-leve">Adicionar</button>
      </form>
      {criar.error && <p className="text-sm text-red-600">{criar.error.message}</p>}
    </section>
  );
}
