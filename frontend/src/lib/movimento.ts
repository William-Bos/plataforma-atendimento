import { useEffect, useRef, useState } from "react";

/** Quem pediu menos movimento no sistema não recebe animações extras. */
export const poucoMovimento = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Botão magnético: o botão principal é "puxado" alguns pixels na direção do mouse e volta com mola ao sair. */
export function ativarMagnetismo() {
  const FORCA = 0.18;
  const MAXIMO = 5;
  document.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse" || poucoMovimento()) return;
    const botao = (e.target as HTMLElement).closest?.<HTMLElement>(".botao:not(:disabled)");
    if (!botao) return;
    const r = botao.getBoundingClientRect();
    const dx = Math.max(-MAXIMO, Math.min(MAXIMO, (e.clientX - (r.left + r.width / 2)) * FORCA));
    const dy = Math.max(-MAXIMO, Math.min(MAXIMO, (e.clientY - (r.top + r.height / 2)) * FORCA));
    botao.style.setProperty("--mx", `${dx}px`);
    botao.style.setProperty("--my", `${dy}px`);
  });
  document.addEventListener("pointerout", (e) => {
    const botao = (e.target as HTMLElement).closest?.<HTMLElement>(".botao");
    if (botao && !botao.contains(e.relatedTarget as Node)) {
      botao.style.removeProperty("--mx");
      botao.style.removeProperty("--my");
    }
  });
}

/** Número que "corre" até o valor novo, passando um pouquinho e voltando (mola). */
export function useNumeroAnimado(alvo: number, duracao = 900) {
  const [valor, setValor] = useState(poucoMovimento() ? alvo : 0);
  const atual = useRef(valor);
  useEffect(() => {
    if (poucoMovimento()) {
      setValor(alvo);
      return;
    }
    const inicio = atual.current;
    const t0 = performance.now();
    let quadro = 0;
    const passo = (agora: number) => {
      const t = Math.min(1, (agora - t0) / duracao);
      const c = 1.4; // leve passada do ponto
      const k = 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2;
      atual.current = inicio + (alvo - inicio) * k;
      setValor(atual.current);
      if (t < 1) quadro = requestAnimationFrame(passo);
    };
    quadro = requestAnimationFrame(passo);
    return () => cancelAnimationFrame(quadro);
  }, [alvo, duracao]);
  return valor;
}
