import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import Avatar from "../componentes/Avatar";
import Confirmado from "../componentes/Confirmado";
import Icone from "../componentes/Icone";
import Modal from "../componentes/Modal";
import { api } from "../lib/api";
import { quando, telefone } from "../lib/formatar";
import type { Contato } from "../lib/tipos";

export default function ContatosPage() {
  const [busca, setBusca] = useState("");
  const [aberto, setAberto] = useState<Contato | null>(null);
  const { data: contatos = [], isLoading } = useQuery({
    queryKey: ["contatos", busca],
    queryFn: () => api<Contato[]>(`/contatos?busca=${encodeURIComponent(busca)}`),
  });
  const comEtiqueta = contatos.filter((c) => c.etiquetas.length > 0).length;

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Contatos</h1>
          <p className="text-sm text-stone-500">Todo mundo que já falou com a empresa pelo WhatsApp. Clique em alguém para ver e editar.</p>
        </div>
        <label className="flex w-full max-w-xs items-center gap-2 rounded-lg border border-stone-200 bg-white px-3 transition-shadow focus-within:border-marca focus-within:ring-2 focus-within:ring-marca/20">
          <Icone nome="busca" className="h-4 w-4 text-stone-400" />
          <input className="min-h-11 flex-1 bg-transparent text-sm outline-none" placeholder="Buscar nome, telefone ou e-mail" value={busca} onChange={(e) => setBusca(e.target.value)} />
        </label>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <Resumo titulo={busca ? "Encontrados" : "Contatos"} valor={contatos.length} />
        <Resumo titulo="Com etiqueta" valor={comEtiqueta} />
        <Resumo titulo="Sem etiqueta" valor={contatos.length - comEtiqueta} />
      </div>

      <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
        <div className="hidden grid-cols-[2fr_1.2fr_1.6fr_1fr] gap-4 border-b border-stone-200 bg-stone-50 px-5 py-3 text-xs font-medium uppercase tracking-wide text-stone-500 sm:grid">
          <span>Nome</span>
          <span>Telefone</span>
          <span>Etiquetas</span>
          <span>Desde</span>
        </div>
        {isLoading && (
          <div className="space-y-3 p-5">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="esqueleto h-10" />
            ))}
          </div>
        )}
        {contatos.map((c) => (
          <button
            key={c.id}
            onClick={() => setAberto(c)}
            className="grid w-full items-center gap-2 border-b border-stone-100 px-5 py-3 text-left transition-colors duration-300 last:border-0 hover:bg-marca/5 sm:grid-cols-[2fr_1.2fr_1.6fr_1fr] sm:gap-4"
          >
            <span className="flex min-w-0 items-center gap-3">
              <Avatar nome={c.nome} tamanho="h-10 w-10" />
              <span className="min-w-0">
                <span className="block truncate text-sm font-medium">{c.nome}</span>
                <span className="block truncate text-xs text-stone-500">{c.email ?? "Sem e-mail"}</span>
              </span>
            </span>
            <span className="text-sm text-stone-600">{telefone(c.telefone)}</span>
            <span className="flex flex-wrap gap-1">
              {c.etiquetas.length === 0 && <span className="text-xs text-stone-400">—</span>}
              {c.etiquetas.slice(0, 3).map((e) => (
                <span key={e} className="rounded-full bg-marca/10 px-2 py-0.5 text-xs text-marca">
                  {e}
                </span>
              ))}
              {c.etiquetas.length > 3 && <span className="text-xs text-stone-400">+{c.etiquetas.length - 3}</span>}
            </span>
            <span className="text-xs text-stone-500">{quando(c.criadoEm)}</span>
          </button>
        ))}
        {!isLoading && contatos.length === 0 && (
          <div className="px-6 py-14 text-center">
            <span className="mx-auto mb-3 grid h-14 w-14 place-items-center rounded-full bg-marca/10 text-marca">
              <Icone nome="contatos" className="h-6 w-6" />
            </span>
            <p className="font-medium">{busca ? "Ninguém encontrado" : "Nenhum contato ainda"}</p>
            <p className="mx-auto mt-1 max-w-sm text-sm text-stone-500">
              {busca ? "Confira o nome ou o número digitado." : "Os contatos aparecem aqui quando alguém fala com a empresa. Use \"Testar como cliente\" para criar o primeiro."}
            </p>
          </div>
        )}
      </div>

      {aberto && <FichaContato contato={aberto} aoFechar={() => setAberto(null)} />}
    </div>
  );
}

function Resumo({ titulo, valor }: { titulo: string; valor: number }) {
  return (
    <div className="rounded-2xl border border-stone-200 bg-white p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-stone-500">{titulo}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{valor}</p>
    </div>
  );
}

function FichaContato({ contato, aoFechar }: { contato: Contato; aoFechar: () => void }) {
  const cliente = useQueryClient();
  const [dados, setDados] = useState({
    nome: contato.nome,
    email: contato.email ?? "",
    observacoes: contato.observacoes,
    etiquetas: contato.etiquetas.join(", "),
  });
  const salvar = useMutation({
    mutationFn: () =>
      api<Contato>(`/contatos/${contato.id}`, {
        metodo: "PUT",
        corpo: {
          nome: dados.nome,
          email: dados.email || null,
          observacoes: dados.observacoes,
          etiquetas: dados.etiquetas.split(",").map((e) => e.trim()).filter(Boolean),
          campos: contato.campos,
        },
      }),
    onSuccess: () => void cliente.invalidateQueries({ queryKey: ["contatos"] }),
  });
  function enviar(e: FormEvent) {
    e.preventDefault();
    salvar.mutate();
  }
  return (
    <Modal titulo="Contato" aoFechar={aoFechar}>
      <form onSubmit={enviar} className="space-y-4">
        <div className="flex items-center gap-4 rounded-xl bg-stone-50 p-4">
          <Avatar nome={contato.nome} tamanho="h-14 w-14" />
          <div>
            <p className="text-sm text-stone-500">Telefone</p>
            <p className="font-medium">{telefone(contato.telefone)}</p>
            <p className="text-xs text-stone-400">Contato desde {quando(contato.criadoEm)}</p>
          </div>
        </div>
        <label className="block">
          <span className="rotulo">Nome</span>
          <input className="campo" value={dados.nome} onChange={(e) => setDados({ ...dados, nome: e.target.value })} required />
        </label>
        <label className="block">
          <span className="rotulo">E-mail</span>
          <input className="campo" type="email" value={dados.email} onChange={(e) => setDados({ ...dados, email: e.target.value })} />
        </label>
        <label className="block">
          <span className="rotulo">Etiquetas (separadas por vírgula)</span>
          <input className="campo" value={dados.etiquetas} onChange={(e) => setDados({ ...dados, etiquetas: e.target.value })} placeholder="cliente, vip" />
        </label>
        <label className="block">
          <span className="rotulo">Observações</span>
          <textarea className="campo min-h-24" value={dados.observacoes} onChange={(e) => setDados({ ...dados, observacoes: e.target.value })} />
        </label>
        {salvar.error && <p className="text-sm text-red-600">{salvar.error.message}</p>}
        <div className="flex items-center gap-4">
          <button className="botao flex-1" disabled={salvar.isPending}>
            {salvar.isPending ? "Salvando…" : "Salvar contato"}
          </button>
          {salvar.isSuccess && <Confirmado />}
        </div>
      </form>
    </Modal>
  );
}
