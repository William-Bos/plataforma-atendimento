import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import { useEmpresa, useSessao } from "../lib/sessao";
import type { Usuario } from "../lib/tipos";

export default function LoginPage() {
  const { data: empresa } = useEmpresa();
  const { entrar } = useSessao();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const login = useMutation({
    mutationFn: () => api<{ token: string; usuario: Usuario }>("/login", { corpo: { email, senha } }),
    onSuccess: (r) => entrar(r.token, r.usuario),
  });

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
        <label className="block">
          <span className="rotulo">E-mail</span>
          <input className="campo" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
        </label>
        <label className="block">
          <span className="rotulo">Senha</span>
          <input className="campo" type="password" value={senha} onChange={(e) => setSenha(e.target.value)} required />
        </label>
        {login.error && <p className="text-sm text-red-600">{login.error.message}</p>}
        <button className="botao w-full" disabled={login.isPending}>
          {login.isPending ? "Entrando…" : "Entrar"}
        </button>
      </form>
    </div>
  );
}
