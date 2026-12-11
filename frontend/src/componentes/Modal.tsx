import { useEffect, useRef, useState, type PointerEvent, type ReactNode } from "react";
import Icone from "./Icone";

/** Janela por cima da tela: entra com mola, fundo desfocado (foco por etapas), fecha com Esc,
 *  clicando fora ou arrastando para baixo pela barrinha do topo (drag-to-dismiss). */
export default function Modal({ titulo, aoFechar, children }: { titulo: string; aoFechar: () => void; children: ReactNode }) {
  const [saindo, setSaindo] = useState(false);
  const [arraste, setArraste] = useState<{ inicio: number; dy: number; t0: number } | null>(null);
  const fechou = useRef(false);

  const fechar = () => {
    if (fechou.current) return;
    fechou.current = true;
    setSaindo(true);
    window.setTimeout(aoFechar, 220);
  };

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => e.key === "Escape" && fechar();
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  });

  function descer(e: PointerEvent<HTMLDivElement>) {
    if ((e.target as HTMLElement).closest("button")) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    setArraste({ inicio: e.clientY, dy: 0, t0: performance.now() });
  }
  function mover(e: PointerEvent<HTMLDivElement>) {
    if (!arraste) return;
    const dy = e.clientY - arraste.inicio;
    // Para cima resiste (elástico); para baixo acompanha o dedo.
    setArraste({ ...arraste, dy: dy < 0 ? dy / 4 : dy });
  }
  function soltar() {
    if (!arraste) return;
    const velocidade = arraste.dy / Math.max(1, performance.now() - arraste.t0);
    if (arraste.dy > 120 || velocidade > 0.6) fechar();
    setArraste(null);
  }

  const dy = arraste?.dy ?? 0;
  return (
    <div
      className={`fundo-modal fixed inset-0 z-50 grid place-items-center bg-stone-900/40 p-4 ${saindo ? "saindo" : ""}`}
      style={{ opacity: arraste ? Math.max(0.3, 1 - dy / 400) : undefined }}
      onClick={fechar}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={titulo}
        className={`janela-modal w-full max-w-lg rounded-2xl bg-white px-6 pb-6 shadow-xl ${saindo ? "saindo" : ""} ${arraste ? "arrastando" : ""}`}
        style={{ transform: dy ? `translateY(${dy}px)` : undefined }}
        onClick={(e) => e.stopPropagation()}
      >
        <div
          className="-mx-6 mb-2 flex cursor-grab touch-none flex-col px-6 pt-2 active:cursor-grabbing"
          onPointerDown={descer}
          onPointerMove={mover}
          onPointerUp={soltar}
          onPointerCancel={soltar}
        >
          <span aria-hidden="true" className="mx-auto mb-2 h-1 w-10 rounded-full bg-stone-300" />
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold">{titulo}</h2>
            <button type="button" onClick={fechar} className="alvo -mr-2 text-stone-400 hover:bg-stone-100" aria-label="Fechar">
              <Icone nome="fechar" />
            </button>
          </div>
        </div>
        {children}
      </div>
    </div>
  );
}
