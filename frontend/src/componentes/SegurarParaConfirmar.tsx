import { useRef, useState, type ReactNode } from "react";

/** Segurar para confirmar: em ações que não têm volta, a pessoa segura o botão até a barra encher.
 *  Soltar antes cancela (a barra volta com mola). Funciona com mouse, dedo e teclado (segurar Enter ou espaço). */
export default function SegurarParaConfirmar({ aoConfirmar, children, tempo = 1200, className = "", desativado = false }: {
  aoConfirmar: () => void;
  children: ReactNode;
  tempo?: number;
  className?: string;
  desativado?: boolean;
}) {
  const [segurando, setSegurando] = useState(false);
  const timer = useRef<number>(0);
  const comecar = () => {
    if (desativado || timer.current) return;
    setSegurando(true);
    timer.current = window.setTimeout(() => {
      timer.current = 0;
      setSegurando(false);
      aoConfirmar();
    }, tempo);
  };
  const parar = () => {
    window.clearTimeout(timer.current);
    timer.current = 0;
    setSegurando(false);
  };
  return (
    <button
      type="button"
      disabled={desativado}
      onPointerDown={comecar}
      onPointerUp={parar}
      onPointerLeave={parar}
      onPointerCancel={parar}
      onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && !e.repeat && (e.preventDefault(), comecar())}
      onKeyUp={(e) => (e.key === "Enter" || e.key === " ") && parar()}
      onContextMenu={(e) => e.preventDefault()}
      className={`segurar relative isolate overflow-hidden select-none ${segurando ? "segurando" : ""} ${className}`}
      style={{ ["--tempo" as string]: `${tempo}ms` }}
    >
      <span aria-hidden="true" className="segurar-barra absolute inset-y-0 left-0 -z-10 w-full bg-current opacity-15" />
      {children}
      <span className="sr-only"> (segure para confirmar)</span>
    </button>
  );
}
