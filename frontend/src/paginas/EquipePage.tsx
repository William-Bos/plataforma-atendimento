import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import Avatar from "../componentes/Avatar";
import Modal from "../componentes/Modal";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";
import type { Fila, Usuario } from "../lib/tipos";

const PRESENCAS = { ONLINE: ["Disponível", "bg-emerald-500"], AUSENTE: ["Ausente", "bg-amber-400"], OFFLINE: ["Offline", "bg-stone-300"] } as const;

export default function EquipePage() {
  const { usuario } = useSessao();
  const gestao = usuario?.perfil === "GESTOR";
  const { data: usuarios = [] } = useQuery({ queryKey: ["usuarios"], queryFn: () => api<Usuario[]>("/usuarios") });
  const { data: filas = [] } = useQuery({ queryKey: ["filas"], queryFn: () => api<Fila[]>("/filas") });
  const [editandoUsuario, setEditandoUsuario] = useState<Usuario | "novo" | null>(null);
  const [editandoFila, setEditandoFila] = useState<Fila | "nova" | null>(null);

  return (
    <div className="mx-auto max-w-5xl space-y-10 p-8">
      <section>
        <div className="mb-4 flex items-end justify-between">
          <div>
            <h1 className="text-2xl font-semibold">Equipe</h1>
            <p className="text-sm text-stone-500">Quem está disponível recebe conversas das suas filas, até o limite de cada um.</p>
          </div>
          {gestao && (
            <button className="botao" onClick={() => setEditandoUsuario("novo")}>
              Adicionar pessoa
            </button>
          )}
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {usuarios.map((u) => (
            <button
              key={u.id}
              disabled={!gestao}
              onClick={() => setEditandoUsuario(u)}
              className={`flex items-center gap-3 rounded-xl border border-stone-200 bg-white p-4 text-left enabled:hover:border-marca/40 ${u.ativo ? "" : "opacity-50"}`}
            >
              <Avatar nome={u.nome} />
              <div className="min-w-0 flex-1">
                <p className="font-medium">
                  {u.nome} {!u.ativo && <span className="text-xs text-stone-400">(desativado)</span>}
                </p>
                <p className="truncate text-xs text-stone-500">
                  {u.perfil === "GESTOR" ? "Gestão" : "Atendimento"} · até {u.limiteConversas} conversas · {u.filas.map((f) => f.nome).join(", ") || "sem fila"}
                </p>
              </div>
              <span className="flex items-center gap-1.5 text-xs text-stone-500">
                <span className={`h-2 w-2 rounded-full ${PRESENCAS[u.presenca][1]}`} />
                {PRESENCAS[u.presenca][0]}
              </span>
            </button>
          ))}
        </div>
      </section>

      <section>
        <div className="mb-4 flex items-end justify-between">
          <div>
            <h2 className="text-xl font-semibold">Filas</h2>
            <p className="text-sm text-stone-500">Os setores que o cliente escolhe no WhatsApp, na ordem em que aparecem.</p>
          </div>
          {gestao && (
            <button className="botao" onClick={() => setEditandoFila("nova")}>
              Nova fila
            </button>
          )}
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          {filas.map((f) => (
            <button key={f.id} disabled={!gestao} onClick={() => setEditandoFila(f)} className={`rounded-xl border border-stone-200 bg-white p-4 text-left enabled:hover:border-marca/40 ${f.ativa ? "" : "opacity-50"}`}>
              <p className="font-medium">{f.nome}</p>
              <p className="mb-3 text-xs text-stone-500">{f.descricao}</p>
              <p className="text-xs text-stone-600">
                {f.membros.length} {f.membros.length === 1 ? "pessoa" : "pessoas"} · <span className={f.esperando ? "font-medium text-amber-700" : ""}>{f.esperando} esperando</span>
              </p>
            </button>
          ))}
        </div>
      </section>

      {editandoUsuario && <FormUsuario usuario={editandoUsuario === "novo" ? null : editandoUsuario} filas={filas} aoFechar={() => setEditandoUsuario(null)} />}
      {editandoFila && <FormFila fila={editandoFila === "nova" ? null : editandoFila} usuarios={usuarios} aoFechar={() => setEditandoFila(null)} />}
    </div>
  );
}

function FormUsuario({ usuario, filas, aoFechar }: { usuario: Usuario | null; filas: Fila[]; aoFechar: () => void }) {
  const cliente = useQueryClient();
  const [dados, setDados] = useState({
    nome: usuario?.nome ?? "",
    email: usuario?.email ?? "",
    perfil: usuario?.perfil ?? "ATENDENTE",
    limiteConversas: usuario?.limiteConversas ?? 5,
    senha: "",
    filas: usuario?.filas.map((f) => f.id) ?? [],
    ativo: usuario?.ativo ?? true,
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
            <span className="rotulo">Perfil</span>
            <select className="campo" value={dados.perfil} onChange={(e) => setDados({ ...dados, perfil: e.target.value as Usuario["perfil"] })}>
              <option value="ATENDENTE">Atendimento</option>
              <option value="GESTOR">Gestão</option>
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
