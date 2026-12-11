import copy

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.dependencias import Banco, Logado, exige
from app.esquemas import Ativar, FluxoCompleto, FluxoEntrada, FluxoNovo, FluxoResumo
from app.modelos import AssistenteIA, Conversa, Fila, Fluxo
from app.relogio import agora
from app.servicos.fluxos import TIPOS_GATILHO, grafo_inicial, validar_grafo

rotas = APIRouter(prefix="/api/fluxos", tags=["automações"])
Acesso = exige("automacoes")


def _resumo(f: Fluxo) -> dict:
    return {**{c: getattr(f, c) for c in ("id", "nome", "descricao", "ativo", "prioridade", "gatilho", "publico",
                                          "versao", "atualizado_em")},
            "publicado_em_dia": f.publicado is not None and f.publicado == f.rascunho}


def _fluxo(banco, fluxo_id: int) -> Fluxo:
    fluxo = banco.get(Fluxo, fluxo_id)
    if fluxo is None:
        raise HTTPException(404, "Automação não encontrada")
    return fluxo


def _limpar_publico(publico: dict) -> dict:
    return {
        "numeros": [str(n).strip() for n in publico.get("numeros", []) if str(n).strip()],
        "etiquetas": [str(e).strip() for e in publico.get("etiquetas", []) if str(e).strip()],
    }


def _limpar_gatilho(gatilho: dict) -> dict:
    tipo = gatilho.get("tipo", "palavra_chave")
    if tipo not in TIPOS_GATILHO:
        raise HTTPException(422, "Gatilho inválido")
    palavras = [str(p).strip() for p in gatilho.get("palavras", []) if str(p).strip()]
    return {"tipo": tipo, "palavras": palavras}


@rotas.get("")
def listar(banco: Banco, _: Logado) -> list[FluxoResumo]:
    return [FluxoResumo(**_resumo(f)) for f in banco.scalars(select(Fluxo).order_by(Fluxo.nome))]


@rotas.post("", status_code=201)
def criar(dados: FluxoNovo, banco: Banco, _: Acesso) -> FluxoCompleto:
    fluxo = Fluxo(nome=dados.nome, descricao=dados.descricao, gatilho={"tipo": "palavra_chave", "palavras": []},
                  publico={"numeros": [], "etiquetas": []}, rascunho=grafo_inicial(),
                  criado_em=agora(), atualizado_em=agora())
    banco.add(fluxo)
    banco.commit()
    return FluxoCompleto(**_resumo(fluxo), rascunho=fluxo.rascunho)


@rotas.get("/{fluxo_id}")
def ver(fluxo_id: int, banco: Banco, _: Logado) -> FluxoCompleto:
    fluxo = _fluxo(banco, fluxo_id)
    return FluxoCompleto(**_resumo(fluxo), rascunho=fluxo.rascunho)


@rotas.put("/{fluxo_id}")
def salvar(fluxo_id: int, dados: FluxoEntrada, banco: Banco, _: Acesso) -> FluxoCompleto:
    fluxo = _fluxo(banco, fluxo_id)
    fluxo.nome, fluxo.descricao, fluxo.prioridade = dados.nome, dados.descricao, dados.prioridade
    fluxo.gatilho = _limpar_gatilho(dados.gatilho or fluxo.gatilho)
    fluxo.publico = _limpar_publico(dados.publico)
    if dados.rascunho is not None:
        fluxo.rascunho = {"nos": dados.rascunho.get("nos", []), "ligacoes": dados.rascunho.get("ligacoes", [])}
    fluxo.atualizado_em = agora()
    banco.commit()
    return FluxoCompleto(**_resumo(fluxo), rascunho=fluxo.rascunho)


@rotas.post("/{fluxo_id}/publicar")
def publicar(fluxo_id: int, banco: Banco, _: Acesso) -> FluxoCompleto:
    fluxo = _fluxo(banco, fluxo_id)
    filas = set(banco.scalars(select(Fila.id)))
    assistentes = set(banco.scalars(select(AssistenteIA.id)))
    erros = validar_grafo(fluxo.rascunho, filas, assistentes)
    if (fluxo.gatilho or {}).get("tipo") == "palavra_chave" and not (fluxo.gatilho or {}).get("palavras"):
        erros.append("Informe pelo menos uma palavra-chave no gatilho.")
    if erros:
        raise HTTPException(422, " ".join(erros))
    fluxo.publicado = copy.deepcopy(fluxo.rascunho)
    fluxo.versao += 1
    fluxo.ativo = True
    fluxo.atualizado_em = agora()
    banco.commit()
    return FluxoCompleto(**_resumo(fluxo), rascunho=fluxo.rascunho)


@rotas.put("/{fluxo_id}/ativo")
def ativar(fluxo_id: int, dados: Ativar, banco: Banco, _: Acesso) -> FluxoResumo:
    fluxo = _fluxo(banco, fluxo_id)
    if dados.ativo and fluxo.publicado is None:
        raise HTTPException(409, "Publique a automação antes de ativar")
    fluxo.ativo = dados.ativo
    banco.commit()
    return FluxoResumo(**_resumo(fluxo))


@rotas.post("/{fluxo_id}/duplicar", status_code=201)
def duplicar(fluxo_id: int, banco: Banco, _: Acesso) -> FluxoCompleto:
    origem = _fluxo(banco, fluxo_id)
    copia = Fluxo(nome=f"{origem.nome} (cópia)", descricao=origem.descricao, prioridade=origem.prioridade,
                  gatilho=origem.gatilho, publico=origem.publico, rascunho=copy.deepcopy(origem.rascunho),
                  criado_em=agora(), atualizado_em=agora())
    banco.add(copia)
    banco.commit()
    return FluxoCompleto(**_resumo(copia), rascunho=copia.rascunho)


@rotas.delete("/{fluxo_id}", status_code=204)
def apagar(fluxo_id: int, banco: Banco, _: Acesso) -> None:
    fluxo = _fluxo(banco, fluxo_id)
    em_uso = banco.scalar(select(Conversa.id).where(Conversa.fluxo_id == fluxo.id).limit(1))
    if em_uso:
        raise HTTPException(409, "Há conversas usando esta automação agora. Desative em vez de apagar.")
    banco.delete(fluxo)
    banco.commit()
