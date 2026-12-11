"""Leitura de fontes e recuperação de trechos em português."""

import hashlib
import math
import textwrap
from datetime import timedelta
from html.parser import HTMLParser

import httpx
from sqlalchemy import case, delete, func, literal_column, or_, select

from app.config import configuracao
from app.db import FabricaSessao
from app.modelos import FonteConhecimento, TrechoConhecimento
from app.relogio import agora
from app.servicos import ia

LIMITE_CONTEUDO = 60000
PORTUGUES = literal_column("'portuguese'")


class ErroConhecimento(Exception):
    pass


class _TextoPagina(HTMLParser):
    IGNORAR = {"head", "script", "style", "nav", "footer", "noscript", "template"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ignorado: list[str] = []
        self.partes: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.IGNORAR:
            self.ignorado.append(tag)

    def handle_endtag(self, tag):
        if self.ignorado and self.ignorado[-1] == tag:
            self.ignorado.pop()

    def handle_data(self, data):
        if not self.ignorado and data.strip():
            self.partes.append(data.strip())


def _origem(url: httpx.URL) -> tuple[str, str, int | None]:
    return url.scheme, url.host, url.port


def ler_site(endereco: str) -> str:
    try:
        url = httpx.URL(endereco)
        origens = {_origem(httpx.URL(item.strip())) for item in configuracao().sites_conhecimento.split(",")}
        if url.scheme != "https" or not url.host or url.userinfo or _origem(url) not in origens:
            raise ErroConhecimento("O site precisa usar HTTPS e estar autorizado na instalação.")
        with (
            httpx.Client(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(8, connect=3)) as cliente,
            cliente.stream("GET", url, headers={"Accept": "text/html, text/plain"}) as resposta,
        ):
            resposta.raise_for_status()
            tipo = resposta.headers.get("Content-Type", "").split(";", 1)[0].lower()
            if tipo not in {"text/html", "text/plain"}:
                raise ErroConhecimento("Use uma página HTML ou um arquivo de texto.")
            corpo = bytearray()
            for bloco in resposta.iter_bytes():
                corpo.extend(bloco)
                if len(corpo) > 256000:
                    raise ErroConhecimento("A página excede o tamanho aceito.")
            texto = corpo.decode(resposta.encoding or "utf-8", errors="replace")
    except (httpx.HTTPError, httpx.InvalidURL, LookupError) as erro:
        raise ErroConhecimento("Não foi possível ler a página. Confira o endereço e a resposta do site.") from erro
    if tipo == "text/html":
        pagina = _TextoPagina()
        pagina.feed(texto)
        texto = "\n".join(pagina.partes)
    return texto.strip()[:LIMITE_CONTEUDO]


def substituir_trechos(banco, fonte: FonteConhecimento, conteudo: str) -> None:
    partes = textwrap.wrap(" ".join(conteudo.split()), width=1600)
    if not partes:
        raise ErroConhecimento("A fonte precisa conter texto.")
    banco.flush()
    banco.execute(delete(TrechoConhecimento).where(TrechoConhecimento.fonte_id == fonte.id))
    banco.add_all(TrechoConhecimento(fonte_id=fonte.id, texto=f"{fonte.titulo}\n\n{parte}") for parte in partes)


def _identidade_embeddings() -> str | None:
    config = configuracao()
    if not config.ia_embeddings_url or not config.ia_embeddings_modelo:
        return None
    return hashlib.sha256(f"{config.ia_embeddings_url}|{config.ia_embeddings_modelo}".encode()).hexdigest()


def _vetores(textos: list[str]) -> list[list[float]]:
    config = configuracao()
    try:
        url = httpx.URL(config.ia_embeddings_url)
    except httpx.InvalidURL as erro:
        raise ErroConhecimento("Configure o endereço base do provedor de busca semântica.") from erro
    if url.scheme not in {"http", "https"} or not url.host or url.userinfo or url.query or url.fragment:
        raise ErroConhecimento("Configure o endereço base do provedor de busca semântica.")
    if url.scheme == "http" and config.ia_embeddings_chave:
        raise ErroConhecimento("Use HTTPS ao enviar uma chave de busca semântica.")
    url = url.copy_with(path=url.path.rstrip("/") + "/embeddings")
    chave = config.ia_embeddings_chave
    try:
        resposta = ia.solicitar_provedor(url, {"Authorization": f"Bearer {chave}"} if chave else {}, {
            "model": config.ia_embeddings_modelo, "input": textos,
        })
        itens = sorted(resposta["data"], key=lambda item: item["index"])
        if [item["index"] for item in itens] != list(range(len(textos))):
            raise ValueError
        vetores = [[float(valor) for valor in item["embedding"]] for item in itens]
        if any(
            not 2 <= len(vetor) <= 4096 or not any(vetor)
            or not all(math.isfinite(valor) and abs(valor) < 1e6 for valor in vetor)
            for vetor in vetores
        ):
            raise ValueError
        return vetores
    except (ia.ErroIA, KeyError, TypeError, ValueError, OverflowError) as erro:
        raise ErroConhecimento("A busca semântica está indisponível.") from erro


def indexar_pendentes() -> None:
    modelo = _identidade_embeddings()
    if modelo is None:
        return
    with FabricaSessao.begin() as banco:
        trechos = list(banco.scalars(
            select(TrechoConhecimento).where(
                TrechoConhecimento.modelo_vetor.is_distinct_from(modelo),
                or_(TrechoConhecimento.vetor_tentar_em.is_(None), TrechoConhecimento.vetor_tentar_em <= agora()),
            ).order_by(TrechoConhecimento.id).limit(3).with_for_update(skip_locked=True)
        ))
        if not trechos:
            return
        try:
            vetores = _vetores([trecho.texto for trecho in trechos])
        except ErroConhecimento:
            for trecho in trechos:
                trecho.vetor_tentar_em = agora() + timedelta(minutes=5)
            return
        for trecho, vetor in zip(trechos, vetores, strict=True):
            trecho.vetor, trecho.modelo_vetor, trecho.vetor_tentar_em = vetor, modelo, None


def buscar(banco, pergunta: str) -> list[tuple[FonteConhecimento, TrechoConhecimento]]:
    consulta = select(FonteConhecimento, TrechoConhecimento).join(TrechoConhecimento)
    documento = func.to_tsvector(PORTUGUES, TrechoConhecimento.texto)
    termos = func.plainto_tsquery(PORTUGUES, pergunta)
    linhas = banco.execute(consulta.where(documento.op("@@")(termos))
                           .order_by(func.ts_rank_cd(documento, termos).desc()).limit(12)).all()
    modelo = _identidade_embeddings()
    if modelo:
        try:
            vetor = _vetores([pergunta])[0]
        except ErroConhecimento:
            vetor = None
        if vetor:
            distancia = case((
                func.vector_dims(TrechoConhecimento.vetor) == len(vetor),
                TrechoConhecimento.vetor.cosine_distance(vetor),
            ))
            linhas.extend(banco.execute(consulta.where(
                TrechoConhecimento.modelo_vetor == modelo,
                distancia < 0.45,
            ).order_by(distancia).limit(12)).all())
    fontes = {}
    for fonte, trecho in linhas:
        fontes.setdefault(fonte.id, (fonte, trecho))
    return list(fontes.values())[:5]
