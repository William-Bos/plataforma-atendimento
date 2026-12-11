/** Tema claro/escuro. Guarda a escolha no navegador; sem escolha, segue o sistema. */
export type Tema = "claro" | "escuro" | "sistema";
const CHAVE = "atendimento.tema";

export function temaSalvo(): Tema {
  const valor = localStorage.getItem(CHAVE);
  return valor === "claro" || valor === "escuro" ? valor : "sistema";
}

export function escuroAtivo(tema: Tema = temaSalvo()): boolean {
  return tema === "escuro" || (tema === "sistema" && window.matchMedia("(prefers-color-scheme: dark)").matches);
}

export function aplicarTema(tema: Tema = temaSalvo()) {
  if (tema === "sistema") localStorage.removeItem(CHAVE);
  else localStorage.setItem(CHAVE, tema);
  document.documentElement.classList.toggle("dark", escuroAtivo(tema));
}

import { useEffect, useState } from "react";

/** Acompanha o modo escuro (a classe "dark" no <html>), para componentes de terceiros como o editor de fluxos. */
export function useEscuro(): boolean {
  const [escuro, setEscuro] = useState(() => document.documentElement.classList.contains("dark"));
  useEffect(() => {
    const ob = new MutationObserver(() => setEscuro(document.documentElement.classList.contains("dark")));
    ob.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => ob.disconnect();
  }, []);
  return escuro;
}
