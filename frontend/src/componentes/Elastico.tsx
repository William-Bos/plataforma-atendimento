import { useEffect, useRef, type ReactNode } from "react";

/** Área rolável com efeito elástico ao passar do começo ou do fim (rubber band), como no iOS.
 *  Só mexe no visual com a roda do mouse/trackpad; respeita "reduzir movimento". */
export default function Elastico({ children, className = "", principal = true }: { children: ReactNode; className?: string; principal?: boolean }) {
  const area = useRef<HTMLDivElement>(null);
  const miolo = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = area.current;
    const dentro = miolo.current;
    if (!el || !dentro || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let puxao = 0;
    let solta: ReturnType<typeof setTimeout>;
    const aplicar = (px: number, suave: boolean) => {
      dentro.style.transition = suave ? "transform 380ms cubic-bezier(0.22, 1.2, 0.36, 1)" : "none";
      dentro.style.transform = px ? `translateY(${px}px)` : "";
    };
    const aoRolar = (e: WheelEvent) => {
      const noTopo = el.scrollTop <= 0 && e.deltaY < 0;
      const noFim = el.scrollTop + el.clientHeight >= el.scrollHeight - 1 && e.deltaY > 0;
      if (!noTopo && !noFim) return;
      // resistência: quanto mais puxa, menos anda (máximo ~28px)
      puxao = Math.max(-28, Math.min(28, puxao - e.deltaY * 0.12 * (1 - Math.abs(puxao) / 32)));
      aplicar(puxao, false);
      clearTimeout(solta);
      solta = setTimeout(() => {
        puxao = 0;
        aplicar(0, true);
      }, 90);
    };
    el.addEventListener("wheel", aoRolar, { passive: true });
    return () => {
      el.removeEventListener("wheel", aoRolar);
      clearTimeout(solta);
    };
  }, []);

  const Elemento = principal ? "main" : "div";
  return (
    <Elemento ref={area} className={`${className} overscroll-contain`}>
      <div ref={miolo} className="min-h-full will-change-transform">
        {children}
      </div>
    </Elemento>
  );
}
