export type Perfil = "GESTOR" | "ATENDENTE";
export type Presenca = "ONLINE" | "AUSENTE" | "OFFLINE";
export type Estado = "BOT" | "FILA" | "HUMANO" | "ENCERRADA";

export interface Usuario {
  id: number;
  nome: string;
  email: string;
  perfil: Perfil;
  presenca: Presenca;
  limiteConversas: number;
  ativo: boolean;
  filas: { id: number; nome: string }[];
  papelId: number | null;
  papelNome: string | null;
  permissoes: string[];
  sessaoMinutos: number | null;
  totpAtivo: boolean;
}

export interface Empresa {
  nome: string;
  corPrimaria: string;
  logoUrl: string | null;
  fuso: string;
  horario: Record<string, [string, string] | null>;
  mensagemBoasVindas: string;
  mensagemForaHorario: string;
  inatividadeMinutos: number;
}

export interface Fila {
  id: number;
  nome: string;
  descricao: string;
  ordem: number;
  ativa: boolean;
  membros: number[];
  esperando: number;
}

export interface Contato {
  id: number;
  telefone: string;
  nome: string;
  email: string | null;
  observacoes: string;
  etiquetas: string[];
  campos: Record<string, string>;
  criadoEm: string;
}

export interface Conversa {
  id: number;
  estado: Estado;
  contato: Contato;
  canal: string;
  canalTipo: "SIMULADO" | "CONECTA" | "OFICIAL";
  filaId: number | null;
  fila: string | null;
  atendenteId: number | null;
  atendente: string | null;
  naoLidas: number;
  ultimaMensagemEm: string;
  ultimaMensagem: string | null;
  entrouNaFilaEm: string | null;
  criadaEm: string;
}

export interface Mensagem {
  id: number;
  tipo: "ENTRADA" | "SAIDA" | "NOTA" | "SISTEMA";
  texto: string;
  origem: string;
  usuarioId: number | null;
  autor: string | null;
  opcoes: { id: string; texto: string }[] | null;
  envioPendente: boolean | null;
  entrega: string | null;
  criadaEm: string;
}

export interface RespostaRapida {
  id: number;
  atalho: string;
  texto: string;
}

export interface Papel {
  id: number;
  nome: string;
  descricao: string;
  permissoes: string[];
  pessoas: number;
}
