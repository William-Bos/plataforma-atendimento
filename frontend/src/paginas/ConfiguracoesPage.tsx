import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Esqueleto from "../componentes/Esqueleto";
import { useEffect, useState, type FormEvent } from "react";
import { Navigate, NavLink, useParams } from "react-router-dom";
import Icone, { type NomeIcone } from "../componentes/Icone";
import AprendizadoIA from "../componentes/AprendizadoIA";
import AssistentesIA from "../componentes/AssistentesIA";
import BaseConhecimento from "../componentes/BaseConhecimento";
import Integracoes from "../componentes/Integracoes";
import LicencaInstalacao from "../componentes/LicencaInstalacao";
import WhatsAppOficial from "../componentes/WhatsAppOficial";
import Confirmado from "../componentes/Confirmado";
import { api } from "../lib/api";
import { usePode, type Permissao } from "../lib/permissoes";
import type { Empresa, RespostaRapida } from "../lib/tipos";

const DIAS: [string, string][] = [
  ["seg", "Segunda"], ["ter", "Terça"], ["qua", "Quarta"], ["qui", "Quinta"], ["sex", "Sexta"], ["sab", "Sábado"], ["dom", "Domingo"],
];

type Secao = { id: string; nome: string; descricao: string; icone: NomeIcone; precisa: Permissao; grupo: string };

/* Uma área por assunto, como nos painéis de atendimento conhecidos: Empresa, Canais, IA, Integrações. */
const SECOES: Secao[] = [
  { id: "empresa", nome: "Empresa", descricao: "Marca, horário e mensagens automáticas", icone: "ajustes", precisa: "configuracoes", grupo: "Geral" },
  { id: "respostas", nome: "Respostas rápidas", descricao: "Textos prontos usados com /atalho", icone: "nota", precisa: "respostas_rapidas", grupo: "Geral" },
  { id: "modo-teste", nome: "Modo teste", descricao: "Responder só a números liberados", icone: "cadeado", precisa: "configuracoes", grupo: "Geral" },
  { id: "whatsapp", nome: "WhatsApp", descricao: "Conectar por QR Code ou pela API oficial", icone: "whatsapp", precisa: "canais", grupo: "Canais" },
  { id: "integracoes", nome: "Integrações", descricao: "Chaves de API e webhooks (n8n)", icone: "plugue", precisa: "integracoes", grupo: "Canais" },
  { id: "ia", nome: "Assistentes de IA", descricao: "Provedor, orientações e revisão das respostas", icone: "ia", precisa: "ia", grupo: "Inteligência artificial" },
  { id: "conhecimento", nome: "Base de conhecimento", descricao: "FAQ, documentos e sites que a IA consulta", icone: "livro", precisa: "conhecimento", grupo: "Inteligência artificial" },
  { id: "licenca", nome: "Licença", descricao: "Ativação e validade da instalação", icone: "chave", precisa: "canais", grupo: "Sistema" },
];

export default function ConfiguracoesPage() {
  const pode = usePode();
  const { secao } = useParams();
  const disponiveis = SECOES.filter((s) => pode(s.precisa));
  const atual = disponiveis.find((s) => s.id === secao);
  if (!disponiveis.length) return <Navigate to="/" replace />;
  if (!atual) return <Navigate to={`/configuracoes/${disponiveis[0].id}`} replace />;
  const grupos = [...new Set(disponiveis.map((s) => s.grupo))];

  return (
    <div className="flex min-h-full">
      <nav aria-label="Áreas de configuração" className="w-64 shrink-0 space-y-5 border-r border-stone-200 bg-white px-3 py-6">
        <h1 className="px-3 text-lg font-semibold">Configurações</h1>
        {grupos.map((grupo) => (
          <div key={grupo} className="space-y-1">
            <p className="px-3 text-[11px] font-semibold uppercase tracking-wide text-stone-400">{grupo}</p>
            {disponiveis.filter((s) => s.grupo === grupo).map((s) => (
              <NavLink
                key={s.id}
                to={`/configuracoes/${s.id}`}
                className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-marca/40 ${isActive ? "bg-marca/10 font-medium text-marca" : "text-stone-600 hover:bg-stone-100"}`}
              >
                <Icone nome={s.icone} className="h-4 w-4" />
                {s.nome}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div key={atual.id} className="surgir min-w-0 flex-1">
        <div className="mx-auto max-w-3xl space-y-6 p-8">
          <div>
            <h2 className="text-2xl font-semibold">{atual.nome}</h2>
            <p className="text-sm text-stone-500">{atual.descricao}</p>
          </div>
          {atual.id === "empresa" && <DadosEmpresa />}
          {atual.id === "respostas" && <RespostasRapidas />}
          {atual.id === "modo-teste" && <ModoTeste />}
          {atual.id === "whatsapp" && (
            <>
              <WhatsApp />
              <WhatsAppOficial />
            </>
          )}
          {atual.id === "integracoes" && <Integracoes />}
          {atual.id === "ia" && (
            <>
              <AssistentesIA />
              <AprendizadoIA />
            </>
          )}
          {atual.id === "conhecimento" && <BaseConhecimento />}
          {atual.id === "licenca" && <LicencaInstalacao />}
        </div>
      </div>
    </div>
  );
}

function DadosEmpresa() {
  const cliente = useQueryClient();
  const { data: empresa } = useQuery({ queryKey: ["empresa"], queryFn: () => api<Empresa>("/empresa") });
  const [dados, setDados] = useState<Empresa | null>(null);
  useEffect(() => {
    if (empresa) setDados(empresa);
  }, [empresa]);
  const salvar = useMutation({
    mutationFn: (corpo: Empresa) => api<Empresa>("/empresa", { metodo: "PUT", corpo }),
    onSuccess: (e) => cliente.setQueryData(["empresa"], e),
  });
  if (!dados) return null;

  function enviar(e: FormEvent) {
    e.preventDefault();
    if (dados) salvar.mutate(dados);
  }
  const mudarDia = (dia: string, faixa: [string, string] | null) => setDados({ ...dados, horario: { ...dados.horario, [dia]: faixa } });

  return (
      <form onSubmit={enviar} className="space-y-6 rounded-xl border border-stone-200 bg-white p-6">
        <h2 className="font-semibold">Marca</h2>
        <div className="grid gap-4 sm:grid-cols-[1fr_10rem]">
          <label className="block">
            <span className="rotulo">Nome da empresa</span>
            <input className="campo" value={dados.nome} onChange={(e) => setDados({ ...dados, nome: e.target.value })} required minLength={2} />
          </label>
          <label className="block">
            <span className="rotulo">Cor principal</span>
            <div className="flex items-center gap-2">
              <input type="color" className="h-10 w-12 cursor-pointer rounded border border-stone-300" value={dados.corPrimaria} onChange={(e) => setDados({ ...dados, corPrimaria: e.target.value })} />
              <input className="campo" value={dados.corPrimaria} onChange={(e) => setDados({ ...dados, corPrimaria: e.target.value })} pattern="^#[0-9a-fA-F]{6}$" />
            </div>
          </label>
        </div>
        <label className="block">
          <span className="rotulo">Endereço da logo (URL da imagem)</span>
          <input className="campo" value={dados.logoUrl ?? ""} onChange={(e) => setDados({ ...dados, logoUrl: e.target.value || null })} placeholder="https://…" />
        </label>

        <h2 className="pt-2 font-semibold">Horário de atendimento</h2>
        <div className="space-y-2">
          {DIAS.map(([dia, nome]) => {
            const faixa = dados.horario[dia] ?? null;
            return (
              <div key={dia} className="flex items-center gap-3 text-sm">
                <label className="flex w-28 shrink-0 items-center gap-2">
                  <input type="checkbox" checked={!!faixa} onChange={(e) => mudarDia(dia, e.target.checked ? ["08:00", "18:00"] : null)} />
                  {nome}
                </label>
                {faixa ? (
                  <>
                    <input type="time" className="campo w-36!" value={faixa[0]} onChange={(e) => mudarDia(dia, [e.target.value, faixa[1]])} />
                    <span className="text-stone-400">até</span>
                    <input type="time" className="campo w-36!" value={faixa[1]} onChange={(e) => mudarDia(dia, [faixa[0], e.target.value])} />
                  </>
                ) : (
                  <span className="text-stone-400">Fechado</span>
                )}
              </div>
            );
          })}
        </div>

        <h2 className="pt-2 font-semibold">Segurança das sessões</h2>
        <label className="block max-w-xs">
          <span className="rotulo">Sair sozinho após (minutos sem usar)</span>
          <input className="campo" type="number" min={5} max={480} value={dados.inatividadeMinutos} onChange={(e) => setDados({ ...dados, inatividadeMinutos: Number(e.target.value) })} />
          <span className="mt-1 block text-xs text-stone-500">Vale para todos. Na tela de cada pessoa dá para definir um tempo diferente.</span>
        </label>

        <h2 className="pt-2 font-semibold">Mensagens automáticas</h2>
        <label className="block">
          <span className="rotulo">Boas-vindas ({"{nome}"} vira o primeiro nome do cliente)</span>
          <textarea className="campo" rows={2} value={dados.mensagemBoasVindas} onChange={(e) => setDados({ ...dados, mensagemBoasVindas: e.target.value })} required />
        </label>
        <label className="block">
          <span className="rotulo">Fora do horário</span>
          <textarea className="campo" rows={2} value={dados.mensagemForaHorario} onChange={(e) => setDados({ ...dados, mensagemForaHorario: e.target.value })} required />
        </label>
        <div className="flex items-center gap-3">
          <button className="botao" disabled={salvar.isPending}>
            Salvar configurações
          </button>
          {salvar.isSuccess && <Confirmado />}
          {salvar.error && <span className="text-sm text-red-600">{salvar.error.message}</span>}
        </div>
      </form>
  );
}

const ESTADOS_WHATSAPP: Record<string, string> = {
  desconectado: "Desconectado",
  aguardando_qr: "Aguardando leitura do QR Code",
  conectado: "Conectado",
  conectando: "Conectando…",
  reconectando: "Reconectando…",
  fora_do_ar: "Serviço indisponível",
  numero_diferente: "Use o número já vinculado a esta instalação.",
};

type EstadoWhatsApp = { estado: string; conta?: string; qr?: string };

function WhatsApp() {
  const cliente = useQueryClient();
  const { data, error } = useQuery({
    queryKey: ["whatsapp"],
    queryFn: () => api<EstadoWhatsApp>("/conecta/estado"),
    refetchInterval: (consulta) => consulta.state.data?.estado === "indisponivel" ? false : 3000,
  });
  const parear = useMutation({
    mutationFn: () => api<EstadoWhatsApp>("/conecta/parear", { metodo: "POST" }),
    onSuccess: (estado) => cliente.setQueryData(["whatsapp"], estado),
  });
  if (!data && !error) return <Esqueleto rotulo="Carregando WhatsApp" />;
  const podeParear = data?.estado === "desconectado" || data?.estado === "numero_diferente";
  const conectado = data?.estado === "conectado";
  const cabecalho = (
    <div className="flex items-start justify-between gap-4">
      <div>
        <h3 className="font-semibold">WhatsApp por QR Code</h3>
        <p className="text-sm text-stone-500">Usa o número que já está no celular, lendo um QR Code (edição Conecta).</p>
      </div>
      {data && data.estado !== "indisponivel" && (
        <span role="status" className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-medium ${conectado ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-800"}`}>
          {ESTADOS_WHATSAPP[data.estado] ?? data.estado} {data.conta && `· +${data.conta}`}
        </span>
      )}
    </div>
  );
  if (data?.estado === "indisponivel") {
    return (
      <section className="space-y-3 rounded-xl border border-dashed border-stone-300 bg-white p-6">
        {cabecalho}
        <p className="text-sm text-stone-600">
          O serviço de QR Code não está ligado nesta instalação. Ele é ativado ao instalar com <code>CONECTA=1</code> (veja o README).
        </p>
      </section>
    );
  }

  return (
    <section className="space-y-5 rounded-xl border border-stone-200 bg-white p-6">
      {cabecalho}
      {!conectado && (
        <ol className="grid gap-3 text-sm sm:grid-cols-3">
          {["Clique em Conectar WhatsApp", "No celular: Aparelhos conectados → Conectar um aparelho", "Leia o QR Code que aparece aqui"].map((passo, i) => (
            <li key={passo} className="flex gap-3 rounded-lg bg-stone-50 p-3">
              <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-marca text-xs font-semibold text-white">{i + 1}</span>
              <span className="text-stone-600">{passo}</span>
            </li>
          ))}
        </ol>
      )}
      {podeParear && (
        <button className="botao" onClick={() => parear.mutate()} disabled={parear.isPending}>
          <Icone nome="whatsapp" className="h-4 w-4" /> Conectar WhatsApp
        </button>
      )}
      {data?.qr && (
        <div className="surgir inline-block rounded-2xl border border-stone-200 bg-white p-3">
          <img className="h-56 w-56" src={data.qr} alt="QR Code para conectar o WhatsApp" />
        </div>
      )}
      {(parear.error || error) && <p className="text-sm text-red-600">{(parear.error || error)?.message}</p>}
      {data && <AjustesWhatsApp />}
    </section>
  );
}

type AjustesConecta = { digitando: boolean; intervalo: number };

function AjustesWhatsApp() {
  const cliente = useQueryClient();
  const { data, error } = useQuery({
    queryKey: ["ajustes-conecta"],
    queryFn: () => api<AjustesConecta>("/conecta/ajustes"),
  });
  const salvar = useMutation({
    mutationFn: (corpo: AjustesConecta) => api<AjustesConecta>("/conecta/ajustes", { metodo: "PUT", corpo }),
    onSuccess: (ajustes) => cliente.setQueryData(["ajustes-conecta"], ajustes),
  });
  if (error) return <p role="alert" className="text-sm text-red-600">{error.message}</p>;
  if (!data) return null;
  return (
    <form className="space-y-3 border-t border-stone-200 pt-4" onSubmit={(evento) => {
      evento.preventDefault();
      const campos = new FormData(evento.currentTarget);
      salvar.mutate({ digitando: campos.has("digitando"), intervalo: Number(campos.get("intervalo")) });
    }}>
      <label className="flex items-center gap-2 text-sm">
        <input name="digitando" type="checkbox" defaultChecked={data.digitando} />
        Mostrar “digitando…” antes de enviar
      </label>
      <label className="block">
        <span className="rotulo">Intervalo mínimo entre envios (segundos)</span>
        <input name="intervalo" type="number" min={0} max={60} required defaultValue={data.intervalo} className="campo w-28" />
      </label>
      <div className="flex flex-wrap items-center gap-3">
        <button className="botao-leve" disabled={salvar.isPending}>Salvar envio</button>
        {salvar.isSuccess && <Confirmado texto="Salvo." />}
        {salvar.error && <span className="text-sm text-red-600" role="alert">{salvar.error.message}</span>}
      </div>
    </form>
  );
}

function RespostasRapidas() {
  const cliente = useQueryClient();
  const { data: respostas = [] } = useQuery({ queryKey: ["respostas-rapidas"], queryFn: () => api<RespostaRapida[]>("/respostas-rapidas") });
  const [nova, setNova] = useState({ atalho: "", texto: "" });
  const criar = useMutation({
    mutationFn: () => api("/respostas-rapidas", { corpo: nova }),
    onSuccess: () => {
      setNova({ atalho: "", texto: "" });
      cliente.invalidateQueries({ queryKey: ["respostas-rapidas"] });
    },
  });
  const apagar = useMutation({
    mutationFn: (id: number) => api(`/respostas-rapidas/${id}`, { metodo: "DELETE" }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["respostas-rapidas"] }),
  });

  return (
    <section className="space-y-4 rounded-xl border border-stone-200 bg-white p-6">
      <div>
        <h2 className="font-semibold">Respostas rápidas</h2>
        <p className="text-sm text-stone-500">Na conversa, digite / e o atalho para usar.</p>
      </div>
      <ul className="divide-y divide-stone-100">
        {respostas.map((r) => (
          <li key={r.id} className="flex items-start gap-3 py-2 text-sm">
            <span className="w-28 shrink-0 font-medium text-marca">/{r.atalho}</span>
            <span className="flex-1 text-stone-600">{r.texto}</span>
            <button className="text-xs text-stone-400 hover:text-red-600" onClick={() => apagar.mutate(r.id)}>
              Remover
            </button>
          </li>
        ))}
      </ul>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          criar.mutate();
        }}
      >
        <input className="campo w-36" placeholder="atalho" value={nova.atalho} onChange={(e) => setNova({ ...nova, atalho: e.target.value.replace(/\s/g, "") })} required />
        <input className="campo flex-1" placeholder="Texto da resposta" value={nova.texto} onChange={(e) => setNova({ ...nova, texto: e.target.value })} required />
        <button className="botao-leve">Adicionar</button>
      </form>
      {criar.error && <p className="text-sm text-red-600">{criar.error.message}</p>}
    </section>
  );
}

function ModoTeste() {
  const cliente = useQueryClient();
  const { data } = useQuery({ queryKey: ["modo-teste"], queryFn: () => api<{ ativo: boolean; numeros: string[] }>("/empresa/modo-teste") });
  const [ativo, setAtivo] = useState(false);
  const [numeros, setNumeros] = useState("");
  useEffect(() => {
    if (!data) return;
    setAtivo(data.ativo);
    setNumeros(data.numeros.join("\n"));
  }, [data]);
  const salvar = useMutation({
    mutationFn: () =>
      api<{ ativo: boolean; numeros: string[] }>("/empresa/modo-teste", {
        metodo: "PUT",
        corpo: { ativo, numeros: numeros.split(/[\n,;]/).map((n) => n.trim()).filter(Boolean) },
      }),
    onSuccess: (d) => cliente.setQueryData(["modo-teste"], d),
  });

  return (
    <section className={`space-y-4 rounded-xl border bg-white p-6 ${ativo ? "border-amber-300" : "border-stone-200"}`}>
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="font-semibold">Modo teste</h2>
          <p className="text-sm text-stone-500">
            Ligado, a plataforma só responde os números da lista. Mensagens de outros números são ignoradas e você continua respondendo essas pessoas pelo celular. Use para testar com seu número comercial só com conhecidos. O “Testar como cliente” funciona sempre.
          </p>
        </div>
        <label className="flex shrink-0 items-center gap-2 text-sm font-medium">
          <input type="checkbox" checked={ativo} onChange={(e) => setAtivo(e.target.checked)} />
          {ativo ? "Ligado" : "Desligado"}
        </label>
      </div>
      <label className="block">
        <span className="rotulo">Números liberados (um por linha, com DDD)</span>
        <textarea className="campo font-mono" rows={4} value={numeros} onChange={(e) => setNumeros(e.target.value)} placeholder={"(11) 98888-7777\n21 97777-6666"} />
      </label>
      <div className="flex items-center gap-3">
        <button className="botao" onClick={() => salvar.mutate()} disabled={salvar.isPending}>
          Salvar modo teste
        </button>
        {salvar.isSuccess && <Confirmado />}
        {salvar.error && <span className="text-sm text-red-600">{salvar.error.message}</span>}
      </div>
    </section>
  );
}
