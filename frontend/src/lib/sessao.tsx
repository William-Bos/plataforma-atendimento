import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, type ReactNode } from "react";
import { api, salvarToken, tokenSalvo } from "./api";
import type { Empresa, Usuario } from "./tipos";

interface Sessao {
  usuario: Usuario | null;
  carregando: boolean;
  entrar: (token: string, usuario: Usuario) => void;
  sair: () => Promise<void>;
}

const Contexto = createContext<Sessao | null>(null);

export function ProvedorSessao({ children }: { children: ReactNode }) {
  const cliente = useQueryClient();
  const { data: usuario, isLoading } = useQuery({
    queryKey: ["eu"],
    queryFn: () => api<Usuario>("/eu"),
    enabled: !!tokenSalvo(),
    retry: false,
  });

  const valor: Sessao = {
    usuario: tokenSalvo() ? (usuario ?? null) : null,
    carregando: !!tokenSalvo() && isLoading,
    entrar(token, novo) {
      salvarToken(token);
      cliente.setQueryData(["eu"], novo);
    },
    async sair() {
      await api("/sair", { metodo: "POST" }).catch(() => undefined);
      salvarToken(null);
      cliente.clear();
      window.location.href = "/login";
    },
  };
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}

export function useSessao(): Sessao {
  const sessao = useContext(Contexto);
  if (!sessao) throw new Error("useSessao fora do ProvedorSessao");
  return sessao;
}

export function useEmpresa() {
  const consulta = useQuery({ queryKey: ["empresa"], queryFn: () => api<Empresa>("/empresa"), retry: false });
  const empresa = consulta.data;
  useEffect(() => {
    if (!empresa) return;
    document.documentElement.style.setProperty("--cor", empresa.corPrimaria);
    document.title = `${empresa.nome} · Atendimento`;
  }, [empresa]);
  return consulta;
}
