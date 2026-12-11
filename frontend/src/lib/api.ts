import { houveAtividadeRecente } from "./atividade";

const CHAVE_TOKEN = "atendimento.token";

export function tokenSalvo(): string | null {
  return localStorage.getItem(CHAVE_TOKEN);
}

export function salvarToken(token: string | null) {
  if (token) localStorage.setItem(CHAVE_TOKEN, token);
  else localStorage.removeItem(CHAVE_TOKEN);
}

export class ErroApi extends Error {
  constructor(
    public status: number,
    mensagem: string,
  ) {
    super(mensagem);
  }
}

export async function api<T>(caminho: string, opcoes: { metodo?: string; corpo?: unknown } = {}): Promise<T> {
  const cabecalhos: Record<string, string> = {};
  const token = tokenSalvo();
  if (token) cabecalhos.Authorization = `Bearer ${token}`;
  if (houveAtividadeRecente()) cabecalhos["X-Atividade"] = "1";
  if (opcoes.corpo !== undefined) cabecalhos["Content-Type"] = "application/json";
  const resposta = await fetch(`/api${caminho}`, {
    method: opcoes.metodo ?? (opcoes.corpo !== undefined ? "POST" : "GET"),
    headers: cabecalhos,
    body: opcoes.corpo !== undefined ? JSON.stringify(opcoes.corpo) : undefined,
  });
  if (resposta.status === 401 && token) {
    salvarToken(null);
    sessionStorage.setItem("atendimento.sessaoExpirou", "1");
    window.location.href = "/login";
  }
  if (!resposta.ok) {
    let mensagem = "Algo deu errado. Tente de novo.";
    try {
      const corpo = await resposta.json();
      if (typeof corpo.detail === "string") mensagem = corpo.detail;
      else if (Array.isArray(corpo.detail)) mensagem = "Confira os campos preenchidos.";
    } catch {
      /* resposta sem JSON */
    }
    throw new ErroApi(resposta.status, mensagem);
  }
  if (resposta.status === 204) return undefined as T;
  return resposta.json() as Promise<T>;
}
