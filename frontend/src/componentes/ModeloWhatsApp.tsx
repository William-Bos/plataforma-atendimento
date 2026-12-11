import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../lib/api";
import Modal from "./Modal";

type Modelo = { nome: string; idioma: string; texto: string; parametros: number };

export default function ModeloWhatsApp({ conversaId, aoFechar }: { conversaId: number; aoFechar: () => void }) {
  const cliente = useQueryClient();
  const rota = `/conversas/${conversaId}/modelos-oficial`;
  const [selecao, setSelecao] = useState(-1);
  const { data = [], isPending, error } = useQuery({
    queryKey: ["modelos-oficial", conversaId], queryFn: () => api<Modelo[]>(rota),
  });
  const modelo = data[selecao];
  const enviar = useMutation({
    mutationFn: (corpo: { nome: string; idioma: string; valores: string[] }) => api(rota, { corpo }),
    onSuccess: () => {
      cliente.invalidateQueries({ queryKey: ["mensagens", conversaId] });
      cliente.invalidateQueries({ queryKey: ["conversas"] });
      aoFechar();
    },
  });
  return (
    <Modal titulo="Enviar modelo do WhatsApp" aoFechar={aoFechar}>
      {isPending && <p role="status" className="text-sm text-stone-600">Consultando os modelos aprovados…</p>}
      {error && <p role="alert" className="text-sm text-red-600">{error.message}</p>}
      {!isPending && !error && data.length === 0 && <p className="text-sm text-stone-600">Nenhum modelo de texto aprovado disponível.</p>}
      {data.length > 0 && (
        <form className="space-y-3" onSubmit={(evento) => {
          evento.preventDefault();
          if (!modelo) return;
          const campos = new FormData(evento.currentTarget);
          enviar.mutate({ nome: modelo.nome, idioma: modelo.idioma, valores: campos.getAll("valor").map(String) });
        }}>
          <label className="block">
            <span className="rotulo">Modelo aprovado</span>
            <select className="campo" value={selecao} onChange={(evento) => setSelecao(Number(evento.target.value))}>
              <option value="-1">Selecione</option>
              {data.map((item, i) => <option key={item.nome + item.idioma} value={i}>{item.nome} ({item.idioma})</option>)}
            </select>
          </label>
          {modelo && (
            <div className="max-h-72 space-y-2 overflow-auto" key={selecao}>
              <p className="whitespace-pre-wrap rounded-lg bg-stone-50 p-3 text-sm">{modelo.texto}</p>
              {Array.from({ length: modelo.parametros }, (_, i) => (
                <label className="block" key={i}>
                  <span className="rotulo">Parâmetro {i + 1}</span>
                  <input className="campo" name="valor" required maxLength={800} />
                </label>
              ))}
            </div>
          )}
          <button className="botao" disabled={!modelo || enviar.isPending}>Enviar modelo</button>
          {enviar.error && <p className="text-sm text-red-600" role="alert">{enviar.error.message}</p>}
        </form>
      )}
    </Modal>
  );
}
