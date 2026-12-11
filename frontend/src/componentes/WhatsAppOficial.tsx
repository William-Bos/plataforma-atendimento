import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Confirmado from "./Confirmado";
import { api } from "../lib/api";

type Dados = { disponivel: boolean; numeroId: string | null; contaId: string | null; temToken: boolean };
const ROTA = "/oficial/configuracao";

export default function WhatsAppOficial() {
  const cliente = useQueryClient();
  const { data, error } = useQuery({ queryKey: ["oficial"], queryFn: () => api<Dados>(ROTA) });
  const salvar = useMutation({
    mutationFn: (corpo: { numeroId: string; contaId: string; token?: string }) => api<Dados>(ROTA, { metodo: "PUT", corpo }),
    onSuccess: (dados) => cliente.setQueryData(["oficial"], dados),
  });
  if (error) return <p className="text-sm text-red-600" role="alert">{error.message}</p>;
  if (!data?.disponivel) return null;
  return (
    <section className="space-y-3 rounded-xl border border-stone-200 bg-white p-6">
      <h2 className="font-semibold">WhatsApp Oficial</h2>
      <label className="block">
        <span className="rotulo">Endereço do webhook para cadastrar na Meta</span>
        <input className="campo" value={window.location.origin + "/api/oficial/webhook"} readOnly onFocus={(evento) => evento.currentTarget.select()} />
      </label>
      <form className="space-y-3" onSubmit={(evento) => {
        evento.preventDefault();
        const formulario = evento.currentTarget;
        const campos = new FormData(formulario);
        const token = String(campos.get("token")).trim();
        salvar.mutate({
          numeroId: String(campos.get("numeroId")), contaId: String(campos.get("contaId")), ...(token ? { token } : {}),
        }, {
          onSuccess: () => {
            const entrada = formulario.elements.namedItem("token");
            if (entrada instanceof HTMLInputElement) entrada.value = "";
          },
        });
      }}>
        <div className="grid gap-3 sm:grid-cols-2">
          <label><span className="rotulo">ID do número de telefone</span><input className="campo" name="numeroId" inputMode="numeric" required pattern="[0-9]{5,22}" defaultValue={data.numeroId ?? ""} readOnly={!!data.numeroId} /></label>
          <label><span className="rotulo">ID da conta empresarial</span><input className="campo" name="contaId" inputMode="numeric" required pattern="[0-9]{5,22}" defaultValue={data.contaId ?? ""} readOnly={!!data.contaId} /></label>
        </div>
        <label className="block">
          <span className="rotulo">Token de acesso da Meta</span>
          <input className="campo" name="token" type="password" required={!data.temToken} maxLength={4096}
            autoComplete="new-password" placeholder={data.temToken ? "Token salvo" : undefined} />
        </label>
        <button className="botao" disabled={salvar.isPending}>Salvar conexão Oficial</button>
        {salvar.isSuccess && <Confirmado texto="Configuração salva." />}
        {salvar.error && <p className="text-sm text-red-600" role="alert">{salvar.error.message}</p>}
      </form>
    </section>
  );
}
