import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import Avatar from "../componentes/Avatar";
import { api } from "../lib/api";
import { quando, telefone } from "../lib/formatar";
import type { Contato } from "../lib/tipos";

export default function ContatosPage() {
  const [busca, setBusca] = useState("");
  const { data: contatos = [] } = useQuery({
    queryKey: ["contatos", busca],
    queryFn: () => api<Contato[]>(`/contatos?busca=${encodeURIComponent(busca)}`),
  });

  return (
    <div className="mx-auto max-w-5xl p-8">
      <div className="mb-6 flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Contatos</h1>
          <p className="text-sm text-stone-500">Todo mundo que já falou com a empresa pelo WhatsApp.</p>
        </div>
        <input className="campo max-w-xs" placeholder="Buscar nome, telefone ou e-mail" value={busca} onChange={(e) => setBusca(e.target.value)} />
      </div>
      <div className="overflow-hidden rounded-xl border border-stone-200 bg-white">
        <table className="w-full text-sm">
          <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
            <tr>
              <th className="px-4 py-3">Nome</th>
              <th className="px-4 py-3">Telefone</th>
              <th className="px-4 py-3">Etiquetas</th>
              <th className="px-4 py-3">Desde</th>
            </tr>
          </thead>
          <tbody>
            {contatos.map((c) => (
              <tr key={c.id} className="border-t border-stone-100">
                <td className="px-4 py-3">
                  <div className="flex items-center gap-3">
                    <Avatar nome={c.nome} tamanho="h-8 w-8" />
                    <div>
                      <p className="font-medium">{c.nome}</p>
                      {c.email && <p className="text-xs text-stone-500">{c.email}</p>}
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3 text-stone-600">{telefone(c.telefone)}</td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1">
                    {c.etiquetas.map((e) => (
                      <span key={e} className="rounded bg-marca/10 px-1.5 py-0.5 text-xs text-marca">
                        {e}
                      </span>
                    ))}
                  </div>
                </td>
                <td className="px-4 py-3 text-stone-500">{quando(c.criadoEm)}</td>
              </tr>
            ))}
            {contatos.length === 0 && (
              <tr>
                <td colSpan={4} className="px-4 py-10 text-center text-stone-400">
                  Nenhum contato ainda.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
