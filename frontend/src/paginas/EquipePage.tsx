import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { NavLink, useParams } from "react-router-dom";
import Avatar from "../componentes/Avatar";
import Icone, { type NomeIcone } from "../componentes/Icone";
import Modal from "../componentes/Modal";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";
import { usePode } from "../lib/permissoes";
import type { Fila, Papel, Usuario } from "../lib/tipos";
import PapeisEquipe from "../componentes/PapeisEquipe";

const PRESENCAS = { ONLINE: ["Disponível", "bg-emerald-500"], AUSENTE: ["Ausente", "bg-amber-400"], OFFLINE: ["Offline", "bg-stone-300"] } as const;

type Aba = "pessoas" | "filas" | "papeis";

export default function EquipePage() {
  const { usuario } = useSessao();
  const gestao = usePode()("equipe");
  const admin = usuario?.perfil === "GESTOR";
  const { aba: abaUrl } = useParams();
  const aba: Aba = abaUrl === "filas" || (abaUrl === "papeis" && admin) ? abaUrl : "pessoas";
  const { data: papeis = [] } = useQuery({ queryKey: ["papeis"], queryFn: () => api<Papel[]>("/papeis"), enabled: gestao });
  const { data: usuarios = [] } = useQuery({ queryKey: ["usuarios"], queryFn: () => api<Usuario[]>("/usuarios") });
  const { data: filas = [] } = useQuery({ queryKey: ["filas"], queryFn: () => api<Fila[]>("/filas") });
  const [editandoUsuario, setEditandoUsuario] = useState<Usuario | "novo" | null>(null);
  const [editandoFila, setEditandoFila] = useState<Fila | "nova" | null>(null);
  const [busca, setBusca] = useState("");

  const abas: { id: Aba; nome: string; icone: NomeIcone; total: number }[] = [
    { id: "pessoas", nome: "Pessoas", icone: "equipe", total: usuarios.filter((u) => u.ativo).length },
    { id: "filas", nome: "Filas", icone: "fila", total: filas.length },
    ...(admin ? [{ id: "papeis" as Aba, nome: "Papéis e permissões", icone: "papel" as NomeIcone, total: papeis.length }] : []),
  ];
  const termo = busca.trim().toLowerCase();
  const visiveis = usuarios.filter((u) => !termo || u.nome.toLowerCase().includes(termo) || u.email.toLowerCase().includes(termo));

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-8">
      <div>
        <h1 className="text-2xl font-semibold">{aba === "filas" ? "Filas" : "Equipe"}</h1>
        <p className="text-sm text-stone-500">
          {aba === "filas" ? "Os setores que o cliente escolhe no WhatsApp e quem atende cada um." : "Pessoas da empresa e o que cada papel pode ver e fazer."}
        </p>
      </div>
      <nav role="tablist" className={`flex gap-1 border-b border-stone-200 ${aba === "filas" ? "hidden" : ""}`}>
        {abas.filter((a) => a.id !== "filas").map((a) => (
          <NavLink
            key={a.id}
            role="tab"
            aria-selected={aba === a.id}
            to={`/equipe/${a.id}`}
            viewTransition
            className={`-mb-px flex items-center gap-2 border-b-2 px-4 py-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-marca/40 ${aba === a.id ? "border-marca font-medium text-marca" : "border-transparent text-stone-500 hover:text-stone-800"}`}
          >
            <Icone nome={a.icone} className="h-4 w-4" />
            {a.nome}
            <span className="rounded-full bg-stone-100 px-2 text-xs text-stone-500">{a.total}</span>
          </NavLink>
        ))}
      </nav>

      <div key={aba} className="surgir">
        {aba === "pessoas" && (
          <section className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex w-full max-w-xs items-center gap-2 rounded-lg border border-stone-200 bg-white px-3 py-2.5 text-sm focus-within:ring-2 focus-within:ring-marca/20">
                <Icone nome="busca" className="h-4 w-4 text-stone-400" />
                <input className="flex-1 bg-transparent outline-none" placeholder="Buscar por nome ou e-mail" value={busca} onChange={(e) => setBusca(e.target.value)} />
              </div>
              {gestao && <button className="botao" onClick={() => setEditandoUsuario("novo")}>Adicionar pessoa</button>}
            </div>
            <div className="overflow-hidden rounded-xl border border-stone-200 bg-white">
              <table className="w-full text-sm">
                <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                  <tr>
                    <th className="px-4 py-3 font-medium">Pessoa</th>
                    <th className="px-4 py-3 font-medium">Papel</th>
                    <th className="hidden px-4 py-3 font-medium md:table-cell">Filas</th>
                    <th className="px-4 py-3 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-100">
                  {visiveis.map((u) => (
                    <tr
                      key={u.id}
                      onClick={() => gestao && setEditandoUsuario(u)}
                      className={`${gestao ? "cursor-pointer hover:bg-stone-50" : ""} ${u.ativo ? "" : "opacity-50"}`}
                    >
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-3">
                          <Avatar nome={u.nome} />
                          <div className="min-w-0">
                            <p className="truncate font-medium">{u.nome} {!u.ativo && <span className="text-xs font-normal text-stone-400">(desativado)</span>}</p>
                            <p className="truncate text-xs text-stone-500">{u.email}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${u.perfil === "GESTOR" ? "bg-marca/10 text-marca" : "bg-stone-100 text-stone-600"}`}>
                          {u.perfil === "GESTOR" ? "Administrador" : (u.papelNome ?? "Atendente")}
                        </span>
                        {u.totpAtivo && <span title="Verificação em duas etapas ligada" className="ml-2 inline-flex align-middle text-emerald-700"><Icone nome="cadeado" className="h-4 w-4" /></span>}
                      </td>
                      <td className="hidden px-4 py-3 text-xs text-stone-500 md:table-cell">{u.filas.map((f) => f.nome).join(", ") || "Sem fila"}</td>
                      <td className="px-4 py-3">
                        <span className="flex items-center gap-1.5 text-xs text-stone-600">
                          <span className={`h-2 w-2 rounded-full ${PRESENCAS[u.presenca][1]}`} />
                          {PRESENCAS[u.presenca][0]}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {visiveis.length === 0 && <p className="p-6 text-center text-sm text-stone-400">Ninguém encontrado.</p>}
            </div>
          </section>
        )}

        {aba === "filas" && (
          <section className="space-y-4">
            <div className="flex items-end justify-between gap-3">
              <p className="text-sm text-stone-500">Os setores que o cliente escolhe no WhatsApp, na ordem em que aparecem. Quem está disponível recebe as conversas da fila, até o seu limite.</p>
              {gestao && <button className="botao shrink-0" onClick={() => setEditandoFila("nova")}>Nova fila</button>}
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {filas.map((f) => (
                <button key={f.id} disabled={!gestao} onClick={() => setEditandoFila(f)} className={`rounded-xl border border-stone-200 bg-white p-4 text-left transition-colors enabled:hover:border-marca/40 ${f.ativa ? "" : "opacity-50"}`}>
                  <p className="font-medium">{f.nome}</p>
                  <p className="mb-3 text-xs text-stone-500">{f.descricao || "Sem descrição"}</p>
                  <div className="flex items-center justify-between text-xs">
                    <span className="flex -space-x-2">
                      {f.membros.slice(0, 4).map((id) => {
                        const membro = usuarios.find((u) => u.id === id);
                        return membro ? <span key={id} className="rounded-full ring-2 ring-white"><Avatar nome={membro.nome} /></span> : null;
                      })}
                      {f.membros.length === 0 && <span className="text-stone-400">Ninguém nesta fila</span>}
                    </span>
                    <span className={f.esperando ? "rounded-full bg-amber-100 px-2 py-0.5 font-medium text-amber-800" : "text-stone-500"}>{f.esperando} esperando</span>
                  </div>
                </button>
              ))}
            </div>
          </section>
        )}

        {aba === "papeis" && admin && <PapeisEquipe />}
      </div>

      {editandoUsuario && <FormUsuario usuario={editandoUsuario === "novo" ? null : editandoUsuario} filas={filas} papeis={papeis} admin={admin} aoFechar={() => setEditandoUsuario(null)} />}
      {editandoFila && <FormFila fila={editandoFila === "nova" ? null : editandoFila} usuarios={usuarios} aoFechar={() => setEditandoFila(null)} />}
    </div>
  );
}

function FormUsuario({ usuario, filas, papeis, admin, aoFechar }: { usuario: Usuario | null; filas: Fila[]; papeis: Papel[]; admin: boolean; aoFechar: () => void }) {
  const cliente = useQueryClient();
  const [dados, setDados] = useState({
    nome: usuario?.nome ?? "",
    email: usuario?.email ?? "",
    perfil: usuario?.perfil ?? "ATENDENTE",
    limiteConversas: usuario?.limiteConversas ?? 5,
    senha: "",
    filas: usuario?.filas.map((f) => f.id) ?? [],
    ativo: usuario?.ativo ?? true,
    papelId: usuario?.papelId ?? (null as number | null),
    sessaoMinutos: usuario?.sessaoMinutos ?? (null as number | null),
  });
  const [confirmacao, setConfirmacao] = useState("");
  const [erroSenha, setErroSenha] = useState("");
  const remover2fa = useMutation({
    mutationFn: () => api(`/usuarios/${usuario?.id}/2fa/remover`, { corpo: {} }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["usuarios"] }),
  });
  const salvar = useMutation({
    mutationFn: () =>
      api(usuario ? `/usuarios/${usuario.id}` : "/usuarios", { metodo: usuario ? "PUT" : "POST", corpo: { ...dados, senha: dados.senha || null } }),
    onSuccess: () => {
      cliente.invalidateQueries({ queryKey: ["usuarios"] });
      cliente.invalidateQueries({ queryKey: ["filas"] });
      aoFechar();
    },
  });
  function enviar(e: FormEvent) {
    e.preventDefault();
    if (dados.senha && dados.senha !== confirmacao) return setErroSenha("A confirmação não é igual à senha.");
    setErroSenha("");
    salvar.mutate();
  }
  const alternarFila = (id: number) => setDados({ ...dados, filas: dados.filas.includes(id) ? dados.filas.filter((f) => f !== id) : [...dados.filas, id] });

  return (
    <Modal titulo={usuario ? "Editar pessoa" : "Adicionar pessoa"} aoFechar={aoFechar}>
      <form onSubmit={enviar} className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="rotulo">Nome</span>
            <input className="campo" value={dados.nome} onChange={(e) => setDados({ ...dados, nome: e.target.value })} required />
          </label>
          <label className="block">
            <span className="rotulo">E-mail</span>
            <input className="campo" type="email" value={dados.email} onChange={(e) => setDados({ ...dados, email: e.target.value })} required />
          </label>
          <label className="block">
            <span className="rotulo">O que a pessoa pode ver</span>
            <select
              className="campo"
              disabled={dados.perfil === "GESTOR" && !admin}
              value={dados.perfil === "GESTOR" ? "admin" : (dados.papelId ?? "")}
              onChange={(e) => {
                const v = e.target.value;
                setDados({ ...dados, perfil: v === "admin" ? "GESTOR" : "ATENDENTE", papelId: v === "admin" || v === "" ? null : Number(v) });
              }}
            >
              <option value="">Atendente (só atende)</option>
              {papeis.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nome}
                </option>
              ))}
              {admin && <option value="admin">Administrador (acesso total)</option>}
            </select>
          </label>
          <label className="block">
            <span className="rotulo">Conversas ao mesmo tempo</span>
            <input className="campo" type="number" min={1} max={50} value={dados.limiteConversas} onChange={(e) => setDados({ ...dados, limiteConversas: Number(e.target.value) })} />
          </label>
        </div>
        <label className="block">
          <span className="rotulo">{usuario ? "Nova senha (deixe vazio para manter)" : "Senha inicial"}</span>
          <input className="campo" type="password" minLength={8} required={!usuario} value={dados.senha} onChange={(e) => setDados({ ...dados, senha: e.target.value })} />
        </label>
        {dados.senha && (
          <label className="block">
            <span className="rotulo">Repita a senha</span>
            <input className="campo" type="password" autoComplete="new-password" value={confirmacao} onChange={(e) => setConfirmacao(e.target.value)} required />
          </label>
        )}
        {erroSenha && <p className="text-sm text-red-600">{erroSenha}</p>}
        {usuario?.totpAtivo && (
          <p className="flex items-center gap-3 text-sm text-stone-600">
            Verificação em duas etapas ligada.
            <button type="button" className="botao-leve" disabled={remover2fa.isPending || remover2fa.isSuccess} onClick={() => remover2fa.mutate()}>
              {remover2fa.isSuccess ? "Removida" : "Remover (perdeu o celular)"}
            </button>
          </p>
        )}
        <div>
          <span className="rotulo">Filas que atende</span>
          <div className="flex flex-wrap gap-2">
            {filas.map((f) => (
              <button type="button" key={f.id} onClick={() => alternarFila(f.id)} className={`rounded-full border px-3 py-1 text-sm ${dados.filas.includes(f.id) ? "border-marca bg-marca/10 text-marca" : "border-stone-300 text-stone-600"}`}>
                {f.nome}
              </button>
            ))}
          </div>
        </div>
        <details className="rounded-lg border border-stone-200 p-3">
          <summary className="cursor-pointer text-sm font-medium text-stone-600">Opções avançadas</summary>
          <label className="mt-3 block">
            <span className="rotulo">Sai sozinho após (minutos sem usar)</span>
            <input className="campo" type="number" min={5} max={720} placeholder="Padrão da empresa" value={dados.sessaoMinutos ?? ""} onChange={(e) => setDados({ ...dados, sessaoMinutos: e.target.value ? Number(e.target.value) : null })} />
            <span className="mt-1 block text-xs text-stone-500">Deixe vazio para usar o tempo padrão definido em Configurações.</span>
          </label>
        </details>
        {usuario && (
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={dados.ativo} onChange={(e) => setDados({ ...dados, ativo: e.target.checked })} /> Acesso ativo
          </label>
        )}
        {salvar.error && <p className="text-sm text-red-600">{salvar.error.message}</p>}
        <button className="botao w-full" disabled={salvar.isPending}>
          Salvar
        </button>
      </form>
    </Modal>
  );
}

function FormFila({ fila, usuarios, aoFechar }: { fila: Fila | null; usuarios: Usuario[]; aoFechar: () => void }) {
  const cliente = useQueryClient();
  const [dados, setDados] = useState({
    nome: fila?.nome ?? "",
    descricao: fila?.descricao ?? "",
    ordem: fila?.ordem ?? 0,
    ativa: fila?.ativa ?? true,
    membros: fila?.membros ?? [],
  });
  const salvar = useMutation({
    mutationFn: () => api(fila ? `/filas/${fila.id}` : "/filas", { metodo: fila ? "PUT" : "POST", corpo: dados }),
    onSuccess: () => {
      cliente.invalidateQueries({ queryKey: ["filas"] });
      cliente.invalidateQueries({ queryKey: ["usuarios"] });
      aoFechar();
    },
  });
  function enviar(e: FormEvent) {
    e.preventDefault();
    salvar.mutate();
  }
  const alternar = (id: number) => setDados({ ...dados, membros: dados.membros.includes(id) ? dados.membros.filter((m) => m !== id) : [...dados.membros, id] });

  return (
    <Modal titulo={fila ? "Editar fila" : "Nova fila"} aoFechar={aoFechar}>
      <form onSubmit={enviar} className="space-y-4">
        <div className="grid grid-cols-[1fr_6rem] gap-3">
          <label className="block">
            <span className="rotulo">Nome</span>
            <input className="campo" value={dados.nome} onChange={(e) => setDados({ ...dados, nome: e.target.value })} required minLength={2} />
          </label>
          <label className="block">
            <span className="rotulo">Ordem</span>
            <input className="campo" type="number" value={dados.ordem} onChange={(e) => setDados({ ...dados, ordem: Number(e.target.value) })} />
          </label>
        </div>
        <label className="block">
          <span className="rotulo">Descrição</span>
          <input className="campo" value={dados.descricao} onChange={(e) => setDados({ ...dados, descricao: e.target.value })} />
        </label>
        <div>
          <span className="rotulo">Quem atende</span>
          <div className="flex flex-wrap gap-2">
            {usuarios
              .filter((u) => u.ativo)
              .map((u) => (
                <button type="button" key={u.id} onClick={() => alternar(u.id)} className={`rounded-full border px-3 py-1 text-sm ${dados.membros.includes(u.id) ? "border-marca bg-marca/10 text-marca" : "border-stone-300 text-stone-600"}`}>
                  {u.nome}
                </button>
              ))}
          </div>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={dados.ativa} onChange={(e) => setDados({ ...dados, ativa: e.target.checked })} /> Aparece no menu do WhatsApp
        </label>
        {salvar.error && <p className="text-sm text-red-600">{salvar.error.message}</p>}
        <button className="botao w-full" disabled={salvar.isPending}>
          Salvar
        </button>
      </form>
    </Modal>
  );
}
