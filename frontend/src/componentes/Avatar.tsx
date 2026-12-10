import { iniciais } from "../lib/formatar";

export default function Avatar({ nome, tamanho = "h-9 w-9" }: { nome: string; tamanho?: string }) {
  return (
    <span className={`${tamanho} grid shrink-0 place-items-center rounded-full bg-marca/15 text-xs font-semibold text-marca`}>
      {iniciais(nome)}
    </span>
  );
}
