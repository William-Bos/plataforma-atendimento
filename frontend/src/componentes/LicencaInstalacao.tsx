import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";

type Licenca = {
  estado: "desativada" | "pendente" | "ativa" | "vencida" | "invalida";
  instalacao: string;
  venceEm: string | null;
  edicoes: ("conecta" | "oficial")[];
};
const ESTADOS: Record<Licenca["estado"], string> = {
  desativada: "",
  pendente: "Aguardando ativação",
  ativa: "Ativa",
  vencida: "Vencida",
  invalida: "Inválida",
};
const EDICOES = { conecta: "Conecta", oficial: "Oficial" };

export default function LicencaInstalacao() {
  const cliente = useQueryClient();
  const { data, error } = useQuery({ queryKey: ["licenca"], queryFn: () => api<Licenca>("/licenca") });
  const ativar = useMutation({
    mutationFn: (codigo: string) => api<Licenca>("/licenca", { metodo: "PUT", corpo: { codigo } }),
    onSuccess: (licenca) => cliente.setQueryData(["licenca"], licenca),
  });
  if (error) return <p role="alert" className="text-sm text-red-600">{error.message}</p>;
  if (!data || data.estado === "desativada") return null;
  const exibicao = data.venceEm?.split("-").reverse().join("/");
  return (
    <section className="space-y-4 rounded-xl border border-stone-200 bg-white p-6">
      <h2 className="font-semibold">Licença</h2>
      <div className="space-y-1 text-sm text-stone-600" role="status">
        <p>{ESTADOS[data.estado]}{data.edicoes.length > 0 && ` · ${data.edicoes.map((edicao) => EDICOES[edicao]).join(" e ")}`}</p>
        {exibicao && <p>Validade até {exibicao}</p>}
      </div>
      <label className="block">
        <span className="rotulo">Identificador da instalação</span>
        <input className="campo font-mono" value={data.instalacao} readOnly onFocus={(evento) => evento.currentTarget.select()} />
      </label>
      <form className="space-y-3" onSubmit={(evento) => {
        evento.preventDefault();
        const formulario = evento.currentTarget;
        ativar.mutate(String(new FormData(formulario).get("codigo")), { onSuccess: () => formulario.reset() });
      }}>
        <label className="block">
          <span className="rotulo">Código recebido do emissor</span>
          <textarea className="campo" name="codigo" rows={2} maxLength={4096} required />
        </label>
        <button className="botao" disabled={ativar.isPending}>{data.estado === "ativa" ? "Renovar licença" : "Ativar licença"}</button>
        {ativar.error && <p role="alert" className="text-sm text-red-600">{ativar.error.message}</p>}
      </form>
    </section>
  );
}
