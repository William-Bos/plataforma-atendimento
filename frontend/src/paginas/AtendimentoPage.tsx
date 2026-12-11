import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import Avatar from "../componentes/Avatar";
import Confirmado from "../componentes/Confirmado";
import CopilotoIA from "../componentes/CopilotoIA";
import Elastico from "../componentes/Elastico";
import Icone from "../componentes/Icone";
import IconeTroca from "../componentes/IconeTroca";
import MemoriaContatoIA from "../componentes/MemoriaContatoIA";
import ModeloWhatsApp from "../componentes/ModeloWhatsApp";
import Modal from "../componentes/Modal";
import { api } from "../lib/api";
import { esperaDesde, hora, quando, telefone } from "../lib/formatar";
import { usePode } from "../lib/permissoes";
import { useSessao } from "../lib/sessao";
import type { Contato, Conversa, Estado, Fila, Mensagem, RespostaRapida, Usuario } from "../lib/tipos";

type Caixa = "minhas" | "fila" | "bot" | "todas" | "encerradas";
const VAZIO: Record<Caixa, string> = {
  minhas: "Você não tem conversas agora",
  fila: "Ninguém esperando na fila",
  bot: "Nenhuma conversa com o bot",
  todas: "Nenhuma conversa aberta",
  encerradas: "Nenhuma conversa encerrada",
};
const CAIXAS: { id: Caixa; nome: string }[] = [
  { id: "minhas", nome: "Minhas" },
  { id: "fila", nome: "Fila" },
  { id: "bot", nome: "Bot" },
  { id: "todas", nome: "Todas" },
  { id: "encerradas", nome: "Encerradas" },
];
const ESTADOS: Record<Estado, { nome: string; cor: string }> = {
  BOT: { nome: "Bot", cor: "bg-sky-100 text-sky-700" },
  FILA: { nome: "Na fila", cor: "bg-amber-100 text-amber-800" },
  HUMANO: { nome: "Em atendimento", cor: "bg-emerald-100 text-emerald-700" },
  ENCERRADA: { nome: "Encerrada", cor: "bg-stone-100 text-stone-500" },
};

export default function AtendimentoPage() {
  const { id } = useParams();
  const pode = usePode();
  const [caixa, setCaixa] = useState<Caixa>("minhas");
  const [busca, setBusca] = useState("");
  const navegar = useNavigate();
  const { data: conversas = [] } = useQuery({
    queryKey: ["conversas", caixa, busca],
    queryFn: () => api<Conversa[]>(`/conversas?caixa=${caixa}&busca=${encodeURIComponent(busca)}`),
  });
  const { data: filas = [] } = useQuery({ queryKey: ["filas"], queryFn: () => api<Fila[]>("/filas") });
  const { data: whatsapp } = useQuery({
    queryKey: ["whatsapp-atendimento"],
    queryFn: () => api<{ estado: string }>("/conecta/estado-atendimento"),
    refetchInterval: 5000,
  });
  const naFila = filas.reduce((t, f) => t + f.esperando, 0);
  const selecionada = id ? Number(id) : null;

  return (
    <div className="flex h-screen min-h-0 flex-col">
      {whatsapp && whatsapp.estado !== "conectado" && whatsapp.estado !== "indisponivel" && (
        <p role="status" className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-900">
          A conexão com o WhatsApp está indisponível. As respostas aguardam o retorno do canal.
        </p>
      )}
      <div className="flex min-h-0 flex-1">
        <section className="flex w-80 shrink-0 flex-col border-r border-stone-200 bg-white">
          <div className="space-y-3 border-b border-stone-200 p-4">
            <div className="flex items-center justify-between">
              <h1 className="text-lg font-semibold">Conversas</h1>
              <button
                type="button"
                onClick={() => setCaixa(caixa === "encerradas" ? "minhas" : "encerradas")}
                className={`rounded-md px-2 py-1.5 text-xs ${caixa === "encerradas" ? "bg-stone-200 font-medium text-stone-800" : "text-stone-500 hover:bg-stone-100"}`}
              >
                {caixa === "encerradas" ? "← Voltar às abertas" : "Encerradas"}
              </button>
            </div>
            <div className="flex items-center gap-2 rounded-lg bg-stone-100 px-3 py-2.5 text-sm focus-within:ring-2 focus-within:ring-marca/20">
              <Icone nome="busca" className="h-4 w-4 text-stone-400" />
              <input className="flex-1 bg-transparent outline-none" placeholder="Buscar nome ou telefone" value={busca} onChange={(e) => setBusca(e.target.value)} />
            </div>
            {caixa !== "encerradas" && (
              <div role="tablist" className="flex gap-1 rounded-lg bg-stone-100 p-1">
                {CAIXAS.filter((c) => c.id !== "encerradas" && (c.id !== "bot" || pode("conversas_todas"))).map((c) => (
                  <button
                    key={c.id}
                    role="tab"
                    aria-selected={caixa === c.id}
                    onClick={() => setCaixa(c.id)}
                    className={`flex flex-1 items-center justify-center gap-1 rounded-md px-2 py-1.5 text-xs font-medium transition-colors ${caixa === c.id ? "bg-white text-stone-900 shadow-sm" : "text-stone-500 hover:text-stone-800"}`}
                  >
                    {c.nome}
                    {c.id === "fila" && naFila > 0 && <span className="rounded-full bg-amber-100 px-1.5 text-[10px] text-amber-800">{naFila}</span>}
                  </button>
                ))}
              </div>
            )}
          </div>
          <Elastico principal={false} className="flex-1 overflow-auto">
          <ul>
            {conversas.length === 0 && (
              <li className="px-6 py-12 text-center">
                <span className="mx-auto mb-3 grid h-12 w-12 place-items-center rounded-full bg-stone-100 text-stone-400"><Icone nome="conversas" /></span>
                <p className="text-sm font-medium text-stone-600">{busca ? "Nada encontrado" : VAZIO[caixa]}</p>
                <p className="mt-1 text-xs text-stone-400">{busca ? "Tente outro nome ou número." : "As conversas aparecem aqui em tempo real."}</p>
              </li>
            )}
            {conversas.map((c) => (
              <li key={c.id}>
                <button
                  onClick={() => navegar(`/conversas/${c.id}`)}
                  className={`flex w-full gap-3 border-b border-stone-100 px-4 py-3 text-left hover:bg-stone-50 ${selecionada === c.id ? "bg-marca/5" : ""}`}
                >
                  <Avatar nome={c.contato.nome} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="truncate text-sm font-medium">{c.contato.nome}</span>
                      <span className="shrink-0 text-xs text-stone-400">{quando(c.ultimaMensagemEm)}</span>
                    </div>
                    <p className="truncate text-xs text-stone-500">{c.ultimaMensagem}</p>
                    <div className="mt-1 flex items-center gap-1.5 text-[11px]">
                      {c.fila && <span className="rounded bg-stone-100 px-1.5 text-stone-600">{c.fila}</span>}
                      {c.estado === "FILA" && <span className="text-amber-700">espera {esperaDesde(c.entrouNaFilaEm)}</span>}
                      {c.estado === "HUMANO" && caixa !== "minhas" && <span className="text-stone-500">{c.atendente}</span>}
                      {c.naoLidas > 0 && <span className="ml-auto rounded-full bg-marca px-1.5 text-white">{c.naoLidas}</span>}
                    </div>
                  </div>
                </button>
              </li>
            ))}
          </ul>
          </Elastico>
        </section>
        {selecionada ? (
          <PainelConversa key={selecionada} conversaId={selecionada} />
        ) : (
          <div className="grid flex-1 place-items-center bg-stone-50 p-6">
            <div className="max-w-sm text-center">
              <span className="mx-auto mb-4 grid h-16 w-16 place-items-center rounded-2xl bg-marca/10 text-marca"><Icone nome="conversas" className="h-8 w-8" /></span>
              <h2 className="font-semibold">Escolha uma conversa</h2>
              <p className="mt-1 text-sm text-stone-500">Clique em um contato na lista ao lado para ver as mensagens e responder.</p>
              <Link to="/testar" className="botao-leve mt-5">Simular um cliente</Link>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function PainelConversa({ conversaId }: { conversaId: number }) {
  const { usuario } = useSessao();
  const pode = usePode();
  const cliente = useQueryClient();
  const [erro, setErro] = useState<string | null>(null);
  const [transferindo, setTransferindo] = useState(false);
  const [modeloWhatsApp, setModeloWhatsApp] = useState(false);
  const [rascunhoIA, setRascunhoIA] = useState<{ texto: string } | null>(null);
  const { data: conversa, error: erroConversa } = useQuery({
    queryKey: ["conversa", conversaId],
    queryFn: () => api<Conversa>(`/conversas/${conversaId}`),
  });
  const { data: mensagens = [] } = useQuery({
    queryKey: ["mensagens", conversaId],
    queryFn: () => api<Mensagem[]>(`/conversas/${conversaId}/mensagens`),
  });
  const fim = useRef<HTMLDivElement>(null);
  useEffect(() => {
    fim.current?.scrollIntoView({ block: "end" });
  }, [mensagens.length]);

  const acao = useMutation({
    mutationFn: (caminho: string) => api<Conversa>(`/conversas/${conversaId}/${caminho}`, { metodo: "POST" }),
    onSuccess: (c) => {
      setErro(null);
      cliente.setQueryData(["conversa", conversaId], c);
      cliente.invalidateQueries({ queryKey: ["conversas"] });
      cliente.invalidateQueries({ queryKey: ["mensagens", conversaId] });
    },
    onError: (e) => setErro(e.message),
  });

  if (erroConversa) {
    return <div className="grid flex-1 place-items-center p-6 text-sm text-stone-500" role="status">{erroConversa.message}</div>;
  }
  if (!conversa || !usuario) return <div className="flex-1" />;
  const minha = conversa.estado === "HUMANO" && conversa.atendenteId === usuario.id;
  const podeMexer = pode("conversas_todas") || minha;
  const aberta = conversa.estado !== "ENCERRADA";

  return (
    <div className="flex min-w-0 flex-1">
      <section className="flex min-w-0 flex-1 flex-col">
        <header className="flex flex-wrap items-center gap-2 border-b border-stone-200 bg-white px-5 py-3">
          <Avatar nome={conversa.contato.nome} />
          <div className="min-w-32 flex-1">
            <p className="truncate font-medium">{conversa.contato.nome}</p>
            <p className="truncate text-xs text-stone-500">
              {telefone(conversa.contato.telefone)} · {conversa.canal}
            </p>
          </div>
          <span className={`shrink-0 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ${ESTADOS[conversa.estado].cor}`}>
            {ESTADOS[conversa.estado].nome}
            {conversa.estado === "HUMANO" && !minha && ` · ${conversa.atendente}`}
            {conversa.estado === "FILA" && ` · ${conversa.fila}`}
          </span>
          {aberta && !minha && (
            <button className="botao" onClick={() => acao.mutate("assumir")} disabled={acao.isPending}>
              Assumir
            </button>
          )}
          {/* Hick: uma ação principal à vista; as demais ficam em "Mais" */}
          {aberta && podeMexer && (
            <button className="botao-leve" onClick={() => setTransferindo(true)}>
              Transferir
            </button>
          )}
          {aberta && podeMexer && (
            <details className="relative">
              <summary className="botao-leve cursor-pointer list-none [&::-webkit-details-marker]:hidden" aria-label="Mais ações">Mais</summary>
              <div className="surgir absolute right-0 z-20 mt-1 w-56 overflow-hidden rounded-xl border border-stone-200 bg-white py-1 shadow-lg" onClick={(e) => e.currentTarget.parentElement?.removeAttribute("open")}>
                {minha && conversa.canalTipo === "OFICIAL" && (
                  <button className="block w-full px-4 py-2.5 text-left text-sm hover:bg-stone-50" onClick={() => setModeloWhatsApp(true)}>
                    Modelo do WhatsApp
                  </button>
                )}
                {conversa.estado !== "BOT" && (
                  <button className="block w-full px-4 py-2.5 text-left text-sm hover:bg-stone-50" onClick={() => acao.mutate("devolver")}>
                    Devolver ao bot
                  </button>
                )}
                <button className="block w-full px-4 py-2.5 text-left text-sm text-red-700 hover:bg-red-50" onClick={() => acao.mutate("encerrar")}>
                  Encerrar conversa
                </button>
              </div>
            </details>
          )}
        </header>
        {erro && <p className="bg-red-50 px-5 py-2 text-sm text-red-700">{erro}</p>}
        {podeMexer && <CopilotoIA conversaId={conversaId} podeRascunhar={minha} usarRascunho={(texto) => setRascunhoIA({ texto })} />}
        {podeMexer && (
          <details className="border-b border-stone-200 bg-white px-5 py-2 text-sm">
            <summary className="cursor-pointer font-medium">Memória do contato</summary>
            <div className="max-w-xl pt-3"><MemoriaContatoIA conversaId={conversaId} /></div>
          </details>
        )}
        <Elastico principal={false} className="flex-1 overflow-auto bg-stone-50">
          <div className="space-y-2 px-6 py-4">
            {mensagens.map((m) => (
              <Balao key={m.id} m={m} conversaId={podeMexer && m.id > 0 ? conversaId : undefined} />
            ))}
            <div ref={fim} />
          </div>
        </Elastico>
        {aberta && podeMexer && <Compositor conversaId={conversaId} podeResponder={minha} rascunhoIA={rascunhoIA} />}
      </section>
      <PainelContato contato={conversa.contato} />
      {transferindo && <ModalTransferir conversa={conversa} aoFechar={() => setTransferindo(false)} />}
      {minha && modeloWhatsApp && <ModeloWhatsApp conversaId={conversaId} aoFechar={() => setModeloWhatsApp(false)} />}
    </div>
  );
}

const STATUS_ENTREGA: Record<string, string> = {
  processando: "Enviando", enviada: "Enviada", entregue: "Entregue", lida: "Lida",
  falhou: "Falha no envio", indeterminada: "Entrega ainda não confirmada", bloqueada: "Envio bloqueado",
  cancelada: "Envio cancelado",
};

function Balao({ m, conversaId }: { m: Mensagem; conversaId?: number }) {
  if (m.tipo === "SISTEMA")
    return (
      <p className="py-1 text-center text-xs text-stone-400">
        {m.texto} · {hora(m.criadaEm)}
      </p>
    );
  const doContato = m.tipo === "ENTRADA";
  const nota = m.tipo === "NOTA";
  const autor = nota ? `Nota de ${m.autor}` : m.origem === "bot" ? "Bot" : m.origem === "ia" ? "IA" : m.autor;
  const entrega = m.id < 0 ? "Enviando…" : m.envioPendente ? "Aguardando envio" : m.entrega ? STATUS_ENTREGA[m.entrega] : null;
  return (
    <div className={`flex ${doContato ? "justify-start" : "justify-end"} ${m.id < 0 ? "enviando" : "surgir"}`}>
      <div
        className={`max-w-[70%] rounded-2xl px-3.5 py-2 text-sm shadow-sm ${
          nota ? "border border-amber-200 bg-amber-50" : doContato ? "bg-white" : "bg-marca/10"
        }`}
      >
        {!doContato && autor && <p className="mb-0.5 text-[11px] font-medium text-stone-500">{autor}</p>}
        <p className="whitespace-pre-wrap">{m.texto}</p>
        {m.opcoes && (
          <div className="mt-2 flex flex-wrap gap-1">
            {m.opcoes.map((o) => (
              <span key={o.id} className="rounded-full border border-marca/30 px-2 py-0.5 text-xs text-marca">
                {o.texto}
              </span>
            ))}
          </div>
        )}
        <p className="mt-1 text-right text-xs text-stone-500">
          {entrega && `${entrega} · `}{hora(m.criadaEm)}
        </p>
        {conversaId && m.tipo === "SAIDA" && (m.origem === "ia" || m.origem === "atendente") && (
          <AvaliacaoResposta conversaId={conversaId} mensagem={m} />
        )}
      </div>
    </div>
  );
}

function AvaliacaoResposta({ conversaId, mensagem }: { conversaId: number; mensagem: Mensagem }) {
  const avaliar = useMutation({
    mutationFn: (parecer: "util" | "nao_util" | "equipe") =>
      api(`/conversas/${conversaId}/mensagens/${mensagem.id}/aprendizado`, { corpo: { parecer } }),
  });
  return (
    <div className="mt-1 flex flex-wrap items-center justify-end gap-2 text-xs">
      {mensagem.origem === "ia" ? (
        <>
          <button aria-label="Resposta útil" className="alvo hover:bg-white" disabled={avaliar.isPending} onClick={() => avaliar.mutate("util")}>👍</button>
          <button aria-label="Resposta precisa de revisão" className="alvo hover:bg-white" disabled={avaliar.isPending} onClick={() => avaliar.mutate("nao_util")}>👎</button>
        </>
      ) : (
        <button className="text-stone-600 underline" disabled={avaliar.isPending} onClick={() => avaliar.mutate("equipe")}>Sugerir para a IA</button>
      )}
      {avaliar.isSuccess && <Confirmado texto="Enviado para revisão" />}
      {avaliar.error && <span className="text-red-600" role="alert">{avaliar.error.message}</span>}
    </div>
  );
}

function Compositor({ conversaId, podeResponder, rascunhoIA }: {
  conversaId: number; podeResponder: boolean; rascunhoIA: { texto: string } | null;
}) {
  const cliente = useQueryClient();
  const [textoResposta, setTextoResposta] = useState("");
  const [textoNota, setTextoNota] = useState("");
  const [modoNota, setModoNota] = useState(!podeResponder);
  const texto = modoNota ? textoNota : textoResposta;
  const setTexto = modoNota ? setTextoNota : setTextoResposta;
  const { data: respostas = [] } = useQuery({
    queryKey: ["respostas-rapidas"],
    queryFn: () => api<RespostaRapida[]>("/respostas-rapidas"),
  });
  useEffect(() => {
    setModoNota(!podeResponder);
  }, [podeResponder]);
  useEffect(() => {
    if (!rascunhoIA) return;
    setTextoResposta((atual) => [atual, rascunhoIA.texto].filter(Boolean).join("\n\n"));
    setModoNota(false);
  }, [rascunhoIA]);

  const { usuario } = useSessao();
  const [enviado, setEnviado] = useState(false);
  const enviar = useMutation({
    mutationFn: ({ texto, nota }: { texto: string; nota: boolean }) =>
      api(`/conversas/${conversaId}/${nota ? "notas" : "responder"}`, { corpo: { texto } }),
    // Doherty: a mensagem aparece na hora; o servidor confirma em seguida
    onMutate: ({ texto, nota }) => {
      if (nota) setTextoNota("");
      else setTextoResposta("");
      const provisoria: Mensagem = {
        id: -Date.now(), tipo: nota ? "NOTA" : "SAIDA", texto, origem: "humano", usuarioId: usuario?.id ?? null,
        autor: usuario?.nome ?? null, opcoes: null, envioPendente: null, entrega: null, criadaEm: new Date().toISOString(),
      };
      cliente.setQueryData<Mensagem[]>(["mensagens", conversaId], (atual = []) => [...atual, provisoria]);
    },
    onError: (_, dados) => {
      if (dados.nota) setTextoNota(dados.texto);
      else setTextoResposta(dados.texto);
    },
    onSuccess: () => {
      setEnviado(true);
      setTimeout(() => setEnviado(false), 900);
    },
    onSettled: () => cliente.invalidateQueries({ queryKey: ["mensagens", conversaId] }),
  });
  const sugestoes = texto.startsWith("/") ? respostas.filter((r) => r.atalho.startsWith(texto.slice(1))) : [];

  function submeter(e: FormEvent) {
    e.preventDefault();
    if (texto.trim()) enviar.mutate({ texto, nota: modoNota });
  }

  return (
    <form onSubmit={submeter} className={`relative border-t border-stone-200 p-4 ${modoNota ? "bg-amber-50" : "bg-white"}`}>
      {sugestoes.length > 0 && (
        <ul className="absolute bottom-full left-4 mb-2 w-96 overflow-hidden rounded-xl border border-stone-200 bg-white shadow-lg">
          {sugestoes.map((r) => (
            <li key={r.id}>
              <button type="button" onClick={() => setTexto(r.texto)} className="block w-full px-3 py-2 text-left text-sm hover:bg-stone-50">
                <span className="font-medium text-marca">/{r.atalho}</span> <span className="text-stone-500">{r.texto}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="mb-2 flex gap-2 text-xs">
        <button type="button" disabled={!podeResponder} onClick={() => setModoNota(false)} className={`rounded-lg px-3 py-2 ${!modoNota ? "bg-marca/10 font-medium text-marca" : "text-stone-500"} disabled:opacity-40`}>
          Responder
        </button>
        <button type="button" onClick={() => setModoNota(true)} className={`flex items-center gap-1 rounded-lg px-3 py-2 ${modoNota ? "bg-amber-100 font-medium text-amber-800" : "text-stone-500"}`}>
          <Icone nome="nota" className="h-3.5 w-3.5" /> Nota interna
        </button>
        {!podeResponder && <span className="ml-auto self-center text-stone-400">Assuma a conversa para responder ao cliente</span>}
      </div>
      <div className="flex gap-2">
        <textarea
          className="campo min-h-[44px] resize-none"
          rows={2}
          placeholder={modoNota ? "Só a equipe vê esta nota" : "Escreva a resposta. Use / para respostas rápidas"}
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              if (texto.trim() && !enviar.isPending) enviar.mutate({ texto, nota: modoNota });
            }
          }}
        />
        <button className="botao self-end" disabled={enviar.isPending || !texto.trim()} aria-label="Enviar">
          <IconeTroca nome="enviar" alternativo="ok" ativo={enviado} className="h-4 w-4" />
        </button>
      </div>
      {enviar.error && <p className="mt-1 text-xs text-red-600">{enviar.error.message}</p>}
    </form>
  );
}

function PainelContato({ contato }: { contato: Contato }) {
  const cliente = useQueryClient();
  const [dados, setDados] = useState({ nome: contato.nome, email: contato.email ?? "", observacoes: contato.observacoes, etiquetas: contato.etiquetas.join(", ") });
  useEffect(() => setDados({ nome: contato.nome, email: contato.email ?? "", observacoes: contato.observacoes, etiquetas: contato.etiquetas.join(", ") }), [contato]);
  const salvar = useMutation({
    mutationFn: () =>
      api(`/contatos/${contato.id}`, {
        metodo: "PUT",
        corpo: { ...dados, email: dados.email || null, etiquetas: dados.etiquetas.split(","), campos: contato.campos },
      }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["conversa"] }),
  });

  return (
    <aside className="hidden w-72 shrink-0 space-y-4 overflow-auto border-l border-stone-200 bg-white p-5 xl:block">
      <h3 className="text-sm font-semibold">Contato</h3>
      <label className="block">
        <span className="rotulo">Nome</span>
        <input className="campo" value={dados.nome} onChange={(e) => setDados({ ...dados, nome: e.target.value })} />
      </label>
      <div>
        <span className="rotulo">Telefone</span>
        <p className="text-sm">{telefone(contato.telefone)}</p>
      </div>
      <label className="block">
        <span className="rotulo">E-mail</span>
        <input className="campo" value={dados.email} onChange={(e) => setDados({ ...dados, email: e.target.value })} />
      </label>
      <label className="block">
        <span className="rotulo">Etiquetas (separe por vírgula)</span>
        <input className="campo" value={dados.etiquetas} onChange={(e) => setDados({ ...dados, etiquetas: e.target.value })} />
      </label>
      <label className="block">
        <span className="rotulo">Observações</span>
        <textarea className="campo" rows={4} value={dados.observacoes} onChange={(e) => setDados({ ...dados, observacoes: e.target.value })} />
      </label>
      <button className="botao-leve w-full" onClick={() => salvar.mutate()} disabled={salvar.isPending}>
        {salvar.isSuccess ? "Salvo" : "Salvar contato"}
      </button>
    </aside>
  );
}

function ModalTransferir({ conversa, aoFechar }: { conversa: Conversa; aoFechar: () => void }) {
  const cliente = useQueryClient();
  const { data: filas = [] } = useQuery({ queryKey: ["filas"], queryFn: () => api<Fila[]>("/filas") });
  const { data: usuarios = [] } = useQuery({ queryKey: ["usuarios"], queryFn: () => api<Usuario[]>("/usuarios") });
  const transferir = useMutation({
    mutationFn: (corpo: { filaId?: number; usuarioId?: number }) => api<Conversa>(`/conversas/${conversa.id}/transferir`, { corpo }),
    onSuccess: () => {
      cliente.invalidateQueries({ queryKey: ["conversa", conversa.id] });
      cliente.invalidateQueries({ queryKey: ["conversas"] });
      aoFechar();
    },
  });
  const presencas = { ONLINE: "disponível", AUSENTE: "ausente", OFFLINE: "offline" };

  return (
    <Modal titulo="Transferir conversa" aoFechar={aoFechar}>
      <p className="rotulo">Para uma fila</p>
      <div className="mb-5 grid grid-cols-2 gap-2">
        {filas
          .filter((f) => f.ativa)
          .map((f) => (
            <button key={f.id} className="botao-leve justify-between" onClick={() => transferir.mutate({ filaId: f.id })}>
              {f.nome} <span className="text-xs text-stone-400">{f.esperando} esperando</span>
            </button>
          ))}
      </div>
      <p className="rotulo">Para uma pessoa</p>
      <ul className="max-h-60 space-y-1 overflow-auto">
        {usuarios
          .filter((u) => u.ativo && u.id !== conversa.atendenteId)
          .map((u) => (
            <li key={u.id}>
              <button className="flex w-full items-center gap-3 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-stone-50" onClick={() => transferir.mutate({ usuarioId: u.id })}>
                <Avatar nome={u.nome} tamanho="h-7 w-7" />
                <span className="flex-1">{u.nome}</span>
                <span className="text-xs text-stone-400">{presencas[u.presenca]}</span>
              </button>
            </li>
          ))}
      </ul>
      {transferir.error && <p className="mt-3 text-sm text-red-600">{transferir.error.message}</p>}
    </Modal>
  );
}
