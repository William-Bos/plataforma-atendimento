import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { definicao, resumo, saidasDoBloco, type DadosBloco, type TipoBloco } from "../../lib/fluxo";

export type DadosNo = { tipo: TipoBloco; dados: DadosBloco; problema?: boolean } & Record<string, unknown>;
export type NoFluxo = Node<DadosNo, "bloco">;

export default function NoBloco({ data, selected }: NodeProps<NoFluxo>) {
  const def = definicao(data.tipo);
  const saidas = saidasDoBloco(data.tipo, data.dados);
  return (
    <div className={`w-60 rounded-xl border bg-white shadow-sm ${selected ? "border-marca ring-2 ring-marca/30" : "border-stone-300"}`}>
      {data.tipo !== "inicio" && <Handle type="target" position={Position.Left} className="!h-3 !w-3 !border-2 !border-white !bg-stone-500" />}
      <div className={`rounded-t-xl px-3 py-1.5 text-xs font-semibold text-white ${def.cor}`}>{def.nome}</div>
      {data.tipo !== "inicio" && (
        <p className="line-clamp-3 whitespace-pre-wrap break-words px-3 py-2 text-xs text-stone-600">{resumo(data.tipo, data.dados) || "—"}</p>
      )}
      {data.tipo === "inicio" && <p className="px-3 py-2 text-xs text-stone-500">Onde a automação começa</p>}
      {saidas.map(([id, rotulo]) => (
        <div key={id} className="relative border-t border-stone-100 px-3 py-1 text-right text-[11px] text-stone-500">
          {rotulo || "seguinte"}
          <Handle id={id} type="source" position={Position.Right} className="!h-3 !w-3 !border-2 !border-white !bg-marca" />
        </div>
      ))}
    </div>
  );
}
