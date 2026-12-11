import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import AprendizadoIA from "../componentes/AprendizadoIA";
import AssistentesIA from "../componentes/AssistentesIA";
import BaseConhecimento from "../componentes/BaseConhecimento";
import Integracoes from "../componentes/Integracoes";
import LicencaInstalacao from "../componentes/LicencaInstalacao";
import WhatsAppOficial from "../componentes/WhatsAppOficial";
import Confirmado from "../componentes/Confirmado";
import { api } from "../lib/api";
import { usePode } from "../lib/permissoes";
import type { Empresa, RespostaRapida } from "../lib/tipos";

const DIAS: [string, string][] = [
  ["seg", "Segunda"], ["ter", "Terça"], ["qua", "Quarta"], ["qui", "Quinta"], ["sex", "Sexta"], ["sab", "Sábado"], ["dom", "Domingo"],
];

export default function ConfiguracoesPage() {
  const cliente = useQueryClient();
  const pode = usePode();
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
    <div className="mx-auto max-w-4xl space-y-8 p-8">
      <div>
        <h1 className="text-2xl font-semibold">Configurações</h1>
        <p className="text-sm text-stone-500">Marca, horário de atendimento e mensagens automáticas.</p>
      </div>
      {pode("configuracoes") && (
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
      )}
      {pode("configuracoes") && <ModoTeste />}
      {pode("canais") && (
        <>
          <LicencaInstalacao />
          <WhatsApp />
          <WhatsAppOficial />
        </>
      )}
      {pode("ia") && <AssistentesIA />}
      {pode("conhecimento") && <BaseConhecimento />}
      {pode("ia") && <AprendizadoIA />}
      {pode("canais") && <Integracoes />}
      {pode("configuracoes") && <RespostasRapidas />}
    </div>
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
  if (data?.estado === "indisponivel" || (!data && !error)) return null;
  const podeParear = data?.estado === "desconectado" || data?.estado === "numero_diferente";

  return (
    <section className="space-y-4 rounded-xl border border-stone-200 bg-white p-6">
      <div>
        <h2 className="font-semibold">WhatsApp</h2>
        <p className="text-sm text-stone-500" role="status">
          {data && ESTADOS_WHATSAPP[data.estado]} {data?.conta && `(+${data.conta})`}
        </p>
      </div>
      {podeParear && (
        <button className="botao" onClick={() => parear.mutate()} disabled={parear.isPending}>
          Conectar WhatsApp
        </button>
      )}
      {data?.qr && (
        <div className="space-y-2">
          <p className="text-sm text-stone-600">No celular, abra Aparelhos conectados → Conectar um aparelho e leia o código.</p>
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
        {salvar.isSuccess && <span className="text-sm text-emerald-700" role="status">Salvo.</span>}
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
