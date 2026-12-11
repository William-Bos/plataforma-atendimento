from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.modelos import AssistenteIA
from app.servicos import conhecimento, ia, memoria_ia


@dataclass(frozen=True)
class RespostaContextual:
    texto: str
    tokens_entrada: int | None
    tokens_saida: int | None
    orientacoes: list[str]
    fontes: list[str]


class SemFontesIA(ia.ErroIA):
    pass


def responder(
    banco: Session, assistente: AssistenteIA, pergunta: str, *,
    rascunho: bool = False, exigir_fontes: bool = False, memoria_individual: str = "",
) -> RespostaContextual:
    from app.servicos.fluxos import normalizar

    regras = assistente.orientacoes_rascunho if rascunho else assistente.orientacoes_publicadas
    mensagem = normalizar(pergunta)
    orientacoes = [
        regra["instrucao"] for regra in regras
        if not regra["palavras"] or any(
            (termo := normalizar(palavra)) and termo in mensagem for palavra in regra["palavras"]
        )
    ][:3]
    aprovada = memoria_ia.resposta_aprovada(banco, assistente.id, pergunta)
    if aprovada and not rascunho:
        return RespostaContextual(aprovada, 0, 0, [], ["Resposta aprovada pela gestão"])
    fontes = conhecimento.buscar(banco, pergunta[:400])
    if exigir_fontes and not fontes:
        raise SemFontesIA("A base de conhecimento não tem fontes para esta pergunta.", 409)
    resposta = ia.responder(
        assistente, pergunta, orientacoes=orientacoes, memoria_individual=memoria_individual,
        fontes=[{"titulo": fonte.titulo, "texto": trecho.texto} for fonte, trecho in fontes],
    )
    return RespostaContextual(
        resposta.texto, resposta.tokens_entrada, resposta.tokens_saida, orientacoes,
        [fonte.titulo for fonte, _ in fontes],
    )
