import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { OPERADORES, VARIAVEIS_PADRAO, definicao, type DadosBloco, type Opcao, type Regra, type TipoBloco } from "../../lib/fluxo";
import type { Fila } from "../../lib/tipos";

interface Props {
  tipo: TipoBloco;
  dados: DadosBloco;
  aoMudar: (dados: DadosBloco) => void;
  aoApagar: () => void;
}

const DICA = "Use {{nome}}, {{telefone}} ou qualquer variável criada na automação.";

export default function PainelBloco({ tipo, dados, aoMudar, aoApagar }: Props) {
  const def = definicao(tipo);
  const mudar = (parcial: DadosBloco) => aoMudar({ ...dados, ...parcial });
  return (
    <div className="space-y-4">
      <div>
        <h3 className="font-semibold">{def.nome}</h3>
        <p className="text-xs text-stone-500">{def.descricao}</p>
      </div>
      <Campos tipo={tipo} dados={dados} mudar={mudar} />
      {tipo !== "inicio" && (
        <button className="text-sm text-red-600 hover:underline" onClick={aoApagar}>
          Apagar este bloco
        </button>
      )}
    </div>
  );
}

function Texto({ rotulo, valor, aoMudar, linhas = 3, dica }: { rotulo: string; valor: string; aoMudar: (v: string) => void; linhas?: number; dica?: string }) {
  return (
    <label className="block">
      <span className="rotulo">{rotulo}</span>
      <textarea className="campo" rows={linhas} value={valor ?? ""} onChange={(e) => aoMudar(e.target.value)} />
      {dica && <span className="mt-1 block text-[11px] text-stone-400">{dica}</span>}
    </label>
  );
}

function Linha({ rotulo, valor, aoMudar, placeholder }: { rotulo: string; valor: string; aoMudar: (v: string) => void; placeholder?: string }) {
  return (
    <label className="block">
      <span className="rotulo">{rotulo}</span>
      <input className="campo" value={valor ?? ""} placeholder={placeholder} onChange={(e) => aoMudar(e.target.value)} />
    </label>
  );
}

function Escolha({ rotulo, valor, opcoes, aoMudar }: { rotulo: string; valor: string; opcoes: [string, string][]; aoMudar: (v: string) => void }) {
  return (
    <label className="block">
      <span className="rotulo">{rotulo}</span>
      <select className="campo" value={valor} onChange={(e) => aoMudar(e.target.value)}>
        {opcoes.map(([v, n]) => (
          <option key={v} value={v}>
            {n}
          </option>
        ))}
      </select>
    </label>
  );
}

function Campos({ tipo, dados, mudar }: { tipo: TipoBloco; dados: DadosBloco; mudar: (p: DadosBloco) => void }) {
  const { data: filas = [] } = useQuery({ queryKey: ["filas"], queryFn: () => api<Fila[]>("/filas"), enabled: tipo === "transferir_fila" });
  const { data: assistentes = [], error: erroAssistentes } = useQuery({
    queryKey: ["assistentes-ia"], queryFn: () => api<{ id: number; nome: string }[]>("/assistentes-ia"),
    enabled: tipo === "responder_ia",
  });
  switch (tipo) {
    case "mensagem":
      return <Texto rotulo="Texto" valor={dados.texto} aoMudar={(texto) => mudar({ texto })} dica={DICA} />;
    case "agenda":
      return (
        <div className="space-y-3">
          <Texto rotulo="Texto de apresentação" valor={dados.texto} aoMudar={(texto) => mudar({ texto })} />
          <Linha rotulo="Recurso ou serviço (opcional)" valor={dados.recurso} aoMudar={(recurso) => mudar({ recurso })} />
        </div>
      );
    case "responder_ia":
      return (
        <div className="space-y-3">
          <Escolha rotulo="Assistente" valor={String(dados.assistente_id ?? "")}
            opcoes={[["", "Selecione"], ...assistentes.map((assistente): [string, string] => [String(assistente.id), assistente.nome])]}
            aoMudar={(valor) => mudar({ assistente_id: valor ? Number(valor) : null })} />
          {erroAssistentes && <p className="text-xs text-red-600" role="alert">{erroAssistentes.message}</p>}
          <Texto rotulo="Texto enviado à IA" valor={dados.pergunta} aoMudar={(pergunta) => mudar({ pergunta })} dica="Use {{mensagem}} para enviar a última mensagem do contato." />
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={dados.exigir_fontes !== false} onChange={(evento) => mudar({ exigir_fontes: evento.target.checked })} />
            Exigir fonte da base de conhecimento
          </label>
        </div>
      );
    case "botoes":
      return (
        <>
          <Texto rotulo="Texto da pergunta" valor={dados.texto} aoMudar={(texto) => mudar({ texto })} dica={DICA} />
          <div>
            <span className="rotulo">Opções (cada uma vira uma saída)</span>
            <div className="space-y-2">
              {(dados.opcoes as Opcao[]).map((o, i) => (
                <div key={o.id} className="flex gap-2">
                  <input className="campo" value={o.texto} onChange={(e) => mudar({ opcoes: dados.opcoes.map((x: Opcao) => (x.id === o.id ? { ...x, texto: e.target.value } : x)) })} />
                  <button className="rounded px-2 text-stone-400 hover:text-red-600" title="Remover" onClick={() => mudar({ opcoes: dados.opcoes.filter((x: Opcao) => x.id !== o.id) })}>
                    ×
                  </button>
                  <span className="sr-only">Opção {i + 1}</span>
                </div>
              ))}
            </div>
            <button
              className="botao-leve mt-2"
              onClick={() => {
                const usados = new Set((dados.opcoes as Opcao[]).map((o) => o.id));
                let n = dados.opcoes.length + 1;
                while (usados.has(`op${n}`)) n++;
                mudar({ opcoes: [...dados.opcoes, { id: `op${n}`, texto: `Opção ${n}` }] });
              }}
            >
              Adicionar opção
            </button>
          </div>
        </>
      );
    case "pergunta":
      return (
        <>
          <Texto rotulo="Pergunta" valor={dados.texto} aoMudar={(texto) => mudar({ texto })} dica={DICA} />
          <Linha rotulo="Guardar a resposta na variável" valor={dados.variavel} aoMudar={(variavel) => mudar({ variavel: variavel.replace(/[^\w]/g, "") })} placeholder="ex.: idade" />
          <Escolha rotulo="Aceitar só" valor={dados.validacao} aoMudar={(validacao) => mudar({ validacao })} opcoes={[["nenhuma", "Qualquer resposta"], ["numero", "Número"], ["email", "E-mail"], ["telefone", "Telefone"]]} />
        </>
      );
    case "condicao":
      return <Regras dados={dados} mudar={mudar} titulo="Se" />;
    case "loop":
      return (
        <>
          <Escolha rotulo="Repetir" valor={dados.modo} aoMudar={(modo) => mudar({ modo })} opcoes={[["vezes", "Um número de vezes"], ["enquanto", "Enquanto a regra for verdadeira"]]} />
          {dados.modo === "enquanto" ? (
            <Regras dados={dados} mudar={mudar} titulo="Enquanto" />
          ) : (
            <Linha rotulo="Quantas vezes (1 a 100)" valor={String(dados.vezes)} aoMudar={(v) => mudar({ vezes: Number(v) || 0 })} />
          )}
          <p className="text-xs text-stone-500">Ligue “repetir” ao que deve ser repetido e faça esse caminho voltar a este bloco. Use a variável {"{{repeticao}}"} para saber a volta atual.</p>
        </>
      );
    case "definir_variavel":
      return (
        <>
          <Linha rotulo="Variável" valor={dados.variavel} aoMudar={(variavel) => mudar({ variavel: variavel.replace(/[^\w]/g, "") })} placeholder="ex.: total" />
          <Escolha rotulo="Operação" valor={dados.operacao} aoMudar={(operacao) => mudar({ operacao })} opcoes={[["definir", "Definir o valor"], ["somar", "Somar ao valor atual"]]} />
          <Linha rotulo="Valor" valor={dados.valor} aoMudar={(valor) => mudar({ valor })} placeholder="ex.: 10 ou {{idade}}" />
        </>
      );
    case "esperar":
      return (
        <div className="grid grid-cols-2 gap-2">
          <Linha rotulo="Tempo" valor={String(dados.quantidade)} aoMudar={(v) => mudar({ quantidade: Number(v) || 0 })} />
          <Escolha rotulo="Unidade" valor={dados.unidade} aoMudar={(unidade) => mudar({ unidade })} opcoes={[["minutos", "minutos"], ["horas", "horas"], ["dias", "dias"]]} />
        </div>
      );
    case "etiquetar":
      return (
        <>
          <Escolha rotulo="Ação" valor={dados.acao} aoMudar={(acao) => mudar({ acao })} opcoes={[["adicionar", "Adicionar etiqueta"], ["remover", "Remover etiqueta"]]} />
          <Linha rotulo="Etiqueta" valor={dados.etiqueta} aoMudar={(etiqueta) => mudar({ etiqueta })} />
        </>
      );
    case "webhook":
      return (
        <>
          <div className="grid grid-cols-[6rem_1fr] gap-2">
            <Escolha rotulo="Método" valor={dados.metodo} aoMudar={(metodo) => mudar({ metodo })} opcoes={[["POST", "POST"], ["GET", "GET"], ["PUT", "PUT"]]} />
            <Linha rotulo="Endereço" valor={dados.url} aoMudar={(url) => mudar({ url })} />
          </div>
          <Texto rotulo="Corpo (JSON, opcional)" valor={dados.corpo} aoMudar={(corpo) => mudar({ corpo })} linhas={3} dica={DICA} />
          <Linha rotulo="Guardar a resposta na variável (opcional)" valor={dados.variavel} aoMudar={(variavel) => mudar({ variavel: variavel.replace(/[^\w]/g, "") })} />
          <Linha rotulo="Campo da resposta JSON (opcional)" valor={dados.campo} aoMudar={(campo) => mudar({ campo })} placeholder="ex.: pedido.status" />
        </>
      );
    case "transferir_fila":
      return (
        <label className="block">
          <span className="rotulo">Fila</span>
          <select className="campo" value={dados.fila_id ?? ""} onChange={(e) => mudar({ fila_id: e.target.value ? Number(e.target.value) : null })}>
            <option value="">Escolha…</option>
            {filas.map((f) => (
              <option key={f.id} value={f.id}>
                {f.nome}
              </option>
            ))}
          </select>
        </label>
      );
    case "encerrar":
      return <Texto rotulo="Mensagem final (opcional)" valor={dados.mensagem} aoMudar={(mensagem) => mudar({ mensagem })} dica={DICA} />;
    default:
      return null;
  }
}

function Regras({ dados, mudar, titulo }: { dados: DadosBloco; mudar: (p: DadosBloco) => void; titulo: string }) {
  const regras = (dados.regras ?? []) as Regra[];
  const trocar = (i: number, parcial: Partial<Regra>) => mudar({ regras: regras.map((r, j) => (j === i ? { ...r, ...parcial } : r)) });
  return (
    <div className="space-y-3">
      <datalist id="variaveis-padrao">
        {VARIAVEIS_PADRAO.map((v) => (
          <option key={v} value={v} />
        ))}
      </datalist>
      {regras.map((r, i) => {
        const semValor = r.operador === "vazio" || r.operador === "nao_vazio";
        return (
          <div key={i} className="space-y-2 rounded-lg border border-stone-200 p-2">
            <div className="flex items-center justify-between text-xs font-medium text-stone-500">
              <span>{i === 0 ? titulo : dados.combinador === "ou" ? "ou" : "e"}</span>
              {regras.length > 1 && (
                <button className="text-stone-400 hover:text-red-600" onClick={() => mudar({ regras: regras.filter((_, j) => j !== i) })}>
                  remover
                </button>
              )}
            </div>
            <input className="campo" list="variaveis-padrao" placeholder="variável (ex.: idade, telefone)" value={r.variavel} onChange={(e) => trocar(i, { variavel: e.target.value })} />
            <select className="campo" value={r.operador} onChange={(e) => trocar(i, { operador: e.target.value })}>
              {OPERADORES.map(([v, n]) => (
                <option key={v} value={v}>
                  {n}
                </option>
              ))}
            </select>
            {!semValor && (
              <textarea className="campo" rows={r.operador === "em_lista" ? 3 : 1} placeholder={r.operador === "em_lista" ? "um por linha ou separados por vírgula (ex.: números de telefone)" : "valor"} value={r.valor} onChange={(e) => trocar(i, { valor: e.target.value })} />
            )}
          </div>
        );
      })}
      <div className="flex items-center gap-2">
        <button className="botao-leve" onClick={() => mudar({ regras: [...regras, { variavel: "", operador: "igual", valor: "" }] })}>
          Adicionar regra
        </button>
        {regras.length > 1 && (
          <select className="campo w-auto" value={dados.combinador} onChange={(e) => mudar({ combinador: e.target.value })}>
            <option value="e">todas verdadeiras (E)</option>
            <option value="ou">qualquer uma (OU)</option>
          </select>
        )}
      </div>
    </div>
  );
}
