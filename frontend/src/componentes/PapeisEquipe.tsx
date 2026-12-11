import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import type { Papel } from "../lib/tipos";
import Confirmado from "./Confirmado";
import Icone from "./Icone";
import Modal from "./Modal";
import SegurarParaConfirmar from "./SegurarParaConfirmar";

type Permissao = { chave: string; nome: string; descricao: string; grupo: string };

function agrupar(permissoes: Permissao[]) {
  const grupos = new Map<string, Permissao[]>();
  for (const p of permissoes) grupos.set(p.grupo, [...(grupos.get(p.grupo) ?? []), p]);
  return [...grupos.entries()];
}

/** Papéis: cada um é um conjunto de permissões que define o que a pessoa vê e faz.
 *  Como nos painéis conhecidos (Zendesk, Freshdesk, Chatwoot): papéis prontos, papéis personalizados,
 *  permissões por área e uma tabela que compara tudo. Só o administrador edita. */
export default function PapeisEquipe() {
  const { data: papeis = [] } = useQuery({ queryKey: ["papeis"], queryFn: () => api<Papel[]>("/papeis") });
  const { data: permissoes = [] } = useQuery({ queryKey: ["permissoes"], queryFn: () => api<Permissao[]>("/permissoes") });
  const [editando, setEditando] = useState<{ papel: Papel | null; base?: Papel } | null>(null);

  return (
    <section className="space-y-6">
      <div className="flex items-end justify-between gap-3">
        <p className="text-sm text-stone-500">
          Todo mundo atende as próprias conversas e as das suas filas. O papel libera o resto. O administrador sempre vê tudo.
        </p>
        <button className="botao shrink-0" onClick={() => setEditando({ papel: null })}>Novo papel</button>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <div className="rounded-xl border border-marca/30 bg-marca/5 p-4">
          <p className="flex items-center gap-2 font-medium text-marca"><Icone nome="papel" className="h-4 w-4" /> Administrador</p>
          <p className="mt-1 text-xs text-stone-500">Acesso total. Cria papéis e pessoas.</p>
        </div>
        {papeis.map((p) => (
          <div key={p.id} className="rounded-xl border border-stone-200 bg-white p-4">
            <button onClick={() => setEditando({ papel: p })} className="block w-full text-left">
              <p className="font-medium">{p.nome}</p>
              <p className="mt-1 text-xs text-stone-500">{p.descricao || "Sem descrição"}</p>
              <p className="mt-3 text-xs text-stone-600">
                {p.permissoes.length === 0 ? "Só atende" : `${p.permissoes.length} ${p.permissoes.length === 1 ? "permissão extra" : "permissões extras"}`} · {p.pessoas} {p.pessoas === 1 ? "pessoa" : "pessoas"}
              </p>
            </button>
            <div className="mt-3 flex gap-2 border-t border-stone-100 pt-3 text-xs">
              <button className="rounded-md px-2 py-1.5 text-stone-600 hover:bg-stone-100" onClick={() => setEditando({ papel: p })}>Editar</button>
              <button className="rounded-md px-2 py-1.5 text-stone-600 hover:bg-stone-100" onClick={() => setEditando({ papel: null, base: p })}>Duplicar</button>
            </div>
          </div>
        ))}
      </div>

      {papeis.length > 0 && permissoes.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-stone-200 bg-white">
          <table className="w-full text-sm">
            <caption className="px-4 pt-4 text-left font-semibold">Quem pode o quê</caption>
            <thead>
              <tr className="text-xs text-stone-500">
                <th className="px-4 py-3 text-left font-medium">Permissão</th>
                <th className="px-3 py-3 font-medium">Administrador</th>
                {papeis.map((p) => <th key={p.id} className="px-3 py-3 font-medium">{p.nome}</th>)}
              </tr>
            </thead>
            {agrupar(permissoes).map(([grupo, itens]) => (
              <tbody key={grupo} className="border-t border-stone-100">
                <tr><td colSpan={papeis.length + 2} className="bg-stone-50 px-4 py-2 text-[11px] font-semibold uppercase tracking-wide text-stone-500">{grupo}</td></tr>
                {itens.map((perm) => (
                  <tr key={perm.chave} className="border-t border-stone-100">
                    <td className="px-4 py-2.5" title={perm.descricao}>{perm.nome}</td>
                    <td className="px-3 py-2.5 text-center text-emerald-700"><Icone nome="ok" className="mx-auto h-4 w-4" /></td>
                    {papeis.map((p) => (
                      <td key={p.id} className="px-3 py-2.5 text-center">
                        {p.permissoes.includes(perm.chave) ? <Icone nome="ok" className="mx-auto h-4 w-4 text-emerald-700" /> : <span className="text-stone-300">—</span>}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            ))}
          </table>
        </div>
      )}

      {editando && <FormPapel papel={editando.papel} base={editando.base} permissoes={permissoes} aoFechar={() => setEditando(null)} />}
    </section>
  );
}

function FormPapel({ papel, base, permissoes, aoFechar }: { papel: Papel | null; base?: Papel; permissoes: Permissao[]; aoFechar: () => void }) {
  const cliente = useQueryClient();
  const origem = papel ?? base;
  const [dados, setDados] = useState({
    nome: papel?.nome ?? (base ? `${base.nome} (cópia)` : ""),
    descricao: origem?.descricao ?? "",
    permissoes: origem?.permissoes ?? ([] as string[]),
  });
  const concluir = () => {
    void cliente.invalidateQueries({ queryKey: ["papeis"] });
    void cliente.invalidateQueries({ queryKey: ["usuarios"] });
    aoFechar();
  };
  const salvar = useMutation({ mutationFn: () => api(papel ? `/papeis/${papel.id}` : "/papeis", { metodo: papel ? "PUT" : "POST", corpo: dados }), onSuccess: concluir });
  const apagar = useMutation({ mutationFn: () => api(`/papeis/${papel?.id}`, { metodo: "DELETE" }), onSuccess: concluir });
  const tem = (chave: string) => dados.permissoes.includes(chave);
  const alternar = (chave: string) => setDados({ ...dados, permissoes: tem(chave) ? dados.permissoes.filter((c) => c !== chave) : [...dados.permissoes, chave] });
  const alternarGrupo = (itens: Permissao[]) => {
    const todos = itens.every((p) => tem(p.chave));
    const chaves = itens.map((p) => p.chave);
    setDados({ ...dados, permissoes: todos ? dados.permissoes.filter((c) => !chaves.includes(c)) : [...new Set([...dados.permissoes, ...chaves])] });
  };
  function enviar(e: FormEvent) {
    e.preventDefault();
    salvar.mutate();
  }
  return (
    <Modal titulo={papel ? "Editar papel" : "Novo papel"} aoFechar={aoFechar}>
      <form onSubmit={enviar} className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block">
            <span className="rotulo">Nome</span>
            <input className="campo" value={dados.nome} onChange={(e) => setDados({ ...dados, nome: e.target.value })} required minLength={2} autoFocus />
          </label>
          <label className="block">
            <span className="rotulo">Descrição</span>
            <input className="campo" value={dados.descricao} onChange={(e) => setDados({ ...dados, descricao: e.target.value })} placeholder="Para que serve" />
          </label>
        </div>
        <div>
          <span className="rotulo">O que este papel libera</span>
          <p className="mb-2 text-xs text-stone-500">Atender as próprias conversas e as das suas filas todo mundo pode. Marque só o que for extra.</p>
          <div className="max-h-80 space-y-3 overflow-auto pr-1">
            {agrupar(permissoes).map(([grupo, itens]) => (
              <fieldset key={grupo} className="overflow-hidden rounded-lg border border-stone-200">
                <legend className="sr-only">{grupo}</legend>
                <div className="flex items-center justify-between bg-stone-50 px-3 py-2">
                  <span className="text-xs font-semibold uppercase tracking-wide text-stone-500">{grupo}</span>
                  <button type="button" className="rounded px-2 py-1 text-xs text-marca hover:bg-white" onClick={() => alternarGrupo(itens)}>
                    {itens.every((p) => tem(p.chave)) ? "Desmarcar" : "Marcar"} todos
                  </button>
                </div>
                {itens.map((p) => (
                  <label key={p.chave} className="flex min-h-11 cursor-pointer items-start gap-3 px-3 py-2 hover:bg-stone-50">
                    <input type="checkbox" className="mt-1 h-4 w-4" checked={tem(p.chave)} onChange={() => alternar(p.chave)} />
                    <span>
                      <span className="block text-sm font-medium">{p.nome}</span>
                      <span className="block text-xs text-stone-500">{p.descricao}</span>
                    </span>
                  </label>
                ))}
              </fieldset>
            ))}
          </div>
        </div>
        {(salvar.error || apagar.error) && <p className="text-sm text-red-600">{(salvar.error ?? apagar.error)?.message}</p>}
        <div className="flex items-center gap-3">
          <button className="botao flex-1" disabled={salvar.isPending}>{salvar.isPending ? "Salvando…" : "Salvar papel"}</button>
          {papel && (
            <span title={papel.pessoas > 0 ? "Troque o papel das pessoas antes de apagar" : undefined}>
              <SegurarParaConfirmar className="botao-leve text-red-700" aoConfirmar={() => apagar.mutate()} desativado={apagar.isPending || papel.pessoas > 0}>
                Segure para apagar
              </SegurarParaConfirmar>
            </span>
          )}
          {salvar.isSuccess && <Confirmado />}
        </div>
      </form>
    </Modal>
  );
}
