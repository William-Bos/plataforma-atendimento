import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Esqueleto from "../componentes/Esqueleto";
import { Navigate } from "react-router-dom";
import { api } from "../lib/api";
import { usePode } from "../lib/permissoes";
import { useEmpresa } from "../lib/sessao";

type Horario = {
  id: number; recurso: string; inicio: string; fim: string; reservaId: number | null; contato: string | null;
};

export default function AgendaPage() {
  const { data: empresa } = useEmpresa();
  const cliente = useQueryClient();
  const gestor = usePode()("agenda");
  const chave = ["agenda"];
  const { data, error, isPending } = useQuery({
    queryKey: chave, queryFn: () => api<Horario[]>("/agenda/horarios"), enabled: gestor,
  });
  const atualizar = () => cliente.invalidateQueries({ queryKey: chave });
  const criar = useMutation({
    mutationFn: (corpo: { recurso: string; inicioLocal: string; duracao: number }) =>
      api("/agenda/horarios", { corpo }),
    onSuccess: atualizar,
  });
  const alterar = useMutation({
    mutationFn: (pedido: { rota: string; horarioId?: number }) => api(pedido.rota, pedido.horarioId
      ? { metodo: "PUT", corpo: { horarioId: pedido.horarioId } } : { metodo: "DELETE" }),
    onSuccess: atualizar,
  });
  if (!gestor) return <Navigate to="/" replace />;
  const fuso = empresa?.fuso ?? "America/Sao_Paulo";
  const formato = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: fuso });
  const livres = (data ?? []).filter((horario) => !horario.reservaId && new Date(horario.inicio) > new Date());
  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6 sm:p-8">
      <h1 className="text-2xl font-semibold">Agenda</h1>
      <form className="space-y-4 rounded-xl border border-stone-200 bg-white p-5" onSubmit={(evento) => {
        evento.preventDefault();
        const formulario = evento.currentTarget;
        const campos = new FormData(formulario);
        criar.mutate({
          recurso: String(campos.get("recurso")), inicioLocal: String(campos.get("inicio")), duracao: Number(campos.get("duracao")),
        }, { onSuccess: () => formulario.reset() });
      }}>
        <h2 className="font-medium">Abrir horário</h2>
        <div className="grid gap-3 md:grid-cols-[1fr_1fr_9rem]">
          <label><span className="rotulo">Recurso ou serviço</span><input className="campo" required name="recurso" maxLength={100} /></label>
          <label><span className="rotulo">Início ({fuso})</span><input className="campo" type="datetime-local" name="inicio" required /></label>
          <label><span className="rotulo">Duração (min)</span><input className="campo" type="number" name="duracao" min={5} max={480} defaultValue={30} required /></label>
        </div>
        <button className="botao" disabled={criar.isPending}>Abrir horário</button>
        {criar.error && <p className="text-sm text-red-600" role="alert">{criar.error.message}</p>}
      </form>
      <section className="space-y-3">
        <h2 className="font-medium">Próximos horários</h2>
        {isPending && <Esqueleto linhas={4} rotulo="Carregando agenda" />}
        {(error || alterar.error) && <p className="text-sm text-red-600" role="alert">{(error || alterar.error)?.message}</p>}
        {data?.length === 0 && <p className="text-sm text-stone-500">Nenhum horário aberto.</p>}
        {data?.map((horario) => (
          <article key={horario.id} className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-stone-200 bg-white p-4">
            <div>
              <h3 className="font-medium">{horario.recurso}</h3>
              <p className="text-sm text-stone-600">{formato.formatRange(new Date(horario.inicio), new Date(horario.fim))}</p>
              <p className="text-sm text-stone-500">{horario.contato ? `Reservado para ${horario.contato}` : "Disponível"}</p>
            </div>
            {horario.reservaId ? (
              <div className="space-y-2">
                <form className="flex flex-wrap items-end gap-2" onSubmit={(evento) => {
                  evento.preventDefault();
                  const horarioId = Number(new FormData(evento.currentTarget).get("destino"));
                  if (horarioId) alterar.mutate({ rota: `/agenda/reservas/${horario.reservaId}`, horarioId });
                }}>
                  <label>
                    <span className="rotulo">Novo horário</span>
                    <select className="campo" name="destino" required defaultValue="">
                      <option value="">Selecione</option>
                      {livres.map((livre) => <option key={livre.id} value={livre.id}>{formato.format(new Date(livre.inicio))} · {livre.recurso}</option>)}
                    </select>
                  </label>
                  <button className="botao-leve" disabled={alterar.isPending || livres.length === 0}>Reagendar</button>
                </form>
                <button className="text-sm text-red-700" disabled={alterar.isPending} onClick={() => {
                  if (window.confirm("Cancelar esta reserva?")) alterar.mutate({ rota: `/agenda/reservas/${horario.reservaId}` });
                }}>Cancelar reserva</button>
              </div>
            ) : (
              <button className="botao-leve" disabled={alterar.isPending}
                onClick={() => alterar.mutate({ rota: `/agenda/horarios/${horario.id}` })}>Retirar horário</button>
            )}
          </article>
        ))}
      </section>
    </div>
  );
}
