import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import IconeTroca from "../componentes/IconeTroca";
import { api, ErroApi } from "../lib/api";
import { useEmpresa, useSessao } from "../lib/sessao";
import type { Usuario } from "../lib/tipos";

export default function LoginPage() {
  const { data: empresa } = useEmpresa();
  const { entrar } = useSessao();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [codigo, setCodigo] = useState("");
  const [verSenha, setVerSenha] = useState(false);
  // etapa 1: e-mail e senha; etapa 2 (só quem ativou o autenticador): código de 6 dígitos
  const [pedeCodigo, setPedeCodigo] = useState(false);
  const [expirou] = useState(() => sessionStorage.getItem("atendimento.sessaoExpirou") === "1");
  const login = useMutation({
    mutationFn: () => api<{ token: string; usuario: Usuario }>("/login", { corpo: { email, senha, codigo } }),
    onSuccess: (r) => {
      sessionStorage.removeItem("atendimento.sessaoExpirou");
      entrar(r.token, r.usuario);
    },
    onError: (erro) => {
      if (erro instanceof ErroApi && erro.message === "2fa_necessario") setPedeCodigo(true);
    },
  });
  const mensagemErro = login.error && login.error.message !== "2fa_necessario" ? login.error.message : null;

  function enviar(e: FormEvent) {
    e.preventDefault();
    login.mutate();
  }

  return (
    <div className="grid min-h-screen place-items-center bg-gradient-to-br from-marca/10 to-stone-100 p-4">
      <form onSubmit={enviar} className="w-full max-w-sm space-y-4 rounded-2xl bg-white p-8 shadow-sm">
        <div className="mb-2 text-center">
          {empresa?.logoUrl ? (
            <img src={empresa.logoUrl} alt="" className="mx-auto mb-3 h-14 w-14 rounded-xl object-cover" />
          ) : (
            <span className="mx-auto mb-3 grid h-14 w-14 place-items-center rounded-xl bg-marca text-xl font-bold text-white">
              {empresa?.nome.slice(0, 1)}
            </span>
          )}
          <h1 className="text-xl font-semibold">{empresa?.nome}</h1>
          <p className="text-sm text-stone-500">Entre para atender os clientes</p>
        </div>
        {expirou && !login.error && !pedeCodigo && (
          <p className="surgir rounded-lg bg-amber-50 p-3 text-sm text-amber-800">Sua sessão terminou por segurança. Entre de novo.</p>
        )}
        <div className={`space-y-4 etapa-ativa ${pedeCodigo ? "etapa-inativa" : ""}`} aria-hidden={pedeCodigo}>
          <label className="block">
            <span className="rotulo">E-mail</span>
            <input className="campo" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus autoComplete="username" tabIndex={pedeCodigo ? -1 : 0} />
          </label>
          <label className="block">
            <span className="rotulo">Senha</span>
            <span className="relative block">
              <input className="campo pr-12" type={verSenha ? "text" : "password"} value={senha} onChange={(e) => setSenha(e.target.value)} required autoComplete="current-password" tabIndex={pedeCodigo ? -1 : 0} />
              <button type="button" onClick={() => setVerSenha(!verSenha)} className="absolute inset-y-0 right-0 grid w-11 place-items-center text-stone-400 hover:text-stone-600" aria-label={verSenha ? "Esconder senha" : "Mostrar senha"}>
                <IconeTroca nome="olho" alternativo="olhoFechado" ativo={verSenha} />
              </button>
            </span>
          </label>
        </div>
        {pedeCodigo && (
          <label className="surgir block">
            <span className="rotulo">Código do autenticador</span>
            <input className="campo text-center text-lg tracking-[0.4em]" inputMode="text" value={codigo} onChange={(e) => setCodigo(e.target.value)} placeholder="000000" maxLength={14} required autoFocus autoComplete="one-time-code" />
            <span className="mt-1 block text-xs text-stone-500">Abra o app autenticador no celular. Perdeu o celular? Use um código de recuperação.</span>
          </label>
        )}
        {mensagemErro && <p className="surgir text-sm text-red-600">{mensagemErro}</p>}
        <button className="botao w-full" disabled={login.isPending}>
          {login.isPending ? "Entrando…" : "Entrar"}
        </button>
      </form>
    </div>
  );
}
