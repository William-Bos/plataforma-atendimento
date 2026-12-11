import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../lib/api";

const ROTA = "/aprendizado-ia";
type Estado = "pendente" | "aprovada" | "rejeitada";
type Proposta = {
  id: number; assistenteId: number; pergunta: string; resposta: string; estado: Estado; origem: string; parecer: string | null;
};
const ROTULOS: Record<Estado, string> = { pendente: "Pendentes", aprovada: "Aprovadas", rejeitada: "Rejeitadas" };
const ORIGENS: Record<string, string> = { pendencia: "Pergunta sem fonte", equipe: "Resposta da equipe", ia: "Resposta da IA" };

export default function AprendizadoIA() {
  const [estado, setEstado] = useState<Estado>("pendente");
  const { data, error } = useQuery({
    queryKey: ["aprendizado-ia", estado],
    queryFn: () => api<Proposta[]>(`${ROTA}?estado=${estado}`),
  });
  return (
    <section className="space-y-3 rounded-xl border border-stone-200 bg-white p-6">
      <h2 className="font-semibold">Aprendizado da IA</h2>
      <p className="text-sm text-stone-600">Remova dados pessoais das perguntas e respostas antes de aprovar o uso em outros atendimentos.</p>
      <label className="block">
        <span className="rotulo">Situação</span>
        <select className="campo" value={estado} onChange={(evento) => setEstado(evento.target.value as Estado)}>
          {Object.entries(ROTULOS).map(([valor, rotulo]) => <option key={valor} value={valor}>{rotulo}</option>)}
        </select>
      </label>
      {error && <p className="text-sm text-red-600" role="alert">{error.message}</p>}
      {data?.length === 0 && <p className="text-sm text-stone-500" role="status">Nenhum item nesta situação.</p>}
      {data?.map((item) => <Revisao key={item.id} proposta={item} />)}
    </section>
  );
}

function Revisao({ proposta }: { proposta: Proposta }) {
  const cliente = useQueryClient();
  const revisar = useMutation({
    mutationFn: (corpo: { estado: "aprovada" | "rejeitada"; pergunta: string; resposta: string }) =>
      api<Proposta>(`${ROTA}/${proposta.id}`, { metodo: "PUT", corpo }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["aprendizado-ia"] }),
  });
  return (
    <form className="space-y-3 rounded-lg border border-stone-200 p-4" onSubmit={(evento) => {
      evento.preventDefault();
      const campos = new FormData(evento.currentTarget);
      const botao = (evento.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
      revisar.mutate({
        pergunta: String(campos.get("pergunta")), resposta: String(campos.get("resposta")),
        estado: botao?.value === "rejeitada" ? "rejeitada" : "aprovada",
      });
    }}>
      <p className="text-sm font-medium">{ORIGENS[proposta.origem] ?? proposta.origem}{proposta.parecer === "util" && " · Útil"}{proposta.parecer === "nao_util" && " · Precisa revisão"}</p>
      <label className="block">
        <span className="rotulo">Pergunta</span>
        <textarea className="campo" name="pergunta" rows={2} required maxLength={6000} defaultValue={proposta.pergunta} />
      </label>
      <label className="block">
        <span className="rotulo">Resposta</span>
        <textarea className="campo" name="resposta" rows={3} required maxLength={6000} defaultValue={proposta.resposta} />
      </label>
      <div className="flex flex-wrap gap-2">
        <button className="botao" value="aprovada" disabled={revisar.isPending}>Aprovar resposta</button>
        <button className="botao-leve" value="rejeitada" formNoValidate disabled={revisar.isPending}>Rejeitar</button>
      </div>
      {revisar.error && <p className="text-sm text-red-600" role="alert">{revisar.error.message}</p>}
    </form>
  );
}
