import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Confirmado from "./Confirmado";
import { api } from "../lib/api";

export default function MemoriaContatoIA({ conversaId }: { conversaId: number }) {
  const caminho = `/conversas/${conversaId}/memoria-ia`;
  const cliente = useQueryClient();
  const chave = ["memoria-contato-ia", conversaId];
  const { data, error } = useQuery({ queryKey: chave, queryFn: () => api<{ texto: string }>(caminho) });
  const salvar = useMutation({
    mutationFn: (texto: string) => api<{ texto: string }>(caminho, { metodo: "PUT", corpo: { texto } }),
    onSuccess: (dados) => cliente.setQueryData(chave, dados),
  });
  if (error) return <p className="text-xs text-red-600" role="alert">{error.message}</p>;
  if (!data) return null;
  return (
    <form className="space-y-2" onSubmit={(evento) => {
      evento.preventDefault();
      salvar.mutate(String(new FormData(evento.currentTarget).get("memoria")));
    }}>
      <label className="block">
        <span className="rotulo">Memória do contato para IA</span>
        <textarea className="campo" name="memoria" rows={3} maxLength={4000} defaultValue={data.texto}
          placeholder="Informações úteis para os próximos atendimentos deste contato" />
      </label>
      <button className="botao-leve" disabled={salvar.isPending}>Salvar memória</button>
      {salvar.isSuccess && <Confirmado texto="Memória salva." />}
      {salvar.error && <p className="text-xs text-red-600" role="alert">{salvar.error.message}</p>}
    </form>
  );
}
