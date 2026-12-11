import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import type { Papel } from "../lib/tipos";
import Confirmado from "./Confirmado";
import Modal from "./Modal";

type Permissao = { chave: string; nome: string; descricao: string };

/** Papéis: cada um é um conjunto de permissões que define o que a pessoa vê e configura. Só o administrador edita. */
export default function PapeisEquipe() {
  const { data: papeis = [] } = useQuery({ queryKey: ["papeis"], queryFn: () => api<Papel[]>("/papeis") });
  const { data: permissoes = [] } = useQuery({ queryKey: ["permissoes"], queryFn: () => api<Permissao[]>("/permissoes") });
  const [editando, setEditando] = useState<Papel | "novo" | null>(null);

  return (
    <section>
      <div className="mb-4 flex items-end justify-between">
        <div>
          <h2 className="text-xl font-semibold">Papéis e permissões</h2>
          <p className="text-sm text-stone-500">Defina o que cada tipo de pessoa pode ver. O administrador sempre vê tudo.</p>
        </div>
        <button className="botao" onClick={() => setEditando("novo")}>
          Novo papel
        </button>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {papeis.map((p) => (
          <button key={p.id} onClick={() => setEditando(p)} className="rounded-xl border border-stone-200 bg-white p-4 text-left hover:border-marca/40">
            <p className="font-medium">{p.nome}</p>
            <p className="mb-2 text-xs text-stone-500">{p.descricao || "Sem descrição"}</p>
            <p className="text-xs text-stone-600">
              {p.permissoes.length === 0 ? "Só atende conversas" : p.permissoes.map((c) => permissoes.find((x) => x.chave === c)?.nome ?? c).join(", ")}
            </p>
            <p className="mt-2 text-xs text-stone-400">{p.pessoas} {p.pessoas === 1 ? "pessoa" : "pessoas"}</p>
          </button>
        ))}
      </div>
      {editando && <FormPapel papel={editando === "novo" ? null : editando} permissoes={permissoes} aoFechar={() => setEditando(null)} />}
    </section>
  );
}

function FormPapel({ papel, permissoes, aoFechar }: { papel: Papel | null; permissoes: Permissao[]; aoFechar: () => void }) {
  const cliente = useQueryClient();
  const [dados, setDados] = useState({ nome: papel?.nome ?? "", descricao: papel?.descricao ?? "", permissoes: papel?.permissoes ?? ([] as string[]) });
  const concluir = () => {
    void cliente.invalidateQueries({ queryKey: ["papeis"] });
    void cliente.invalidateQueries({ queryKey: ["usuarios"] });
    aoFechar();
  };
  const salvar = useMutation({ mutationFn: () => api(papel ? `/papeis/${papel.id}` : "/papeis", { metodo: papel ? "PUT" : "POST", corpo: dados }), onSuccess: concluir });
  const apagar = useMutation({ mutationFn: () => api(`/papeis/${papel?.id}`, { metodo: "DELETE" }), onSuccess: concluir });
  const alternar = (chave: string) => setDados({ ...dados, permissoes: dados.permissoes.includes(chave) ? dados.permissoes.filter((c) => c !== chave) : [...dados.permissoes, chave] });
  function enviar(e: FormEvent) {
    e.preventDefault();
    salvar.mutate();
  }
  return (
    <Modal titulo={papel ? "Editar papel" : "Novo papel"} aoFechar={aoFechar}>
      <form onSubmit={enviar} className="space-y-4">
        <label className="block">
          <span className="rotulo">Nome</span>
          <input className="campo" value={dados.nome} onChange={(e) => setDados({ ...dados, nome: e.target.value })} required minLength={2} autoFocus />
        </label>
        <label className="block">
          <span className="rotulo">Descrição</span>
          <input className="campo" value={dados.descricao} onChange={(e) => setDados({ ...dados, descricao: e.target.value })} />
        </label>
        <div>
          <span className="rotulo">O que este papel pode acessar</span>
          <p className="mb-2 text-xs text-stone-500">Atender as próprias conversas todo mundo pode. Marque só o que for extra.</p>
          <div className="max-h-64 space-y-1 overflow-auto">
            {permissoes.map((p) => (
              <label key={p.chave} className="flex min-h-11 cursor-pointer items-start gap-3 rounded-lg px-2 py-2 hover:bg-stone-50">
                <input type="checkbox" className="mt-1 h-4 w-4" checked={dados.permissoes.includes(p.chave)} onChange={() => alternar(p.chave)} />
                <span>
                  <span className="block text-sm font-medium">{p.nome}</span>
                  <span className="block text-xs text-stone-500">{p.descricao}</span>
                </span>
              </label>
            ))}
          </div>
        </div>
        {(salvar.error || apagar.error) && <p className="text-sm text-red-600">{(salvar.error ?? apagar.error)?.message}</p>}
        <div className="flex items-center gap-3">
          <button className="botao flex-1" disabled={salvar.isPending}>
            {salvar.isPending ? "Salvando…" : "Salvar papel"}
          </button>
          {papel && (
            <button type="button" className="botao-leve text-red-700" onClick={() => apagar.mutate()} disabled={apagar.isPending}>
              Apagar
            </button>
          )}
          {salvar.isSuccess && <Confirmado />}
        </div>
      </form>
    </Modal>
  );
}
