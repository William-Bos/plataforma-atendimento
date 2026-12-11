import { useLayoutEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";

type Opcao<T extends string> = { id: T; rotulo: ReactNode };
type Caixa = { x: number; largura: number };

/** Abas com uma "pílula" que desliza até a aba escolhida (com leve efeito de mola)
 *  e que dá para arrastar com o mouse ou o dedo: ao soltar, fica na aba mais próxima. */
export function AbasDeslizantes<T extends string>({ opcoes, valor, aoMudar, rotulo }: {
  opcoes: Opcao<T>[];
  valor: T;
  aoMudar: (id: T) => void;
  rotulo: string;
}) {
  const caixaRef = useRef<HTMLDivElement>(null);
  const botoes = useRef(new Map<T, HTMLButtonElement>());
  const [pilula, setPilula] = useState<Caixa | null>(null);
  const [arraste, setArraste] = useState<{ inicio: number; base: number; dx: number } | null>(null);
  const arrastou = useRef(false);

  useLayoutEffect(() => {
    const medir = () => {
      const botao = botoes.current.get(valor);
      if (botao) setPilula({ x: botao.offsetLeft, largura: botao.offsetWidth });
    };
    medir();
    const observador = new ResizeObserver(medir);
    if (caixaRef.current) observador.observe(caixaRef.current);
    return () => observador.disconnect();
  }, [valor, opcoes.length]);

  const limites = () => {
    const lista = [...botoes.current.values()];
    return { min: lista[0]?.offsetLeft ?? 0, max: Math.max(...lista.map((b) => b.offsetLeft + b.offsetWidth)) };
  };

  function descer(e: PointerEvent<HTMLDivElement>) {
    if (!pilula || e.button !== 0) return;
    arrastou.current = false;
    setArraste({ inicio: e.clientX, base: pilula.x, dx: 0 });
  }
  function mover(e: PointerEvent<HTMLDivElement>) {
    if (!arraste || !pilula) return;
    const dx = e.clientX - arraste.inicio;
    if (!arrastou.current && Math.abs(dx) < 5) return;
    if (!arrastou.current) e.currentTarget.setPointerCapture(e.pointerId);
    arrastou.current = true;
    const { min, max } = limites();
    const x = Math.min(Math.max(arraste.base + dx, min), max - pilula.largura);
    setArraste({ ...arraste, dx: x - arraste.base });
  }
  function soltar() {
    if (arraste && arrastou.current && pilula) {
      const centro = arraste.base + arraste.dx + pilula.largura / 2;
      let melhor = valor;
      let distancia = Infinity;
      botoes.current.forEach((b, id) => {
        const d = Math.abs(b.offsetLeft + b.offsetWidth / 2 - centro);
        if (d < distancia) [melhor, distancia] = [id, d];
      });
      aoMudar(melhor);
    }
    setArraste(null);
  }
  function teclado(e: KeyboardEvent) {
    const i = opcoes.findIndex((o) => o.id === valor);
    const proxima = e.key === "ArrowRight" ? opcoes[i + 1] : e.key === "ArrowLeft" ? opcoes[i - 1] : undefined;
    if (proxima) {
      e.preventDefault();
      aoMudar(proxima.id);
      botoes.current.get(proxima.id)?.focus();
    }
  }

  const x = pilula ? pilula.x + (arraste && arrastou.current ? arraste.dx : 0) : 0;
  const arrastando = !!arraste && arrastou.current;
  return (
    <div
      ref={caixaRef}
      role="tablist"
      aria-label={rotulo}
      onPointerDown={descer}
      onPointerMove={mover}
      onPointerUp={soltar}
      onPointerCancel={soltar}
      onKeyDown={teclado}
      className={`relative flex touch-pan-y select-none rounded-lg bg-stone-100 p-1 ${arrastando ? "cursor-grabbing" : ""}`}
    >
      {pilula && (
        <span
          aria-hidden="true"
          className={`pilula-aba absolute top-1 bottom-1 left-0 rounded-md bg-white shadow-sm ${arrastando ? "arrastando" : ""}`}
          style={{ width: pilula.largura, transform: `translateX(${x}px)` }}
        />
      )}
      {opcoes.map((o) => (
        <button
          key={o.id}
          ref={(el) => {
            if (el) botoes.current.set(o.id, el);
            else botoes.current.delete(o.id);
          }}
          role="tab"
          type="button"
          tabIndex={o.id === valor ? 0 : -1}
          aria-selected={o.id === valor}
          onClick={() => {
            if (!arrastou.current) aoMudar(o.id);
          }}
          className={`aba-deslizante relative z-10 flex flex-1 items-center justify-center gap-1 rounded-md px-2 py-1.5 text-xs font-medium ${o.id === valor ? "text-stone-900" : "text-stone-500 hover:text-stone-800"}`}
        >
          {o.rotulo}
        </button>
      ))}
    </div>
  );
}

/** Mede um item do menu (posição vertical e altura) para os indicadores que deslizam. */
export function medirItem(el: Element | null | undefined, lista: HTMLElement | null) {
  if (!el || !lista) return null;
  const a = (el as HTMLElement).getBoundingClientRect();
  const b = lista.getBoundingClientRect();
  return { y: a.top - b.top + lista.scrollTop, altura: a.height };
}
