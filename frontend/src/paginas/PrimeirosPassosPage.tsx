import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import Icone, { type NomeIcone } from "../componentes/Icone";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";
import type { Conversa, Usuario } from "../lib/tipos";

const CHAVE = "atendimento.passosFeitos";

type Passo = {
  id: string;
  titulo: string;
  texto: string;
  icone: NomeIcone;
  link: string;
  acao: string;
  feito?: boolean; // conferido sozinho; sem valor, a pessoa marca como feito
  opcional?: boolean;
};

/** Guia depois da instalação: um passo de cada vez, na ordem que faz sentido (foco por etapas). */
export default function PrimeirosPassosPage() {
  const { usuario } = useSessao();
  const [marcados, setMarcados] = useState<string[]>(() => JSON.parse(localStorage.getItem(CHAVE) ?? "[]"));
  const marcar = (id: string) => {
    const novos = marcados.includes(id) ? marcados.filter((m) => m !== id) : [...marcados, id];
    localStorage.setItem(CHAVE, JSON.stringify(novos));
    setMarcados(novos);
  };
  const { data: whatsapp } = useQuery({ queryKey: ["whatsapp-passos"], queryFn: () => api<{ estado: string }>("/conecta/estado"), retry: false });
  const { data: oficial } = useQuery({ queryKey: ["oficial"], queryFn: () => api<{ numeroId: string | null; temToken: boolean }>("/oficial/configuracao"), retry: false });
  const { data: usuarios = [] } = useQuery({ queryKey: ["usuarios"], queryFn: () => api<Usuario[]>("/usuarios") });
  const { data: conversas = [] } = useQuery({ queryKey: ["conversas", "todas", ""], queryFn: () => api<Conversa[]>("/conversas?caixa=todas") });
  const { data: encerradas = [] } = useQuery({ queryKey: ["conversas", "encerradas", ""], queryFn: () => api<Conversa[]>("/conversas?caixa=encerradas") });
  const { data: assistentes = [] } = useQuery({ queryKey: ["assistentes-passos"], queryFn: () => api<unknown[]>("/assistentes-ia"), retry: false });

  const passos: Passo[] = [
    { id: "empresa", titulo: "Revise os dados da empresa", texto: "Nome, cor, logo, horário de atendimento e as mensagens de boas-vindas e fora do horário.", icone: "ajustes", link: "/configuracoes/empresa", acao: "Abrir empresa" },
    { id: "filas", titulo: "Monte os setores (filas)", texto: "São as opções que o cliente escolhe no WhatsApp, como Vendas ou Financeiro.", icone: "fila", link: "/equipe/filas", acao: "Abrir filas" },
    { id: "equipe", titulo: "Cadastre a equipe", texto: "Adicione as pessoas, coloque cada uma nas suas filas e dê um papel.", icone: "equipe", link: "/equipe/pessoas", acao: "Abrir equipe", feito: usuarios.length > 1 },
    { id: "teste", titulo: "Faça um teste como cliente", texto: "Mande uma mensagem pelo simulador e atenda no painel. Nada sai para o WhatsApp.", icone: "celular", link: "/testar", acao: "Abrir simulador", feito: conversas.length + encerradas.length > 0 },
    { id: "whatsapp", titulo: "Conecte o WhatsApp", texto: "Por QR Code (número do celular) ou pela API oficial da Meta. Ligue o modo teste antes, se quiser responder só a números conhecidos.", icone: "whatsapp", link: "/configuracoes/whatsapp", acao: "Conectar", feito: whatsapp?.estado === "conectado" || !!(oficial?.numeroId && oficial.temToken) },
    { id: "seguranca", titulo: "Proteja sua conta", texto: "Ligue a verificação em duas etapas com um aplicativo autenticador.", icone: "cadeado", link: "/conta", acao: "Abrir minha conta", feito: !!usuario?.totpAtivo },
    { id: "ia", titulo: "Ligue a IA", texto: "Cadastre a chave do provedor e a base de conhecimento para a IA responder dúvidas comuns.", icone: "ia", link: "/configuracoes/ia", acao: "Configurar IA", feito: assistentes.length > 0, opcional: true },
  ];
  const concluido = (p: Passo) => p.feito ?? marcados.includes(p.id);
  const feitos = passos.filter(concluido).length;
  const proximo = passos.find((p) => !concluido(p));

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-8">
      <div>
        <h1 className="text-2xl font-semibold">Primeiros passos</h1>
        <p className="text-sm text-stone-500">Siga na ordem. Cada passo leva poucos minutos e dá para voltar aqui quando quiser.</p>
      </div>
      <div>
        <div className="mb-1 flex justify-between text-xs text-stone-500">
          <span>{feitos} de {passos.length} feitos</span>
          {!proximo && <span className="font-medium text-emerald-700">Tudo pronto!</span>}
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-stone-200">
          <div className="h-full rounded-full bg-marca transition-[width] duration-500" style={{ width: `${(feitos / passos.length) * 100}%` }} />
        </div>
      </div>
      <ol className="space-y-3">
        {passos.map((p, i) => {
          const ok = concluido(p);
          const atual = p === proximo;
          return (
            <li key={p.id} className={`revelar rounded-xl border bg-white p-5 transition-[opacity,filter,box-shadow] duration-200 ${atual ? "border-marca/40 shadow-sm ring-2 ring-marca/10" : "border-stone-200"} ${!atual && !ok ? "opacity-70" : ""}`}>
              <div className="flex items-start gap-4">
                <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full ${ok ? "pulso-sucesso relative bg-emerald-100 text-emerald-700" : atual ? "bg-marca text-white" : "bg-stone-100 text-stone-500"}`}>
                  {ok ? <Icone nome="ok" className="h-4 w-4" /> : <span className="text-sm font-semibold">{i + 1}</span>}
                </span>
                <div className="min-w-0 flex-1">
                  <p className={`font-medium ${ok ? "text-stone-500 line-through decoration-stone-300" : ""}`}>
                    {p.titulo} {p.opcional && <span className="ml-1 rounded bg-stone-100 px-1.5 py-0.5 text-[10px] font-normal text-stone-500 no-underline">opcional</span>}
                  </p>
                  {(atual || !ok) && <p className="mt-1 text-sm text-stone-500">{p.texto}</p>}
                  {(atual || !ok) && (
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <Link to={p.link} className={atual ? "botao" : "botao-leve"}>
                        <Icone nome={p.icone} className="h-4 w-4" /> {p.acao}
                      </Link>
                      {p.feito === undefined && (
                        <button className="rounded-lg px-3 py-2 text-sm text-stone-500 hover:bg-stone-100" onClick={() => marcar(p.id)}>Marcar como feito</button>
                      )}
                    </div>
                  )}
                </div>
                {ok && p.feito === undefined && (
                  <button className="rounded-lg px-2 py-1 text-xs text-stone-400 hover:bg-stone-100" onClick={() => marcar(p.id)}>Desfazer</button>
                )}
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
