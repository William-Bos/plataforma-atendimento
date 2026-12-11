import Icone, { type NomeIcone } from "./Icone";

/** Troca de ícones com fade cruzado e desfoque: o antigo some borrando enquanto o novo entra nítido. */
export default function IconeTroca({ nome, alternativo, ativo, className = "h-5 w-5" }: { nome: NomeIcone; alternativo: NomeIcone; ativo: boolean; className?: string }) {
  const base = "col-start-1 row-start-1 transition-[opacity,filter,transform] duration-200 ease-out";
  return (
    <span className="inline-grid place-items-center">
      <span className={`${base} ${ativo ? "scale-75 opacity-0 blur-[3px]" : "scale-100 opacity-100 blur-0"}`}>
        <Icone nome={nome} className={className} />
      </span>
      <span className={`${base} ${ativo ? "scale-100 opacity-100 blur-0" : "scale-75 opacity-0 blur-[3px]"}`}>
        <Icone nome={alternativo} className={className} />
      </span>
    </span>
  );
}
