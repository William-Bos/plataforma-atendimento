import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import "./index.css";
import { ProvedorSessao } from "./lib/sessao";
import { ativarMagnetismo } from "./lib/movimento";
import { aplicarTema } from "./lib/tema";

aplicarTema();
ativarMagnetismo();
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => aplicarTema());

const cliente = new QueryClient({ defaultOptions: { queries: { staleTime: 10_000, refetchOnWindowFocus: false } } });

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={cliente}>
      <BrowserRouter>
        <ProvedorSessao>
          <App />
        </ProvedorSessao>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
