import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLayoutEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { usePode, type Permissao } from "../lib/permissoes";
import { api } from "../lib/api";
import { useEmpresa, useSessao } from "../lib/sessao";
import { useTempoReal } from "../lib/tempoReal";
import { aplicarTema, escuroAtivo } from "../lib/tema";
import type { Conversa, Presenca, Usuario } from "../lib/tipos";
import Avatar from "./Avatar";
import AvisoSessao from "./AvisoSessao";
import { medirItem } from "./Deslizante";
import Contador from "./Contador";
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
  const navRef = useRef<HTMLElement>(null);
  const [ativo, setAtivo] = useState<{ y: number; altura: number } | null>(null);
  const [sobre, setSobre] = useState<{ y: number; altura: number } | null>(null);
  useLayoutEffect(() => {
    const medir = () => {
      const m = medirItem(navRef.current?.querySelector(".item-menu.ativo"), navRef.current);
      setAtivo((antes) => (m && antes && m.y === antes.y && m.altura === antes.altura ? antes : m));
    };
    medir();
    window.addEventListener("resize", medir);
    return () => window.removeEventListener("resize", medir);
  });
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
      <aside className="barra-lateral flex w-60 shrink-0 flex-col border-r border-stone-200 bg-white">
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
        {/* Dois indicadores que deslizam entre os itens: o do item aberto e o do mouse (movimento, não só troca de cor). */}
        <nav
          ref={navRef}
          className="relative flex-1 space-y-1 px-3"
          onMouseOver={(e) => {
            const item = (e.target as HTMLElement).closest(".item-menu");
            const medida = medirItem(item, navRef.current);
            if (medida) setSobre(medida);
          }}
          onMouseLeave={() => setSobre(null)}
        >
          {ativo && <span aria-hidden="true" className="indicador-menu absolute right-3 left-3 rounded-lg bg-marca/10" style={{ height: ativo.altura, transform: `translateY(${ativo.y}px)` }} />}
          <span
            aria-hidden="true"
            className="indicador-menu indicador-sobre absolute right-3 left-3 rounded-lg bg-stone-900/[0.05]"
            style={{ height: (sobre ?? ativo)?.altura ?? 0, transform: `translateY(${(sobre ?? ativo)?.y ?? 0}px)`, opacity: sobre ? 1 : 0 }}
          />
          {itens
            .filter((i) => !i.precisa || [i.precisa].flat().some((p) => pode(p)))
            .map((i) => (
              <NavLink
                key={i.para}
                to={i.para}
                end={i.para === "/"}
                viewTransition
                className={({ isActive }) =>
                  `item-menu relative z-10 flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-marca/40 ${(i.ativoSe ? i.ativoSe(pathname) : isActive) ? "ativo font-medium text-marca" : "text-stone-600 hover:text-stone-900"}`
                }
              >
                <Icone nome={i.icone} />
                <span className="flex-1">{i.nome}</span>
                {!!i.contador && <Contador valor={i.contador} className="bg-marca text-white" />}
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
      <Elastico className="conteudo-tela min-w-0 flex-1 overflow-auto">
        <Outlet />
      </Elastico>
      <AvisoSessao minutos={usuario.sessaoMinutos ?? empresa?.inatividadeMinutos ?? 30} />
    </div>
  );
}
