import Icone from "./Icone";

/** Confirmação de sucesso: o ícone entra com um pulso que se expande e some (reforça "deu certo" sem atrapalhar). */
export default function Confirmado({ texto = "Salvo" }: { texto?: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-2 text-sm font-medium text-emerald-700">
      <span className="pulso-sucesso relative grid h-6 w-6 place-items-center rounded-full bg-emerald-100">
        <Icone nome="ok" className="h-4 w-4" />
      </span>
      {texto}
    </span>
  );
}
