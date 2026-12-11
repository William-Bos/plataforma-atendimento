import { useEffect, type ReactNode } from "react";
import Icone from "./Icone";

/** Janela por cima da tela: fundo desfocado (foco por etapas), entra com animação curta e fecha com Esc. */
export default function Modal({ titulo, aoFechar, children }: { titulo: string; aoFechar: () => void; children: ReactNode }) {
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => e.key === "Escape" && aoFechar();
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [aoFechar]);

  return (
    <div className="fundo-modal fixed inset-0 z-50 grid place-items-center bg-stone-900/40 p-4" onClick={aoFechar}>
      <div role="dialog" aria-modal="true" aria-label={titulo} className="surgir w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{titulo}</h2>
          <button type="button" onClick={aoFechar} className="alvo -mr-2 text-stone-400 hover:bg-stone-100" aria-label="Fechar">
            <Icone nome="fechar" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
