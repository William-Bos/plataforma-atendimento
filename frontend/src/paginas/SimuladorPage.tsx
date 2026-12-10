import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import Icone from "../componentes/Icone";
import { api } from "../lib/api";
import { hora } from "../lib/formatar";
import { useEmpresa } from "../lib/sessao";
import type { FluxoCompleto } from "../lib/fluxo";
import type { Mensagem } from "../lib/tipos";

const CLIENTES = [
  { nome: "Marina Souza", telefone: "5511988887777" },
  { nome: "Carlos Mendes", telefone: "5511977776666" },
  { nome: "Juliana Prates", telefone: "5521966665555" },
];

export default function SimuladorPage() {
  const { data: empresa } = useEmpresa();
  const [pessoa, setPessoa] = useState(CLIENTES[0]);
  const [texto, setTexto] = useState("");
  const cliente = useQueryClient();
  const [params, setParams] = useSearchParams();
  const fluxoId = params.get("fluxo");
  const { data: fluxo } = useQuery({ queryKey: ["fluxo", fluxoId], queryFn: () => api<FluxoCompleto>(`/fluxos/${fluxoId}`), enabled: !!fluxoId });
  const { data: mensagens = [] } = useQuery({
    queryKey: ["celular", pessoa.telefone],
    queryFn: () => api<Mensagem[]>(`/simulador/mensagens?telefone=${pessoa.telefone}`),
  });
  const fim = useRef<HTMLDivElement>(null);
  useEffect(() => {
    fim.current?.scrollIntoView({ block: "end" });
  }, [mensagens.length]);

  const enviar = useMutation({
    mutationFn: (t: string) => api("/simulador/mensagens", { corpo: { ...pessoa, texto: t, fluxoId: fluxoId ? Number(fluxoId) : undefined } }),
    onSuccess: () => {
      setTexto("");
      cliente.invalidateQueries({ queryKey: ["celular", pessoa.telefone] });
    },
  });
  const reiniciar = useMutation({
    mutationFn: () => api("/simulador/reiniciar", { corpo: { telefone: pessoa.telefone } }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["celular", pessoa.telefone] }),
  });

  function submeter(e: FormEvent) {
    e.preventDefault();
    if (texto.trim()) enviar.mutate(texto);
  }
  const ultimaComOpcoes = [...mensagens].reverse().find((m) => m.tipo === "SAIDA");

  return (
    <div className="flex h-full flex-wrap items-start justify-center gap-10 p-8">
      <div className="max-w-xs space-y-4 pt-6">
        <h1 className="text-2xl font-semibold">Testar como cliente</h1>
        <p className="text-sm text-stone-500">
          Mande mensagens como se fosse um cliente no WhatsApp e acompanhe a conversa chegando no Atendimento. Útil para conferir o menu, as filas e a distribuição antes de ligar o número de verdade.
        </p>
        {fluxo && (
          <div className="rounded-xl border border-violet-200 bg-violet-50 p-3 text-sm">
            <p className="font-medium text-violet-800">Testando o rascunho de “{fluxo.nome}”</p>
            <p className="mt-1 text-xs text-violet-700">A primeira mensagem inicia a automação, sem precisar publicar nem bater com o gatilho ou o público. Use “Nova conversa” para começar do zero.</p>
            <div className="mt-2 flex gap-3 text-xs">
              <Link to={`/automacoes/${fluxo.id}`} className="underline">Voltar ao editor</Link>
              <button className="underline" onClick={() => setParams({})}>Sair do teste</button>
            </div>
          </div>
        )}
        <button className="botao-leve w-full" onClick={() => reiniciar.mutate()} disabled={reiniciar.isPending}>
          Nova conversa deste cliente
        </button>
        <div>
          <span className="rotulo">Falar como</span>
          <div className="space-y-1">
            {CLIENTES.map((c) => (
              <button key={c.telefone} onClick={() => setPessoa(c)} className={`block w-full rounded-lg border px-3 py-2 text-left text-sm ${pessoa.telefone === c.telefone ? "border-marca bg-marca/5" : "border-stone-200 bg-white"}`}>
                {c.nome}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="flex h-[640px] w-[340px] flex-col overflow-hidden rounded-[2.5rem] border-[10px] border-stone-800 bg-[#efe7de] shadow-2xl">
        <div className="flex items-center gap-3 bg-[#075e54] px-4 py-3 text-white">
          <span className="grid h-8 w-8 place-items-center rounded-full bg-white/20 text-sm font-bold">{empresa?.nome.slice(0, 1)}</span>
          <div>
            <p className="text-sm font-medium">{empresa?.nome}</p>
            <p className="text-[11px] opacity-80">online</p>
          </div>
        </div>
        <div className="flex-1 space-y-1.5 overflow-auto p-3">
          {mensagens.map((m) => (
            <div key={m.id} className={`flex ${m.tipo === "ENTRADA" ? "justify-end" : "justify-start"}`}>
              <div className={`max-w-[80%] rounded-lg px-2.5 py-1.5 text-[13px] shadow-sm ${m.tipo === "ENTRADA" ? "bg-[#dcf8c6]" : "bg-white"}`}>
                <p className="whitespace-pre-wrap">{m.texto}</p>
                <p className="text-right text-[10px] text-stone-400">{hora(m.criadaEm)}</p>
              </div>
            </div>
          ))}
          {ultimaComOpcoes?.opcoes && (
            <div className="space-y-1 pt-1">
              {ultimaComOpcoes.opcoes.map((o) => (
                <button key={o.id} onClick={() => enviar.mutate(o.texto)} className="block w-[80%] rounded-lg bg-white py-1.5 text-center text-[13px] text-[#128c7e] shadow-sm">
                  {o.texto}
                </button>
              ))}
            </div>
          )}
          <div ref={fim} />
        </div>
        <form onSubmit={submeter} className="flex items-center gap-2 bg-[#f0f0f0] p-2">
          <input className="flex-1 rounded-full bg-white px-4 py-2 text-sm outline-none" placeholder="Mensagem" value={texto} onChange={(e) => setTexto(e.target.value)} />
          <button className="grid h-9 w-9 place-items-center rounded-full bg-[#128c7e] text-white" aria-label="Enviar">
            <Icone nome="enviar" className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
