import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { usePode, type Permissao } from "../lib/permissoes";
import { api } from "../lib/api";
import { useEmpresa, useSessao } from "../lib/sessao";
import { useTempoReal } from "../lib/tempoReal";
import { aplicarTema, escuroAtivo } from "../lib/tema";
import type { Conversa, Presenca, Usuario } from "../lib/tipos";
import Avatar from "./Avatar";
import AvisoSessao from "./AvisoSessao";
import Elastico from "./Elastico";
import Icone, { type NomeIcone } from "./Icone";
import IconeTroca from "./IconeTroca";

const CORES_PRESENCA: Record<Presenca, string> = {
  ONLINE: "bg-emerald-500",
  AUSENTE: "bg-amber-400",
  OFFLINE: "bg-stone-300",
};
const NOMES_PRESENCA: Record<Presenca, string> = { ONLINE: "Disponível", AUSENTE: "Ausente", OFFLINE: "Offline" };

export default function Layout() {
  const { usuario, sair } = useSessao();
  const { data: empresa } = useEmpresa();
  const cliente = useQueryClient();
  const pode = usePode();
  const { pathname } = useLocation();
  const [escuro, setEscuro] = useState(escuroAtivo());
  const trocarTema = () => {
    aplicarTema(escuro ? "claro" : "escuro");
    setEscuro(!escuro);
  };
  useTempoReal(!!usuario);

  const { data: minhas = [] } = useQuery({
    queryKey: ["conversas", "minhas", ""],
    queryFn: () => api<Conversa[]>("/conversas?caixa=minhas"),
  });
  const naoLidas = minhas.reduce((t, c) => t + c.naoLidas, 0);

  const presenca = useMutation({
    mutationFn: (nova: Presenca) => api<Usuario>("/eu/presenca", { metodo: "PUT", corpo: { presenca: nova } }),
    onSuccess: (u) => cliente.setQueryData(["eu"], u),
  });

  if (!usuario) return null;
  const itens: { para: string; nome: string; icone: NomeIcone; precisa?: Permissao | Permissao[]; contador?: number; ativoSe?: (caminho: string) => boolean }[] = [
    { para: "/", nome: "Atendimento", icone: "conversas", contador: naoLidas },
    { para: "/automacoes", nome: "Automações", icone: "automacoes", precisa: "automacoes" },
    { para: "/contatos", nome: "Contatos", icone: "contatos" },
    { para: "/agenda", nome: "Agenda", icone: "agenda", precisa: "agenda" },
    { para: "/campanhas", nome: "Campanhas", icone: "campanhas", precisa: "campanhas" },
    { para: "/relatorios", nome: "Relatórios", icone: "relatorios", precisa: "relatorios" },
    { para: "/equipe/pessoas", nome: "Equipe", icone: "equipe", precisa: "equipe", ativoSe: (c) => c.startsWith("/equipe") && !c.startsWith("/equipe/filas") },
    { para: "/equipe/filas", nome: "Filas", icone: "fila", precisa: "equipe" },
    { para: "/configuracoes", nome: "Configurações", icone: "ajustes", precisa: ["configuracoes", "canais", "ia", "conhecimento", "integracoes", "respostas_rapidas"] },
    { para: "/testar", nome: "Testar como cliente", icone: "celular" },
    { para: "/primeiros-passos", nome: "Primeiros passos", icone: "passos", precisa: "configuracoes" },
  ];

  return (
    <div className="flex h-screen">
      <aside className="flex w-60 shrink-0 flex-col border-r border-stone-200 bg-white">
        {/* Marca da empresa: sem logo, mostra o espaço reservado para ela (quem configura clica e vai direto ao lugar de trocar). */}
        <NavLink
          to={pode("configuracoes") ? "/configuracoes/empresa" : "/"}
          title={pode("configuracoes") ? "Trocar logo e nome da empresa" : empresa?.nome}
          className="mx-3 mt-4 mb-3 flex items-center gap-3 rounded-xl px-2 py-2 outline-none transition-colors duration-500 hover:bg-stone-50 focus-visible:ring-2 focus-visible:ring-marca/40"
        >
          {empresa?.logoUrl ? (
            <img src={empresa.logoUrl} alt={`Logo de ${empresa.nome}`} className="h-10 w-10 shrink-0 rounded-lg object-contain" />
          ) : (
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg border-2 border-dashed border-stone-300 text-[9px] font-semibold uppercase tracking-wider text-stone-400">
              Logo
            </span>
          )}
          <span className="min-w-0 leading-tight">
            <span className="block truncate font-semibold">{empresa?.nome || "Nome da empresa"}</span>
            {!empresa?.logoUrl && pode("configuracoes") && <span className="block truncate text-xs text-stone-400">Adicionar logo</span>}
          </span>
        </NavLink>
        <nav className="flex-1 space-y-1 px-3">
          {itens
            .filter((i) => !i.precisa || [i.precisa].flat().some((p) => pode(p)))
            .map((i) => (
              <NavLink
                key={i.para}
                to={i.para}
                end={i.para === "/"}
                className={({ isActive }) =>
                  `item-menu flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-marca/40 ${(i.ativoSe ? i.ativoSe(pathname) : isActive) ? "bg-marca/10 font-medium text-marca" : "text-stone-600 hover:bg-marca/[0.07] hover:text-stone-900"}`
                }
              >
                <Icone nome={i.icone} />
                <span className="flex-1">{i.nome}</span>
                {!!i.contador && <span className="rounded-full bg-marca px-2 text-xs text-white">{i.contador}</span>}
              </NavLink>
            ))}
        </nav>
        <div className="border-t border-stone-200 p-4">
          <div className="flex items-center gap-3">
            <NavLink to="/conta" className="flex min-w-0 flex-1 items-center gap-3 rounded-lg" title="Minha conta e segurança">
            <Avatar nome={usuario.nome} />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{usuario.nome}</p>
              <p className="text-xs text-stone-500">{usuario.perfil === "GESTOR" ? "Administrador" : (usuario.papelNome ?? "Atendimento")}</p>
            </div>
            </NavLink>
            <button onClick={sair} className="alvo text-stone-400 hover:bg-stone-100" title="Sair" aria-label="Sair">
              <Icone nome="sair" className="h-4 w-4" />
            </button>
          </div>
          <div className="mt-3 flex items-center gap-2">
          <label className="flex min-w-0 flex-1 items-center gap-2 rounded-lg border border-stone-200 px-2 py-1.5 text-sm">
            <span className={`h-2.5 w-2.5 rounded-full ${CORES_PRESENCA[usuario.presenca]}`} />
            <select
              className="flex-1 bg-transparent outline-none"
              value={usuario.presenca}
              onChange={(e) => presenca.mutate(e.target.value as Presenca)}
            >
              {(Object.keys(NOMES_PRESENCA) as Presenca[]).map((p) => (
                <option key={p} value={p}>
                  {NOMES_PRESENCA[p]}
                </option>
              ))}
            </select>
          </label>
          <button onClick={trocarTema} className="alvo shrink-0 border border-stone-200 text-stone-500 hover:bg-stone-100 hover:text-marca" title={escuro ? "Usar modo claro" : "Usar modo escuro"} aria-label={escuro ? "Usar modo claro" : "Usar modo escuro"}>
              <IconeTroca nome="lua" alternativo="sol" ativo={escuro} className="h-4 w-4" />
          </button>
          </div>
        </div>
      </aside>
      <Elastico className="min-w-0 flex-1 overflow-auto">
        <Outlet />
      </Elastico>
      <AvisoSessao minutos={usuario.sessaoMinutos ?? empresa?.inatividadeMinutos ?? 30} />
    </div>
  );
}
