export type TipoBloco =
  | "inicio" | "mensagem" | "responder_ia" | "botoes" | "pergunta" | "condicao" | "loop" | "esperar"
  | "definir_variavel" | "etiquetar" | "webhook" | "agenda" | "transferir_fila" | "encerrar" | "fim";

export interface Regra {
  variavel: string;
  operador: string;
  valor: string;
}
export interface Opcao {
  id: string;
  texto: string;
}
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type DadosBloco = Record<string, any>;

export interface NoGrafo {
  id: string;
  tipo: TipoBloco;
  dados: DadosBloco;
  posicao: { x: number; y: number };
}
export interface LigacaoGrafo {
  id: string;
  de: string;
  saida: string;
  para: string;
}
export interface Grafo {
  nos: NoGrafo[];
  ligacoes: LigacaoGrafo[];
}

export interface Gatilho {
  tipo: "palavra_chave" | "primeira_mensagem" | "fora_horario" | "qualquer";
  palavras: string[];
}
export interface Publico {
  numeros: string[];
  etiquetas: string[];
}

export interface FluxoResumo {
  id: number;
  nome: string;
  descricao: string;
  ativo: boolean;
  prioridade: number;
  gatilho: Gatilho;
  publico: Publico;
  versao: number;
  publicadoEmDia: boolean;
  atualizadoEm: string;
}
export interface FluxoCompleto extends FluxoResumo {
  rascunho: Grafo;
}

export interface DefinicaoBloco {
  tipo: TipoBloco;
  nome: string;
  grupo: "Conversa" | "Lógica" | "Ações" | "Fim";
  cor: string; // classes do cabeçalho
  descricao: string;
  padrao: () => DadosBloco;
}

export const BLOCOS: DefinicaoBloco[] = [
  { tipo: "mensagem", nome: "Mensagem", grupo: "Conversa", cor: "bg-sky-600", descricao: "Envia um texto ao cliente.", padrao: () => ({ texto: "" }) },
  { tipo: "responder_ia", nome: "Responder com IA", grupo: "Conversa", cor: "bg-violet-600", descricao: "Gera uma resposta usando um assistente e a base de conhecimento.", padrao: () => ({ assistente_id: null, pergunta: "{{mensagem}}", exigir_fontes: true }) },
  { tipo: "agenda", nome: "Agenda", grupo: "Conversa", cor: "bg-teal-700", descricao: "Oferece horários disponíveis e confirma a opção escolhida.", padrao: () => ({ texto: "Qual horário você prefere?", recurso: "" }) },
  { tipo: "botoes", nome: "Botões", grupo: "Conversa", cor: "bg-sky-600", descricao: "Pergunta com opções; cada opção segue um caminho.", padrao: () => ({ texto: "", opcoes: [{ id: "op1", texto: "Opção 1" }, { id: "op2", texto: "Opção 2" }] }) },
  { tipo: "pergunta", nome: "Pergunta", grupo: "Conversa", cor: "bg-sky-600", descricao: "Pergunta e guarda a resposta numa variável.", padrao: () => ({ texto: "", variavel: "resposta", validacao: "nenhuma" }) },
  { tipo: "condicao", nome: "Condição", grupo: "Lógica", cor: "bg-violet-600", descricao: "Se… então… senão, com uma ou mais regras.", padrao: () => ({ combinador: "e", regras: [{ variavel: "", operador: "igual", valor: "" }] }) },
  { tipo: "loop", nome: "Repetição", grupo: "Lógica", cor: "bg-violet-600", descricao: "Repete um caminho N vezes ou enquanto uma regra for verdadeira.", padrao: () => ({ modo: "vezes", vezes: 3, combinador: "e", regras: [{ variavel: "", operador: "menor", valor: "3" }] }) },
  { tipo: "definir_variavel", nome: "Variável", grupo: "Lógica", cor: "bg-violet-600", descricao: "Define ou soma o valor de uma variável.", padrao: () => ({ variavel: "", valor: "", operacao: "definir" }) },
  { tipo: "esperar", nome: "Esperar", grupo: "Lógica", cor: "bg-violet-600", descricao: "Pausa o fluxo por um tempo.", padrao: () => ({ quantidade: 5, unidade: "minutos" }) },
  { tipo: "etiquetar", nome: "Etiqueta", grupo: "Ações", cor: "bg-amber-600", descricao: "Adiciona ou remove uma etiqueta do contato.", padrao: () => ({ acao: "adicionar", etiqueta: "" }) },
  { tipo: "webhook", nome: "Webhook", grupo: "Ações", cor: "bg-amber-600", descricao: "Chama um endereço externo e guarda a resposta.", padrao: () => ({ url: "https://", metodo: "POST", corpo: "", variavel: "", campo: "" }) },
  { tipo: "transferir_fila", nome: "Transferir para fila", grupo: "Fim", cor: "bg-emerald-700", descricao: "Passa a conversa para a equipe.", padrao: () => ({ fila_id: null }) },
  { tipo: "encerrar", nome: "Encerrar", grupo: "Fim", cor: "bg-emerald-700", descricao: "Envia um aviso e encerra a conversa.", padrao: () => ({ mensagem: "" }) },
  { tipo: "fim", nome: "Fim", grupo: "Fim", cor: "bg-stone-600", descricao: "Termina a automação; o bot volta ao normal.", padrao: () => ({}) },
];

export const DEF_INICIO: DefinicaoBloco = { tipo: "inicio", nome: "Início", grupo: "Conversa", cor: "bg-emerald-600", descricao: "", padrao: () => ({}) };

export function definicao(tipo: TipoBloco): DefinicaoBloco {
  return tipo === "inicio" ? DEF_INICIO : (BLOCOS.find((b) => b.tipo === tipo) ?? DEF_INICIO);
}

/** Saídas de cada bloco: [identificador, rótulo]. Mesmas regras do backend (servicos/fluxos.py). */
export function saidasDoBloco(tipo: TipoBloco, dados: DadosBloco): [string, string][] {
  switch (tipo) {
    case "inicio": case "mensagem": case "esperar": case "definir_variavel": case "etiquetar":
      return [["padrao", ""]];
    case "botoes":
      return [...((dados.opcoes ?? []) as Opcao[]).map((o): [string, string] => [o.id, o.texto || "(sem texto)"]), ["outro", "outra resposta"]];
    case "pergunta": return [["ok", "resposta válida"], ["invalido", "inválida 3×"]];
    case "condicao": return [["sim", "sim"], ["nao", "não"]];
    case "loop": return [["corpo", "repetir"], ["fim", "depois"]];
    case "webhook": return [["ok", "deu certo"], ["erro", "deu erro"]];
    case "responder_ia": return [["ok", "respondeu"], ["sem_contexto", "sem fonte"], ["erro", "falha"]];
    case "agenda": return [["ok", "reservou"], ["indisponivel", "indisponível"]];
    default: return [];
  }
}

export const OPERADORES: [string, string][] = [
  ["igual", "é igual a"], ["diferente", "é diferente de"], ["contem", "contém"], ["nao_contem", "não contém"],
  ["comeca_com", "começa com"], ["maior", "é maior que"], ["menor", "é menor que"],
  ["vazio", "está vazio"], ["nao_vazio", "não está vazio"], ["em_lista", "está na lista"],
];

export const VARIAVEIS_PADRAO = [
  "nome", "contato.nome", "telefone", "contato.email", "contato.etiquetas", "mensagem", "opcao", "repeticao",
  "hora", "dia_semana", "horario_comercial", "empresa", "canal", "agenda_horario", "agenda_id",
];

export function resumo(tipo: TipoBloco, d: DadosBloco): string {
  switch (tipo) {
    case "mensagem": case "botoes": case "pergunta": return d.texto || "Sem texto";
    case "responder_ia": return d.pergunta || "Sem pergunta";
    case "agenda": return d.recurso || "Todos os recursos";
    case "condicao": return (d.regras ?? []).map((r: Regra) => `${r.variavel || "?"} ${OPERADORES.find((o) => o[0] === r.operador)?.[1] ?? ""} ${r.valor}`).join(d.combinador === "ou" ? " OU " : " E ") || "Sem regras";
    case "loop": return d.modo === "enquanto" ? "Enquanto a regra for verdadeira" : `Repetir ${d.vezes} vezes`;
    case "definir_variavel": return `${d.variavel || "?"} ${d.operacao === "somar" ? "+=" : "="} ${d.valor}`;
    case "esperar": return `${d.quantidade} ${d.unidade}`;
    case "etiquetar": return `${d.acao === "remover" ? "Remover" : "Adicionar"}: ${d.etiqueta || "?"}`;
    case "webhook": return `${d.metodo} ${d.url}`;
    case "encerrar": return d.mensagem || "Encerra a conversa";
    case "transferir_fila": return d.fila_id ? `Fila ${d.fila_id}` : "Escolha a fila";
    default: return "";
  }
}
