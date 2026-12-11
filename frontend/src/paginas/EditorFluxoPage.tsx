import {
  addEdge, Background, Controls, MiniMap, ReactFlow, ReactFlowProvider, useEdgesState, useNodesState,
  type Connection, type Edge,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useEscuro } from "../lib/tema";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import Modal from "../componentes/Modal";
import NoBloco, { type NoFluxo } from "../componentes/fluxo/NoBloco";
import PainelBloco from "../componentes/fluxo/PainelBloco";
import { api } from "../lib/api";
import { BLOCOS, definicao, saidasDoBloco, type DadosBloco, type FluxoCompleto, type Gatilho, type Grafo, type Publico, type TipoBloco } from "../lib/fluxo";
import { usePode } from "../lib/permissoes";
import { descreverGatilho, descreverPublico } from "./AutomacoesPage";

const tiposDeNo = { bloco: NoBloco };

function paraTela(g: Grafo): { nos: NoFluxo[]; ligacoes: Edge[] } {
  return {
    nos: g.nos.map((n) => ({ id: n.id, type: "bloco", position: n.posicao, data: { tipo: n.tipo, dados: n.dados }, deletable: n.tipo !== "inicio" })),
    ligacoes: g.ligacoes.map((l) => ({ id: l.id, source: l.de, sourceHandle: l.saida, target: l.para, markerEnd: { type: "arrowclosed" as const } })),
  };
}

function paraGrafo(nos: NoFluxo[], ligacoes: Edge[]): Grafo {
  return {
    nos: nos.map((n) => ({ id: n.id, tipo: n.data.tipo, dados: n.data.dados, posicao: { x: Math.round(n.position.x), y: Math.round(n.position.y) } })),
    ligacoes: ligacoes.map((l) => ({ id: l.id, de: l.source, saida: l.sourceHandle ?? "padrao", para: l.target })),
  };
}

export default function EditorFluxoPage() {
  const { id } = useParams();
  const { data: fluxo } = useQuery({ queryKey: ["fluxo", id], queryFn: () => api<FluxoCompleto>(`/fluxos/${id}`), staleTime: Infinity, refetchOnMount: "always" });
  if (!fluxo) return <div className="grid h-full place-items-center text-stone-400">Carregando…</div>;
  return (
    <ReactFlowProvider>
      <Editor key={fluxo.id} fluxo={fluxo} />
    </ReactFlowProvider>
  );
}

function Editor({ fluxo }: { fluxo: FluxoCompleto }) {
  const gestao = usePode()("automacoes");
  const escuro = useEscuro();
  const cliente = useQueryClient();
  const navegar = useNavigate();
  const inicial = useMemo(() => paraTela(fluxo.rascunho), [fluxo.rascunho]);
  const [nos, setNos, aoMudarNos] = useNodesState<NoFluxo>(inicial.nos);
  const [ligacoes, setLigacoes, aoMudarLigacoes] = useEdgesState<Edge>(inicial.ligacoes);
  const [nome, setNome] = useState(fluxo.nome);
  const [gatilho, setGatilho] = useState<Gatilho>(fluxo.gatilho);
  const [publico, setPublico] = useState<Publico>(fluxo.publico);
  const [config, setConfig] = useState(false);
  const [sujo, setSujo] = useState(false);
  const [mensagem, setMensagem] = useState<{ tipo: "ok" | "erro"; texto: string } | null>(null);
  const area = useRef<HTMLDivElement>(null);
  const selecionado = nos.find((n) => n.selected);

  // marca como "não salvo" a cada mudança depois da primeira montagem
  const montado = useRef(false);
  useEffect(() => {
    if (montado.current) setSujo(true);
    montado.current = true;
  }, [nos, ligacoes, nome, gatilho, publico]);

  const conectar = useCallback(
    (c: Connection) => setLigacoes((ls) => addEdge({ ...c, id: `l${Date.now()}`, markerEnd: { type: "arrowclosed" } }, ls.filter((l) => !(l.source === c.source && l.sourceHandle === c.sourceHandle)))),
    [setLigacoes],
  );

  // ao mudar as opções de um bloco de botões, remove ligações de saídas que deixaram de existir
  const mudarDados = (noId: string, dados: DadosBloco) => {
    setNos((ns) => ns.map((n) => (n.id === noId ? { ...n, data: { ...n.data, dados } } : n)));
    const tipo = nos.find((n) => n.id === noId)?.data.tipo;
    if (tipo) {
      const validas = new Set(saidasDoBloco(tipo, dados).map(([s]) => s));
      setLigacoes((ls) => ls.filter((l) => l.source !== noId || validas.has(l.sourceHandle ?? "padrao")));
    }
  };

  /** Põe o bloco novo à direita do selecionado (ou do último), fora de cima dos outros, e já o liga à primeira saída livre. */
  const adicionar = (tipo: TipoBloco) => {
    const base = selecionado ?? nos[nos.length - 1];
    let x = base ? base.position.x + 300 : 40;
    const y0 = base ? base.position.y : 100;
    let y = y0;
    const ocupado = (px: number, py: number) => nos.some((n) => Math.abs(n.position.x - px) < 260 && Math.abs(n.position.y - py) < 150);
    while (ocupado(x, y)) y += 170;
    if (y - y0 > 700) { x += 300; y = y0; }
    const novo: NoFluxo = { id: `n${Date.now().toString(36)}`, type: "bloco", position: { x, y }, data: { tipo, dados: definicao(tipo).padrao() }, selected: true };
    setNos((ns) => [...ns.map((n) => ({ ...n, selected: false })), novo]);
    if (selecionado) {
      const usadas = new Set(ligacoes.filter((l) => l.source === selecionado.id).map((l) => l.sourceHandle ?? "padrao"));
      const livre = saidasDoBloco(selecionado.data.tipo, selecionado.data.dados).find(([s]) => !usadas.has(s) && s !== "outro" && s !== "invalido" && s !== "erro");
      if (livre && tipo !== "inicio") setLigacoes((ls) => [...ls, { id: `l${Date.now()}`, source: selecionado.id, sourceHandle: livre[0], target: novo.id, markerEnd: { type: "arrowclosed" } }]);
    }
  };

  const apagarBloco = (noId: string) => {
    setNos((ns) => ns.filter((n) => n.id !== noId));
    setLigacoes((ls) => ls.filter((l) => l.source !== noId && l.target !== noId));
  };

  const corpo = () => ({ nome, descricao: fluxo.descricao, prioridade: fluxo.prioridade, gatilho, publico, rascunho: paraGrafo(nos, ligacoes) });
  const salvar = useMutation({
    mutationFn: () => api<FluxoCompleto>(`/fluxos/${fluxo.id}`, { metodo: "PUT", corpo: corpo() }),
    onSuccess: (f) => {
      cliente.setQueryData(["fluxo", String(fluxo.id)], f);
      cliente.invalidateQueries({ queryKey: ["fluxos"] });
      setSujo(false);
      setMensagem({ tipo: "ok", texto: "Rascunho salvo." });
    },
    onError: (e) => setMensagem({ tipo: "erro", texto: e.message }),
  });
  const publicar = useMutation({
    mutationFn: async () => {
      await api(`/fluxos/${fluxo.id}`, { metodo: "PUT", corpo: corpo() });
      return api<FluxoCompleto>(`/fluxos/${fluxo.id}/publicar`, { metodo: "POST" });
    },
    onSuccess: (f) => {
      cliente.setQueryData(["fluxo", String(fluxo.id)], f);
      cliente.invalidateQueries({ queryKey: ["fluxos"] });
      setSujo(false);
      setMensagem({ tipo: "ok", texto: `Publicada (versão ${f.versao}) e ativa.` });
    },
    onError: (e) => setMensagem({ tipo: "erro", texto: e.message }),
  });

  async function testar() {
    if (sujo) await salvar.mutateAsync().catch(() => undefined);
    navegar(`/testar?fluxo=${fluxo.id}`);
  }

  const agrupados = ["Conversa", "Lógica", "Ações", "Fim"].map((g) => ({ grupo: g, blocos: BLOCOS.filter((b) => b.grupo === g) }));

  return (
    <div className="flex h-full flex-col">
      <header className="flex flex-wrap items-center gap-3 border-b border-stone-200 bg-white px-5 py-3">
        <Link to="/automacoes" className="text-sm text-stone-500 hover:text-stone-800">
          ← Automações
        </Link>
        <input className="campo max-w-xs font-medium" value={nome} onChange={(e) => setNome(e.target.value)} disabled={!gestao} />
        <button className="text-left text-xs text-stone-500 hover:text-marca" onClick={() => setConfig(true)}>
          {descreverGatilho({ gatilho })}
          <br />
          {descreverPublico({ publico })} <span className="underline">alterar</span>
        </button>
        <span className="ml-auto flex items-center gap-2">
          {mensagem && <span className={`max-w-md truncate text-xs ${mensagem.tipo === "ok" ? "text-emerald-700" : "text-red-600"}`} title={mensagem.texto}>{mensagem.texto}</span>}
          {sujo && !mensagem && <span className="text-xs text-amber-700">Alterações não salvas</span>}
          <button className="botao-leve" onClick={testar}>
            Testar
          </button>
          {gestao && (
            <>
              <button className="botao-leve" onClick={() => salvar.mutate()} disabled={salvar.isPending || !sujo}>
                Salvar rascunho
              </button>
              <button className="botao" onClick={() => publicar.mutate()} disabled={publicar.isPending}>
                Publicar
              </button>
            </>
          )}
        </span>
      </header>
      <div className="flex min-h-0 flex-1">
        {gestao && (
          <aside className="w-52 shrink-0 space-y-4 overflow-auto border-r border-stone-200 bg-white p-3">
            {agrupados.map(({ grupo, blocos }) => (
              <div key={grupo}>
                <p className="rotulo">{grupo}</p>
                <div className="space-y-1">
                  {blocos.map((b) => (
                    <button key={b.tipo} onClick={() => adicionar(b.tipo)} title={b.descricao} className="flex w-full items-center gap-2 rounded-lg border border-stone-200 px-2 py-1.5 text-left text-sm hover:bg-stone-50">
                      <span className={`h-3 w-3 rounded ${b.cor}`} />
                      {b.nome}
                    </button>
                  ))}
                </div>
              </div>
            ))}
            <p className="text-[11px] text-stone-400">Clique num bloco para adicioná-lo: ele já é ligado ao bloco selecionado. Arraste a bolinha da direita de um bloco até o bloco seguinte para ligar.</p>
          </aside>
        )}
        <div ref={area} className="min-w-0 flex-1 bg-stone-50">
          <ReactFlow
            className={escuro ? "dark" : "light"}
            nodes={nos} edges={ligacoes} nodeTypes={tiposDeNo} onNodesChange={aoMudarNos} onEdgesChange={aoMudarLigacoes}
            onConnect={conectar} fitView fitViewOptions={{ maxZoom: 1 }} deleteKeyCode={gestao ? ["Backspace", "Delete"] : null}
            nodesDraggable={gestao} nodesConnectable={gestao} proOptions={{ hideAttribution: true }}
          >
            <Background gap={20} />
            <Controls showInteractive={false} />
            <MiniMap pannable zoomable className="!hidden lg:!block" />
          </ReactFlow>
        </div>
        {selecionado && (
          <aside className="w-80 shrink-0 overflow-auto border-l border-stone-200 bg-white p-4">
            {gestao ? (
              <PainelBloco key={selecionado.id} tipo={selecionado.data.tipo} dados={selecionado.data.dados} aoMudar={(d) => mudarDados(selecionado.id, d)} aoApagar={() => apagarBloco(selecionado.id)} />
            ) : (
              <p className="text-sm text-stone-500">Só a gestão edita as automações.</p>
            )}
          </aside>
        )}
      </div>
      {config && <ModalConfig gatilho={gatilho} publico={publico} aoSalvar={(g, p) => { setGatilho(g); setPublico(p); setConfig(false); }} aoFechar={() => setConfig(false)} somenteLeitura={!gestao} />}
    </div>
  );
}

function ModalConfig({ gatilho, publico, aoSalvar, aoFechar, somenteLeitura }: { gatilho: Gatilho; publico: Publico; aoSalvar: (g: Gatilho, p: Publico) => void; aoFechar: () => void; somenteLeitura: boolean }) {
  const [g, setG] = useState(gatilho);
  const [palavras, setPalavras] = useState(gatilho.palavras.join(", "));
  const [numeros, setNumeros] = useState(publico.numeros.join("\n"));
  const [etiquetas, setEtiquetas] = useState(publico.etiquetas.join(", "));
  const lista = (t: string, sep: RegExp) => t.split(sep).map((x) => x.trim()).filter(Boolean);
  return (
    <Modal titulo="Quando e para quem" aoFechar={aoFechar}>
      <fieldset disabled={somenteLeitura} className="space-y-5">
        <div className="space-y-2">
          <p className="rotulo">Quando começa</p>
          <select className="campo" value={g.tipo} onChange={(e) => setG({ ...g, tipo: e.target.value as Gatilho["tipo"] })}>
            <option value="palavra_chave">Quando o cliente escrever certas palavras</option>
            <option value="primeira_mensagem">Na primeira mensagem de uma conversa nova</option>
            <option value="fora_horario">Quando chamar fora do horário de atendimento</option>
            <option value="qualquer">A qualquer mensagem (enquanto o bot atende)</option>
          </select>
          {g.tipo === "palavra_chave" && (
            <input className="campo" placeholder="palavras separadas por vírgula (ex.: promo, desconto)" value={palavras} onChange={(e) => setPalavras(e.target.value)} />
          )}
        </div>
        <div className="space-y-2">
          <p className="rotulo">Para quem (deixe vazio para todos)</p>
          <textarea className="campo" rows={4} placeholder={"Só estes números, um por linha\nex.: 5511999990001"} value={numeros} onChange={(e) => setNumeros(e.target.value)} />
          <input className="campo" placeholder="Ou contatos com a etiqueta (separe por vírgula)" value={etiquetas} onChange={(e) => setEtiquetas(e.target.value)} />
          <p className="text-[11px] text-stone-400">Com números ou etiquetas preenchidos, só esses contatos entram nesta automação. Os outros seguem o atendimento normal.</p>
        </div>
        {!somenteLeitura && (
          <button className="botao w-full" onClick={() => aoSalvar({ tipo: g.tipo, palavras: lista(palavras, /,/) }, { numeros: lista(numeros, /[\n,;]/), etiquetas: lista(etiquetas, /,/) })}>
            Aplicar
          </button>
        )}
      </fieldset>
    </Modal>
  );
}
