import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Esqueleto from "../componentes/Esqueleto";
import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { api } from "../lib/api";
import { useNumeroAnimado } from "../lib/movimento";
import { usePode } from "../lib/permissoes";
import { useEmpresa } from "../lib/sessao";

type IA = { chave: string; modelo: string; provedor: string; execucoes: number; tokensEntrada: number | null; tokensSaida: number | null; custoEstimado: string | null; tarifa: { entrada: string; saida: string } | null };
type WhatsApp = { categoria: string; quantidade: number; custoEstimado: string | null; tarifa: string | null };
type Relatorio = {
  conversasEntraram: number; conversasEncerradas: number; resolvidasIa: number;
  primeiraRespostaSegundos: number | null; ia: IA[]; whatsapp: WhatsApp[];
};
const DINHEIRO = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 6 });
const NUMERO = new Intl.NumberFormat("pt-BR");
const custo = (valor: string | null) => valor === null ? "Sem estimativa" : DINHEIRO.format(Number(valor));

function dataLocal(fuso: string) {
  const partes = new Intl.DateTimeFormat("en", { timeZone: fuso, year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts();
  return ["year", "month", "day"].map((tipo) => partes.find((parte) => parte.type === tipo)?.value).join("-");
}

export default function RelatoriosPage() {
  const { data: empresa } = useEmpresa();
  const [periodo, setPeriodo] = useState<{ inicio: string; fim: string } | null>(null);
  const gestor = usePode()("relatorios");
  const hoje = dataLocal(empresa?.fuso ?? "America/Sao_Paulo");
  const { inicio, fim } = periodo ?? { inicio: hoje.slice(0, 8) + "01", fim: hoje };
  const relatorio = useQuery({
    queryKey: ["relatorios", inicio, fim], enabled: gestor,
    queryFn: () => api<Relatorio>(`/relatorios?inicio=${inicio}&fim=${fim}`),
  });
  if (!gestor) return <Navigate to="/" replace />;
  const dados = relatorio.data;
  return (
    <div className="mx-auto max-w-6xl space-y-6 p-6 sm:p-8">
      <h1 className="text-2xl font-semibold">Relatórios</h1>
      <form className="flex flex-wrap items-end gap-3" onSubmit={(evento) => {
        evento.preventDefault();
        const campos = new FormData(evento.currentTarget);
        setPeriodo({ inicio: String(campos.get("inicio")), fim: String(campos.get("fim")) });
      }}>
        <label><span className="rotulo">Início</span><input className="campo" type="date" name="inicio" defaultValue={inicio} required /></label>
        <label><span className="rotulo">Fim</span><input className="campo" type="date" name="fim" defaultValue={fim} required /></label>
        <button className="botao">Aplicar período</button>
      </form>
      {relatorio.isPending && <Esqueleto linhas={5} rotulo="Carregando relatório" />}
      {relatorio.error && <p className="text-sm text-red-600" role="alert">{relatorio.error.message}</p>}
      {dados && (
        <>
          <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metrica nome="Conversas recebidas" numero={dados.conversasEntraram} />
            <Metrica nome="Conversas encerradas" numero={dados.conversasEncerradas} />
            <Metrica nome="Encerradas com IA" numero={dados.resolvidasIa} />
            <Metrica nome="Primeira resposta humana" numero={dados.primeiraRespostaSegundos === null ? null : dados.primeiraRespostaSegundos / 60} unidade=" min" />
          </dl>
          <section className="space-y-3">
            <h2 className="font-semibold">Consumo de IA</h2>
            {dados.ia.length === 0 && <p className="text-sm text-stone-500">Sem uso registrado no período.</p>}
            {dados.ia.map((item) => <LinhaConsumo key={item.chave} tipo="ia" item={item} />)}
          </section>
          <section className="space-y-3">
            <h2 className="font-semibold">Mensagens cobradas no WhatsApp Oficial</h2>
            {dados.whatsapp.length === 0 && <p className="text-sm text-stone-500">Sem cobranças informadas pela Meta no período.</p>}
            {dados.whatsapp.map((item) => <LinhaConsumo key={item.categoria} tipo="whatsapp" item={item} />)}
          </section>
        </>
      )}
    </div>
  );
}

/** Número que corre até o valor (contador com mola). */
function Metrica({ nome, numero, unidade = "" }: { nome: string; numero: number | null; unidade?: string }) {
  const animado = useNumeroAnimado(numero ?? 0);
  const texto = numero === null ? "—" : `${Number.isInteger(numero) ? NUMERO.format(Math.round(animado)) : NUMERO.format(Math.round(animado * 10) / 10)}${unidade}`;
  return <div className="revelar space-y-1 rounded-xl border border-stone-200 bg-white p-4"><dt className="text-sm text-stone-600">{nome}</dt><dd className="text-xl font-semibold tabular-nums">{texto}</dd></div>;
}

function LinhaConsumo(dados: { tipo: "ia"; item: IA } | { tipo: "whatsapp"; item: WhatsApp }) {
  const cliente = useQueryClient();
  const salvar = useMutation({
    mutationFn: (corpo: object) => api(`/relatorios/tarifas/${dados.tipo}`, { metodo: "PUT", corpo }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["relatorios"] }),
  });
  function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const campos = new FormData(evento.currentTarget);
    salvar.mutate(dados.tipo === "ia"
      ? { chave: dados.item.chave, entrada: campos.get("entrada"), saida: campos.get("saida") }
      : { categoria: dados.item.categoria, valor: campos.get("valor") });
  }
  return (
    <article className="revelar space-y-2 rounded-xl border border-stone-200 bg-white p-4">
      <h3 className="font-medium">{dados.tipo === "ia" ? `${dados.item.provedor} · ${dados.item.modelo}` : dados.item.categoria}</h3>
      <p className="text-sm text-stone-600">
        {dados.tipo === "ia"
          ? `${NUMERO.format(dados.item.execucoes)} execuções · ${dados.item.tokensEntrada ?? "—"} tokens de entrada · ${dados.item.tokensSaida ?? "—"} de saída`
          : `${NUMERO.format(dados.item.quantidade)} mensagens`}
      </p>
      <p className="text-sm">Custo estimado: {custo(dados.item.custoEstimado)}</p>
      <form className="flex flex-wrap items-end gap-2" onSubmit={enviar}>
        {dados.tipo === "ia" ? (
          <>
            <CampoTarifa nome="entrada" rotulo="R$ por milhão de tokens de entrada" valor={dados.item.tarifa?.entrada} />
            <CampoTarifa nome="saida" rotulo="R$ por milhão de tokens de saída" valor={dados.item.tarifa?.saida} />
          </>
        ) : <CampoTarifa nome="valor" rotulo="R$ por mensagem cobrada" valor={dados.item.tarifa ?? undefined} />}
        <button className="botao-leve" disabled={salvar.isPending}>Salvar tarifa</button>
        {salvar.error && <p className="text-sm text-red-600" role="alert">{salvar.error.message}</p>}
      </form>
    </article>
  );
}

function CampoTarifa({ nome, rotulo, valor }: { nome: string; rotulo: string; valor?: string }) {
  return <label><span className="rotulo">{rotulo}</span><input className="campo" type="number" name={nome} min={0} max={100000} step="0.000001" defaultValue={valor} required /></label>;
}
