import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import { salvarToken } from "../lib/api";

const NOMES_MODELO: Record<string, { titulo: string; texto: string }> = {
  clinica: { titulo: "Clínica ou consultório", texto: "Filas de agendamento, financeiro e dúvidas" },
  imobiliaria: { titulo: "Imobiliária", texto: "Filas de compra, aluguel e administrativo" },
  loja: { titulo: "Loja ou comércio", texto: "Filas de vendas e pós-venda" },
};

export default function InstalacaoPage({ modelos, exigeCodigo }: { modelos: string[]; exigeCodigo: boolean }) {
  const [dados, setDados] = useState({ empresa: "", nome: "", email: "", senha: "", confirmacao: "", codigo: "", modelo: modelos[0] ?? "clinica" });
  const instalar = useMutation({
    mutationFn: () => api<{ token: string }>("/instalacao", { corpo: dados }),
    onSuccess: (r) => {
      salvarToken(r.token);
      window.location.href = "/";
    },
  });
  const mudar = (campo: keyof typeof dados) => (e: { target: { value: string } }) => setDados({ ...dados, [campo]: e.target.value });

  function enviar(e: FormEvent) {
    e.preventDefault();
    instalar.mutate();
  }

  return (
    <div className="grid min-h-screen place-items-center bg-stone-100 p-4">
      <form onSubmit={enviar} className="w-full max-w-xl space-y-5 rounded-2xl bg-white p-8 shadow-sm">
        <div>
          <h1 className="text-2xl font-semibold">Vamos configurar seu atendimento</h1>
          <p className="text-sm text-stone-500">Leva um minuto. Tudo pode ser ajustado depois em Configurações.</p>
        </div>
        {exigeCodigo && (
          <label className="block">
            <span className="rotulo">Código da instalação</span>
            <input className="campo" value={dados.codigo} onChange={mudar("codigo")} required autoComplete="off" />
            <span className="text-xs text-stone-500">Aparece no fim do instalar.sh (CODIGO_INSTALACAO no arquivo .env).</span>
          </label>
        )}
        <label className="block">
          <span className="rotulo">Nome da empresa</span>
          <input className="campo" value={dados.empresa} onChange={mudar("empresa")} required minLength={2} />
        </label>
        <div>
          <span className="rotulo">Tipo de negócio</span>
          <div className="grid gap-2 sm:grid-cols-3">
            {modelos.map((m) => (
              <button
                type="button"
                key={m}
                onClick={() => setDados({ ...dados, modelo: m })}
                className={`rounded-xl border p-3 text-left text-sm ${dados.modelo === m ? "border-marca bg-marca/5 ring-2 ring-marca/20" : "border-stone-200 hover:bg-stone-50"}`}
              >
                <span className="block font-medium">{NOMES_MODELO[m]?.titulo ?? m}</span>
                <span className="text-xs text-stone-500">{NOMES_MODELO[m]?.texto}</span>
              </button>
            ))}
          </div>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block">
            <span className="rotulo">Seu nome</span>
            <input className="campo" value={dados.nome} onChange={mudar("nome")} required minLength={2} />
          </label>
          <label className="block">
            <span className="rotulo">Seu e-mail</span>
            <input className="campo" type="email" value={dados.email} onChange={mudar("email")} required />
          </label>
        </div>
        <label className="block">
          <span className="rotulo">Senha (8+ caracteres, com letras e números)</span>
          <input className="campo" type="password" value={dados.senha} onChange={mudar("senha")} required minLength={8} autoComplete="new-password" />
        </label>
        <label className="block">
          <span className="rotulo">Repita a senha</span>
          <input className="campo" type="password" value={dados.confirmacao} onChange={mudar("confirmacao")} required autoComplete="new-password" />
          {dados.confirmacao && dados.confirmacao !== dados.senha && <span className="mt-1 block text-xs text-red-600">As senhas não são iguais.</span>}
        </label>
        {instalar.error && <p className="text-sm text-red-600">{instalar.error.message}</p>}
        <button className="botao w-full" disabled={instalar.isPending}>
          {instalar.isPending ? "Configurando…" : "Começar"}
        </button>
      </form>
    </div>
  );
}
