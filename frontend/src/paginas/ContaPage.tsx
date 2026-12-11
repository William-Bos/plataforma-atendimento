import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import QRCode from "qrcode";
import { useEffect, useState, type FormEvent } from "react";
import Confirmado from "../componentes/Confirmado";
import Icone from "../componentes/Icone";
import IconeTroca from "../componentes/IconeTroca";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";

export default function ContaPage() {
  const { usuario } = useSessao();
  if (!usuario) return null;
  return (
    <div className="mx-auto max-w-2xl space-y-6 p-8">
      <div>
        <h1 className="text-2xl font-semibold">Minha conta e segurança</h1>
        <p className="text-sm text-stone-500">
          {usuario.nome} · {usuario.email} · {usuario.perfil === "GESTOR" ? "Administrador" : (usuario.papelNome ?? "Atendimento")}
        </p>
      </div>
      <TrocarSenha />
      <Autenticador />
    </div>
  );
}

function TrocarSenha() {
  const [dados, setDados] = useState({ senhaAtual: "", novaSenha: "", confirmacao: "" });
  const troca = useMutation({
    mutationFn: () => api("/eu/senha", { corpo: dados }),
    onSuccess: () => setDados({ senhaAtual: "", novaSenha: "", confirmacao: "" }),
  });
  const diferente = !!dados.confirmacao && dados.confirmacao !== dados.novaSenha;
  function enviar(e: FormEvent) {
    e.preventDefault();
    troca.mutate();
  }
  return (
    <form onSubmit={enviar} className="space-y-4 rounded-xl border border-stone-200 bg-white p-6">
      <h2 className="font-semibold">Trocar a senha</h2>
      <label className="block">
        <span className="rotulo">Senha atual</span>
        <input className="campo" type="password" autoComplete="current-password" required value={dados.senhaAtual} onChange={(e) => setDados({ ...dados, senhaAtual: e.target.value })} />
      </label>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className="rotulo">Nova senha</span>
          <input className="campo" type="password" autoComplete="new-password" minLength={8} required value={dados.novaSenha} onChange={(e) => setDados({ ...dados, novaSenha: e.target.value })} />
        </label>
        <label className="block">
          <span className="rotulo">Repita a nova senha</span>
          <input className="campo" type="password" autoComplete="new-password" required value={dados.confirmacao} onChange={(e) => setDados({ ...dados, confirmacao: e.target.value })} />
        </label>
      </div>
      {diferente && <p className="text-sm text-red-600">As senhas não são iguais.</p>}
      <p className="text-xs text-stone-500">Mínimo de 8 caracteres, com letras e números. Ao trocar, as outras sessões abertas são encerradas.</p>
      {troca.error && <p className="text-sm text-red-600">{troca.error.message}</p>}
      <div className="flex items-center gap-4">
        <button className="botao" disabled={troca.isPending || diferente}>
          {troca.isPending ? "Salvando…" : "Trocar senha"}
        </button>
        {troca.isSuccess && <Confirmado texto="Senha trocada" />}
      </div>
    </form>
  );
}

function Autenticador() {
  const cliente = useQueryClient();
  const { data } = useQuery({ queryKey: ["2fa"], queryFn: () => api<{ ativo: boolean; codigosRestantes: number }>("/eu/2fa") });
  // etapas do passo a passo: 1 escanear, 2 confirmar com o código, 3 guardar os códigos de recuperação
  const [etapa, setEtapa] = useState<0 | 1 | 2 | 3>(0);
  const [inicio, setInicio] = useState<{ segredo: string; uri: string } | null>(null);
  const [qr, setQr] = useState("");
  const [codigo, setCodigo] = useState("");
  const [recuperacao, setRecuperacao] = useState<string[]>([]);
  const [copiado, setCopiado] = useState(false);
  const [desativando, setDesativando] = useState({ senha: "", codigo: "" });
  const [abrirDesativar, setAbrirDesativar] = useState(false);

  useEffect(() => {
    if (inicio) void QRCode.toDataURL(inicio.uri, { margin: 1, width: 192 }).then(setQr);
  }, [inicio]);

  const iniciar = useMutation({
    mutationFn: () => api<{ segredo: string; uri: string }>("/eu/2fa/iniciar", { metodo: "POST" }),
    onSuccess: (r) => {
      setInicio(r);
      setEtapa(1);
    },
  });
  const ativar = useMutation({
    mutationFn: () => api<{ codigosRecuperacao: string[] }>("/eu/2fa/ativar", { corpo: { codigo } }),
    onSuccess: (r) => {
      setRecuperacao(r.codigosRecuperacao);
      setEtapa(3);
      setCodigo("");
      void cliente.invalidateQueries({ queryKey: ["2fa"] });
      void cliente.invalidateQueries({ queryKey: ["eu"] });
    },
  });
  const desativar = useMutation({
    mutationFn: () => api("/eu/2fa/desativar", { corpo: desativando }),
    onSuccess: () => {
      setAbrirDesativar(false);
      setDesativando({ senha: "", codigo: "" });
      void cliente.invalidateQueries({ queryKey: ["2fa"] });
      void cliente.invalidateQueries({ queryKey: ["eu"] });
    },
  });

  async function copiar() {
    await navigator.clipboard.writeText(recuperacao.join("\n"));
    setCopiado(true);
    setTimeout(() => setCopiado(false), 1800);
  }

  return (
    <section className="space-y-4 rounded-xl border border-stone-200 bg-white p-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="font-semibold">Login com autenticador</h2>
          <p className="text-sm text-stone-500">Além da senha, pede um código de 6 dígitos do app (Google Authenticator, Microsoft Authenticator, Authy…).</p>
        </div>
        <span className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${data?.ativo ? "bg-emerald-100 text-emerald-800" : "bg-stone-100 text-stone-600"}`}>
          {data?.ativo ? "Ativado" : "Desativado"}
        </span>
      </div>

      {!data?.ativo && etapa === 0 && (
        <button className="botao" onClick={() => iniciar.mutate()} disabled={iniciar.isPending}>
          <Icone nome="cadeado" className="h-4 w-4" /> Ativar autenticador
        </button>
      )}
      {iniciar.error && <p className="text-sm text-red-600">{iniciar.error.message}</p>}

      {etapa === 1 && inicio && (
        <div className="surgir space-y-3">
          <p className="text-sm font-medium">1. Escaneie com o app autenticador</p>
          <div className="flex flex-wrap items-center gap-5">
            {qr && <img src={qr} alt="QR Code do autenticador" className="h-48 w-48 rounded-lg border border-stone-200" />}
            <div className="min-w-0 text-sm text-stone-600">
              <p>Sem câmera? Digite esta chave no app:</p>
              <code className="mt-1 block break-all rounded bg-stone-100 px-2 py-1 text-xs">{inicio.segredo}</code>
            </div>
          </div>
          <button className="botao" onClick={() => setEtapa(2)}>
            Já escaneei
          </button>
        </div>
      )}

      {etapa === 2 && (
        <form
          className="surgir space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            ativar.mutate();
          }}
        >
          <p className="text-sm font-medium">2. Digite o código que o app mostra agora</p>
          <input className="campo max-w-48 text-center text-lg tracking-[0.4em]" inputMode="numeric" maxLength={6} autoFocus required placeholder="000000" value={codigo} onChange={(e) => setCodigo(e.target.value)} />
          {ativar.error && <p className="text-sm text-red-600">{ativar.error.message}</p>}
          <div className="flex gap-3">
            <button className="botao" disabled={ativar.isPending}>
              Confirmar e ativar
            </button>
            <button type="button" className="botao-leve" onClick={() => setEtapa(1)}>
              Voltar
            </button>
          </div>
        </form>
      )}

      {etapa === 3 && (
        <div className="surgir space-y-3">
          <Confirmado texto="Autenticador ativado" />
          <p className="text-sm font-medium">3. Guarde estes códigos de recuperação</p>
          <p className="text-sm text-stone-500">Cada um vale uma vez e serve se você perder o celular. Eles não aparecem de novo.</p>
          <div className="grid grid-cols-2 gap-2 rounded-lg bg-stone-50 p-4 font-mono text-sm">
            {recuperacao.map((c) => (
              <span key={c}>{c}</span>
            ))}
          </div>
          <div className="flex gap-3">
            <button className="botao-leve" onClick={() => void copiar()}>
              <IconeTroca nome="copiar" alternativo="ok" ativo={copiado} className="h-4 w-4" />
              {copiado ? "Copiado" : "Copiar códigos"}
            </button>
            <button className="botao" onClick={() => setEtapa(0)}>
              Guardei, concluir
            </button>
          </div>
        </div>
      )}

      {data?.ativo && etapa === 0 && (
        <div className="space-y-3">
          <p className="text-sm text-stone-600">Códigos de recuperação restantes: {data.codigosRestantes}</p>
          {!abrirDesativar ? (
            <button className="botao-leve" onClick={() => setAbrirDesativar(true)}>
              Desativar autenticador
            </button>
          ) : (
            <form
              className="surgir space-y-3 rounded-lg bg-stone-50 p-4"
              onSubmit={(e) => {
                e.preventDefault();
                desativar.mutate();
              }}
            >
              <p className="text-sm text-stone-600">Para desativar, confirme sua senha e um código do app (ou de recuperação).</p>
              <input className="campo" type="password" placeholder="Sua senha" required value={desativando.senha} onChange={(e) => setDesativando({ ...desativando, senha: e.target.value })} />
              <input className="campo" placeholder="Código" required value={desativando.codigo} onChange={(e) => setDesativando({ ...desativando, codigo: e.target.value })} />
              {desativar.error && <p className="text-sm text-red-600">{desativar.error.message}</p>}
              <div className="flex gap-3">
                <button className="botao" disabled={desativar.isPending}>
                  Desativar
                </button>
                <button type="button" className="botao-leve" onClick={() => setAbrirDesativar(false)}>
                  Cancelar
                </button>
              </div>
            </form>
          )}
        </div>
      )}
    </section>
  );
}
