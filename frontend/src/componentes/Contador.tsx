/** Contador que estica: quando o número muda, a bolinha estica para o lado e volta com mola. */
export default function Contador({ valor, className = "" }: { valor: number; className?: string }) {
  return (
    <span key={valor} className={`contador-esticar inline-block rounded-full px-2 text-xs tabular-nums ${className}`}>
      {valor}
    </span>
  );
}
