import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "../lib/api";

const ROTA = "/integracoes";
const ESCOPOS = {
  "conversas:ler": "Consultar conversas e mensagens",
  "contatos:ler": "Consultar contatos",
  "contatos:etiquetar": "Atualizar etiquetas de contatos",
};
type Escopo = keyof typeof ESCOPOS;
type Integracao = { id: number; nome: string; url: string | null; escopos: Escopo[]; ativo: boolean };
type Entrega = { id: number; estado: string; tentativas: number; evento: { tipo: string } };
type Criada = { integracao: Integracao; chave: string; segredoWebhook: string | null };

export default function Integracoes() {
  const cliente = useQueryClient();
  const atualizar = () => cliente.invalidateQueries({ queryKey: ["integracoes"] });
  const { data, error } = useQuery({ queryKey: ["integracoes"], queryFn: () => api<Integracao[]>(ROTA) });
  const criar = useMutation({
    mutationFn: (corpo: { nome: string; url: string | null; escopos: Escopo[] }) => api<Criada>(ROTA, { corpo }),
    onSuccess: atualizar,
  });

  return (
    <section className="space-y-4 rounded-xl border border-stone-200 bg-white p-6">
      <h2 className="font-semibold">Integrações</h2>
      {error && <p className="text-sm text-red-600" role="alert">{error.message}</p>}
      <form className="space-y-3" onSubmit={(evento) => {
        evento.preventDefault();
        const formulario = evento.currentTarget;
        const campos = new FormData(formulario);
        criar.mutate({
          nome: String(campos.get("nome")), url: String(campos.get("url")).trim() || null,
          escopos: campos.getAll("escopo").map((item) => String(item) as Escopo),
        }, { onSuccess: () => formulario.reset() });
      }}>
        <label className="block">
          <span className="rotulo">Nome da integração</span>
          <input className="campo" name="nome" maxLength={100} required placeholder="Ex.: n8n" />
        </label>
        <label className="block">
          <span className="rotulo">URL do webhook de saída (opcional)</span>
          <input className="campo" name="url" type="url" maxLength={1000} />
        </label>
        <fieldset className="space-y-2">
          <legend className="rotulo">Permissões da chave</legend>
          {Object.entries(ESCOPOS).map(([escopo, nome]) => (
            <label key={escopo} className="flex items-center gap-2 text-sm"><input type="checkbox" name="escopo" value={escopo} /> {nome}</label>
          ))}
        </fieldset>
        <button className="botao" disabled={criar.isPending}>Criar integração</button>
        {criar.error && <p className="text-sm text-red-600" role="alert">{criar.error.message}</p>}
      </form>
      {criar.data && (
        <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-3">
          <p className="text-sm text-amber-900">Copie as credenciais agora. Elas são exibidas uma vez.</p>
          <Credencial nome="Chave da API" valor={criar.data.chave} />
          {criar.data.segredoWebhook && <Credencial nome="Segredo do webhook" valor={criar.data.segredoWebhook} />}
          <button type="button" className="botao-leve" onClick={() => criar.reset()}>Ocultar credenciais</button>
        </div>
      )}
      {data?.map((item) => <Item key={item.id} item={item} atualizar={atualizar} />)}
    </section>
  );
}

function Credencial({ nome, valor }: { nome: string; valor: string }) {
  return <label className="block"><span className="rotulo">{nome}</span><input className="campo font-mono" readOnly value={valor} onFocus={(evento) => evento.currentTarget.select()} /></label>;
}

function Item({ item, atualizar }: { item: Integracao; atualizar: () => Promise<void> }) {
  const [aberto, setAberto] = useState(false);
  const cliente = useQueryClient();
  const rota = ROTA + "/" + item.id;
  const chave = ["entregas-integracao", item.id];
  const { data, error } = useQuery({
    queryKey: chave, queryFn: () => api<Entrega[]>(rota + "/entregas"),
    enabled: aberto && !!item.url, refetchInterval: aberto ? 3000 : false,
  });
  const testar = useMutation({
    mutationFn: () => api(rota + "/testar", { metodo: "POST" }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: chave }),
  });
  const revogar = useMutation({ mutationFn: () => api(rota, { metodo: "DELETE" }), onSuccess: atualizar });
  return (
    <article className="space-y-2 border-t border-stone-200 pt-3">
      <h3 className="font-medium">{item.nome} <span className="text-sm font-normal text-stone-500">· {item.ativo ? "Ativa" : "Revogada"}</span></h3>
      <p className="text-sm text-stone-600">{item.escopos.map((escopo) => ESCOPOS[escopo]).join(", ")}</p>
      {item.url && (
        <details onToggle={(evento) => setAberto(evento.currentTarget.open)}>
          <summary className="cursor-pointer text-sm">Entregas do webhook</summary>
          <p className="my-1 break-all text-sm text-stone-500">{item.url}</p>
          {item.ativo && <button className="botao-leve" disabled={testar.isPending} onClick={() => testar.mutate()}>Enviar evento de teste</button>}
          {(error || testar.error) && <p className="text-sm text-red-600" role="alert">{(error || testar.error)?.message}</p>}
          {data?.map((entrega) => <p key={entrega.id} className="py-1 text-sm">{entrega.evento.tipo} · {entrega.estado} · {entrega.tentativas} tentativas</p>)}
        </details>
      )}
      {item.ativo && <button className="text-sm text-red-700" disabled={revogar.isPending} onClick={() => {
        if (window.confirm("Revogar a chave e parar os webhooks desta integração?")) revogar.mutate();
      }}>Revogar integração</button>}
      {revogar.error && <p className="text-sm text-red-600" role="alert">{revogar.error.message}</p>}
    </article>
  );
}
