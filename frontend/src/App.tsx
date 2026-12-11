import { useQuery } from "@tanstack/react-query";
import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./componentes/Layout";
import { api } from "./lib/api";
import { useEmpresa, useSessao } from "./lib/sessao";
import AgendaPage from "./paginas/AgendaPage";
import AutomacoesPage from "./paginas/AutomacoesPage";
import EditorFluxoPage from "./paginas/EditorFluxoPage";
import AtendimentoPage from "./paginas/AtendimentoPage";
import CampanhasPage from "./paginas/CampanhasPage";
import ConfiguracoesPage from "./paginas/ConfiguracoesPage";
import ContaPage from "./paginas/ContaPage";
import ContatosPage from "./paginas/ContatosPage";
import EquipePage from "./paginas/EquipePage";
import InstalacaoPage from "./paginas/InstalacaoPage";
import LoginPage from "./paginas/LoginPage";
import RelatoriosPage from "./paginas/RelatoriosPage";
import SimuladorPage from "./paginas/SimuladorPage";
import PrimeirosPassosPage from "./paginas/PrimeirosPassosPage";

export default function App() {
  const instalacao = useQuery({
    queryKey: ["instalacao"],
    queryFn: () => api<{ instalada: boolean; modelos: string[]; exigeCodigo?: boolean }>("/instalacao"),
  });
  useEmpresa();
  const { usuario, carregando } = useSessao();

  if (instalacao.isLoading || carregando) return <div className="grid h-screen place-items-center text-stone-400">Carregando…</div>;
  if (instalacao.data && !instalacao.data.instalada) return <InstalacaoPage exigeCodigo={!!instalacao.data.exigeCodigo} />;

  return (
    <Routes>
      <Route path="/login" element={usuario ? <Navigate to="/" replace /> : <LoginPage />} />
      <Route element={usuario ? <Layout /> : <Navigate to="/login" replace />}>
        <Route index element={<AtendimentoPage />} />
        <Route path="conversas/:id" element={<AtendimentoPage />} />
        <Route path="automacoes" element={<AutomacoesPage />} />
        <Route path="automacoes/:id" element={<EditorFluxoPage />} />
        <Route path="contatos" element={<ContatosPage />} />
        <Route path="agenda" element={<AgendaPage />} />
        <Route path="campanhas" element={<CampanhasPage />} />
        <Route path="relatorios" element={<RelatoriosPage />} />
        <Route path="equipe/:aba?" element={<EquipePage />} />
        <Route path="configuracoes/:secao?" element={<ConfiguracoesPage />} />
        <Route path="conta" element={<ContaPage />} />
        <Route path="testar" element={<SimuladorPage />} />
        <Route path="primeiros-passos" element={<PrimeirosPassosPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
