import { useSessao } from "./sessao";

export type Permissao =
  | "conversas_todas"
  | "automacoes"
  | "ia"
  | "conhecimento"
  | "campanhas"
  | "agenda"
  | "relatorios"
  | "equipe"
  | "canais"
  | "configuracoes"
  | "respostas_rapidas"
  | "integracoes";

/** O administrador (perfil GESTOR) tem tudo; os demais, o que o papel liberar. O servidor confere de novo em cada chamada. */
export function usePode() {
  const { usuario } = useSessao();
  return (permissao: Permissao) => !!usuario && (usuario.perfil === "GESTOR" || usuario.permissoes.includes(permissao));
}
