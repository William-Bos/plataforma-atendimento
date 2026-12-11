"""Automações feitas de blocos: validação do desenho, gatilhos, público e execução.

Um fluxo é um grafo: `{"nos": [{"id", "tipo", "dados", "posicao"}], "ligacoes": [{"id", "de", "saida", "para"}]}`.
Cada bloco tem saídas nomeadas (`saida`); a ligação diz para qual bloco seguir por aquela saída.

A execução anda bloco a bloco até parar em um bloco que espera o contato (botões, pergunta), em uma espera
de tempo, ou no fim. O estado fica na conversa (`fluxo_id`, `fluxo_no`, `fluxo_estado`, `fluxo_espera_ate`).
"""

import copy
import re
import unicodedata
from datetime import timedelta
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select

from app.config import configuracao
from app.modelos import AssistenteIA, Conversa, EstadoConversa, EventoConversa, Fila, Fluxo, HorarioAgenda, TipoCanal
from app.relogio import agora
from app.servicos import agenda, assistentes, ia, memoria_ia
from app.servicos.destinos import endereco_autorizado
from app.servicos.horario import DIAS, dentro_do_horario

MAX_PASSOS = 200  # trava contra loops sem fim em uma única rodada
MAX_TENTATIVAS_PERGUNTA = 3

TIPOS_GATILHO = {"palavra_chave", "primeira_mensagem", "fora_horario", "qualquer"}
OPERADORES = {"igual", "diferente", "contem", "nao_contem", "comeca_com", "maior", "menor", "vazio", "nao_vazio",
              "em_lista"}

# bloco -> função que devolve as saídas, a partir dos dados do bloco
SAIDAS = {
    "inicio": lambda d: ["padrao"],
    "mensagem": lambda d: ["padrao"],
    "responder_ia": lambda d: ["ok", "sem_contexto", "erro"],
    "agenda": lambda d: ["ok", "indisponivel"],
    "botoes": lambda d: [o["id"] for o in d.get("opcoes", [])] + ["outro"],
    "pergunta": lambda d: ["ok", "invalido"],
    "condicao": lambda d: ["sim", "nao"],
    "loop": lambda d: ["corpo", "fim"],
    "esperar": lambda d: ["padrao"],
    "definir_variavel": lambda d: ["padrao"],
    "etiquetar": lambda d: ["padrao"],
    "webhook": lambda d: ["ok", "erro"],
    "transferir_fila": lambda d: [],
    "encerrar": lambda d: [],
    "fim": lambda d: [],
}


def saidas_do_no(no: dict) -> list[str]:
    funcao = SAIDAS.get(no.get("tipo"))
    return funcao(no.get("dados") or {}) if funcao else []


def grafo_inicial() -> dict:
    return {
        "nos": [
            {"id": "inicio", "tipo": "inicio", "dados": {}, "posicao": {"x": 40, "y": 120}},
            {"id": "n1", "tipo": "mensagem", "dados": {"texto": "Olá, {{nome}}! Como posso ajudar?"},
             "posicao": {"x": 300, "y": 100}},
            {"id": "n2", "tipo": "fim", "dados": {}, "posicao": {"x": 620, "y": 140}},
        ],
        "ligacoes": [
            {"id": "l1", "de": "inicio", "saida": "padrao", "para": "n1"},
            {"id": "l2", "de": "n1", "saida": "padrao", "para": "n2"},
        ],
    }


# ---------- validação ----------

def validar_grafo(grafo: dict, filas_existentes: set[int], assistentes_existentes: set[int]) -> list[str]:
    """Erros que impedem a publicação (lista vazia = pode publicar)."""
    erros: list[str] = []
    nos = {n["id"]: n for n in grafo.get("nos", [])}
    if sum(1 for n in nos.values() if n.get("tipo") == "inicio") != 1:
        erros.append("O fluxo precisa de exatamente um bloco Início.")
    ligadas: dict[tuple[str, str], str] = {}
    for lig in grafo.get("ligacoes", []):
        de, para, saida = lig.get("de"), lig.get("para"), lig.get("saida")
        if de not in nos or para not in nos:
            erros.append("Há uma ligação para um bloco que não existe.")
            continue
        if saida not in saidas_do_no(nos[de]):
            erros.append(f"O bloco “{_nome(nos[de])}” não tem a saída “{saida}”.")
            continue
        ligadas[(de, saida)] = para
    for no in nos.values():
        nome, dados, tipo = _nome(no), no.get("dados") or {}, no.get("tipo")
        if tipo not in SAIDAS:
            erros.append(f"Bloco desconhecido: {tipo}.")
            continue
        if tipo in ("mensagem", "botoes", "pergunta") and not str(dados.get("texto", "")).strip():
            erros.append(f"O bloco “{nome}” está sem texto.")
        if tipo == "responder_ia":
            codigo = dados.get("assistente_id")
            if type(codigo) is not int or codigo not in assistentes_existentes:
                erros.append(f"O bloco “{nome}” precisa de um assistente existente.")
            if not str(dados.get("pergunta", "")).strip():
                erros.append(f"O bloco “{nome}” precisa indicar o texto enviado à IA.")
        if tipo == "botoes":
            ops = dados.get("opcoes", [])
            if not ops:
                erros.append(f"O bloco “{nome}” precisa de pelo menos uma opção.")
            if len({o["id"] for o in ops}) != len(ops):
                erros.append(f"O bloco “{nome}” tem opções repetidas.")
        if tipo in ("pergunta", "definir_variavel") and not _nome_variavel(dados.get("variavel", "")):
            erros.append(f"O bloco “{nome}” precisa de um nome de variável (letras, números e _).")
        if tipo == "condicao" or (tipo == "loop" and dados.get("modo") == "enquanto"):
            regras = dados.get("regras", [])
            if not regras:
                erros.append(f"O bloco “{nome}” precisa de pelo menos uma regra.")
            for regra in regras:
                if regra.get("operador") not in OPERADORES or not str(regra.get("variavel", "")).strip():
                    erros.append(f"O bloco “{nome}” tem uma regra incompleta.")
        if tipo == "loop":
            if dados.get("modo", "vezes") == "vezes" and not (1 <= int(dados.get("vezes", 0) or 0) <= 100):
                erros.append(f"O bloco “{nome}” precisa repetir de 1 a 100 vezes.")
            if (no["id"], "corpo") not in ligadas:
                erros.append(f"O bloco “{nome}” precisa de um caminho em “Repetir”.")
        if tipo == "esperar" and not (1 <= int(dados.get("quantidade", 0) or 0) <= 10_000):
            erros.append(f"O bloco “{nome}” precisa de um tempo de espera válido.")
        if tipo == "etiquetar" and not str(dados.get("etiqueta", "")).strip():
            erros.append(f"O bloco “{nome}” precisa de uma etiqueta.")
        if tipo == "webhook" and urlparse(str(dados.get("url", ""))).scheme not in ("http", "https"):
            erros.append(f"O bloco “{nome}” precisa de um endereço http ou https.")
        if tipo == "transferir_fila" and dados.get("fila_id") not in filas_existentes:
            erros.append(f"O bloco “{nome}” precisa de uma fila existente.")
        if tipo not in ("inicio", "fim", "encerrar", "transferir_fila"):
            for saida in saidas_do_no(no):
                if saida in ("outro", "invalido", "erro", "sem_contexto"):
                    continue  # saídas de tratamento de erro podem ficar soltas
                if (no["id"], saida) not in ligadas:
                    erros.append(f"O bloco “{nome}” tem uma saída sem ligação ({_rotulo_saida(saida, dados)}).")
        elif tipo == "inicio" and (no["id"], "padrao") not in ligadas:
            erros.append("O bloco Início precisa estar ligado a outro bloco.")
    return list(dict.fromkeys(erros))


def _nome(no: dict) -> str:
    return (no.get("dados") or {}).get("titulo") or NOMES.get(no.get("tipo"), str(no.get("tipo")))


def _rotulo_saida(saida: str, dados: dict) -> str:
    for o in dados.get("opcoes", []):
        if o["id"] == saida:
            return o["texto"]
    return {"padrao": "seguinte", "ok": "ok", "sim": "sim", "nao": "não", "corpo": "repetir", "fim": "depois"}.get(
        saida, saida)


NOMES = {
    "inicio": "Início", "mensagem": "Mensagem", "responder_ia": "Responder com IA",
    "botoes": "Botões", "pergunta": "Pergunta",
    "condicao": "Condição", "loop": "Repetição", "esperar": "Esperar", "definir_variavel": "Variável",
    "etiquetar": "Etiqueta", "webhook": "Webhook", "transferir_fila": "Transferir para fila",
    "agenda": "Agenda", "encerrar": "Encerrar", "fim": "Fim",
}


def _nome_variavel(texto: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", str(texto).strip()))


# ---------- texto e comparações ----------

def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().split())


def so_digitos(texto: str) -> str:
    return re.sub(r"\D", "", str(texto))


def mesmo_numero(a: str, b: str) -> bool:
    """Compara telefones ignorando formatação e o 9 extra de celular (últimos 8 dígitos)."""
    da, db = so_digitos(a), so_digitos(b)
    return len(da) >= 8 and len(db) >= 8 and da[-8:] == db[-8:]


_VARIAVEL = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")


def interpolar(texto: str, contexto: dict[str, str]) -> str:
    return _VARIAVEL.sub(lambda m: str(contexto.get(m.group(1), "")), texto)


def _numero(texto: str) -> float | None:
    try:
        return float(str(texto).strip().replace(",", "."))
    except ValueError:
        return None


def comparar(esquerda: str, operador: str, direita: str) -> bool:
    e, d = str(esquerda), str(direita)
    if operador == "vazio":
        return not e.strip()
    if operador == "nao_vazio":
        return bool(e.strip())
    if operador == "igual":
        return normalizar(e) == normalizar(d)
    if operador == "diferente":
        return normalizar(e) != normalizar(d)
    if operador == "contem":
        return normalizar(d) in normalizar(e)
    if operador == "nao_contem":
        return normalizar(d) not in normalizar(e)
    if operador == "comeca_com":
        return normalizar(e).startswith(normalizar(d))
    if operador in ("maior", "menor"):
        ne, nd = _numero(e), _numero(d)
        ordem = (ne > nd) - (ne < nd) if ne is not None and nd is not None else (e > d) - (e < d)
        return ordem > 0 if operador == "maior" else ordem < 0
    if operador == "em_lista":
        itens = [i.strip() for i in re.split(r"[,\n;]", d) if i.strip()]
        return any(mesmo_numero(e, i) if len(so_digitos(i)) >= 8 else normalizar(e) == normalizar(i) for i in itens)
    return False


def avaliar(regras: list[dict], combinador: str, contexto: dict[str, str], ) -> bool:
    resultados = [
        comparar(contexto.get(str(r.get("variavel", "")).strip(), ""), r.get("operador", ""),
                 interpolar(str(r.get("valor", "")), contexto))
        for r in regras
    ]
    if not resultados:
        return False
    return any(resultados) if combinador == "ou" else all(resultados)


# ---------- gatilho e público ----------

def publico_confere(fluxo: Fluxo, conversa: Conversa) -> bool:
    publico = fluxo.publico or {}
    numeros, etiquetas = publico.get("numeros") or [], publico.get("etiquetas") or []
    if not numeros and not etiquetas:
        return True
    if any(mesmo_numero(conversa.contato.telefone, n) for n in numeros):
        return True
    tem = {normalizar(e) for e in conversa.contato.etiquetas or []}
    return any(normalizar(e) in tem for e in etiquetas)


def gatilho_confere(fluxo: Fluxo, texto: str, nova: bool, dentro_horario: bool) -> bool:
    gatilho = fluxo.gatilho or {}
    tipo = gatilho.get("tipo")
    if tipo == "qualquer":
        return True
    if tipo == "primeira_mensagem":
        return nova
    if tipo == "fora_horario":
        return not dentro_horario
    if tipo == "palavra_chave":
        limpo = normalizar(texto)
        return any(normalizar(p) and normalizar(p) in limpo for p in gatilho.get("palavras") or [])
    return False


def _chamar_webhook(url: str, metodo: str, corpo: str) -> tuple[int, str]:
    """Chamada HTTP do bloco Webhook (separada para os testes poderem trocá-la)."""
    destino = endereco_autorizado(url, configuracao().integracoes_origens)
    if metodo not in {"GET", "POST", "PUT", "PATCH", "DELETE"} or len(corpo.encode()) > 64000:
        raise httpx.RequestError("Método ou conteúdo do webhook inválido")
    with (
        httpx.Client(timeout=8, trust_env=False, follow_redirects=False) as cliente,
        cliente.stream(metodo, destino, content=corpo.encode() if corpo else None,
                       headers={"Content-Type": "application/json", "Accept-Encoding": "identity"}) as resposta,
    ):
        lido = bytearray()
        for parte in resposta.iter_bytes():
            lido.extend(parte[:16000 - len(lido)])
            if len(lido) >= 16000:
                break
        return resposta.status_code, lido.decode("utf-8", errors="replace")[:4000]


def _campo_json(texto: str, caminho: str) -> str:
    import json

    try:
        valor = json.loads(texto)
        for parte in caminho.split("."):
            valor = valor[int(parte)] if isinstance(valor, list) else valor[parte]
        return str(valor)
    except (ValueError, KeyError, IndexError, TypeError):
        return ""


# ---------- motor ----------

class Motor:
    def __init__(self, atendimento):
        self.a = atendimento
        self.s = atendimento.s

    # -- escolha e início --

    def escolher(self, conversa: Conversa, texto: str, nova: bool) -> Fluxo | None:
        dentro = dentro_do_horario(self.a.empresa(), agora())
        ativos = self.s.scalars(select(Fluxo).where(Fluxo.ativo, Fluxo.publicado.is_not(None))
                                .order_by(Fluxo.prioridade.desc(), Fluxo.id))
        for fluxo in ativos:
            if publico_confere(fluxo, conversa) and gatilho_confere(fluxo, texto, nova, dentro):
                return fluxo
        return None

    def iniciar(self, conversa: Conversa, fluxo: Fluxo, texto: str, rascunho: bool = False) -> None:
        grafo = fluxo.rascunho if rascunho else fluxo.publicado
        conversa.fluxo_id = fluxo.id
        conversa.fluxo_estado = {
            "variaveis": {"mensagem": texto}, "loops": {}, "tentativas": {}, "rascunho": rascunho,
        }
        conversa.fluxo_espera_ate = None
        self._evento(conversa, "fluxo_iniciado", fluxo=fluxo.id, nome=fluxo.nome, rascunho=rascunho)
        inicio = next((n for n in grafo["nos"] if n["tipo"] == "inicio"), None)
        if inicio is None:
            return self._terminar(conversa, "sem_inicio")
        self._andar(conversa, fluxo, grafo, self._proximo(grafo, inicio["id"], "padrao"), texto)

    # -- continuar quando o contato responde ou a espera acaba --

    def responder(self, conversa: Conversa, texto: str) -> None:
        fluxo, grafo = self._carregar(conversa)
        no = self._no(grafo, conversa.fluxo_no) if grafo else None
        if fluxo is None or no is None or conversa.fluxo_espera_ate is not None:
            if conversa.fluxo_espera_ate is None:
                self._terminar(conversa, "bloco_perdido")
            return  # em espera de tempo: a mensagem do contato não anda o fluxo
        estado, dados = self._estado(conversa), no.get("dados") or {}
        estado["variaveis"]["mensagem"] = texto
        if no["tipo"] == "agenda":
            saida = self._escolher_horario(conversa, estado, texto)
            return self._andar(conversa, fluxo, grafo, self._proximo(grafo, no["id"], saida), texto)
        if no["tipo"] == "botoes":
            escolhida = self._opcao(dados.get("opcoes", []), texto)
            if escolhida is None:
                destino = self._proximo(grafo, no["id"], "outro")
                if destino is None:
                    ops = dados.get("opcoes", [])
                    linhas = "\n".join(f"{i}. {o['texto']}" for i, o in enumerate(ops, 1))
                    self.a._enviar(conversa, f"Não entendi. Escolha uma opção:\n{linhas}", "bot", opcoes=ops)
                    conversa.fluxo_estado = estado
                    return
                conversa.fluxo_estado = estado
                return self._andar(conversa, fluxo, grafo, destino, texto)
            estado["variaveis"]["opcao"] = escolhida["texto"]
            conversa.fluxo_estado = estado
            return self._andar(conversa, fluxo, grafo, self._proximo(grafo, no["id"], escolhida["id"]), texto)
        if no["tipo"] == "pergunta":
            if self._valida(dados.get("validacao", "nenhuma"), texto):
                estado["variaveis"][dados["variavel"].strip()] = texto.strip()
                estado["tentativas"].pop(no["id"], None)
                conversa.fluxo_estado = estado
                return self._andar(conversa, fluxo, grafo, self._proximo(grafo, no["id"], "ok"), texto)
            tentativas = estado["tentativas"].get(no["id"], 0) + 1
            estado["tentativas"][no["id"]] = tentativas
            conversa.fluxo_estado = estado
            if tentativas >= MAX_TENTATIVAS_PERGUNTA:
                estado["tentativas"].pop(no["id"], None)
                conversa.fluxo_estado = estado
                destino = self._proximo(grafo, no["id"], "invalido")
                return self._andar(conversa, fluxo, grafo, destino, texto) if destino else self._terminar(
                    conversa, "resposta_invalida")
            self.a._enviar(conversa, "Não consegui entender. " + self._texto(conversa, dados["texto"]), "bot")

    def retomar(self, conversa: Conversa) -> None:
        """Chamado quando termina a espera de um bloco Esperar."""
        fluxo, grafo = self._carregar(conversa)
        no = self._no(grafo, conversa.fluxo_no) if grafo else None
        conversa.fluxo_espera_ate = None
        if fluxo is None or no is None:
            return self._terminar(conversa, "bloco_perdido")
        self._andar(conversa, fluxo, grafo, self._proximo(grafo, no["id"], "padrao"), "")

    # -- execução --

    def _andar(self, conversa: Conversa, fluxo: Fluxo, grafo: dict, no_id: str | None, texto: str) -> None:
        passos = 0
        chamou_ia = False
        while no_id is not None:
            passos += 1
            if passos > MAX_PASSOS:
                return self._terminar(conversa, "limite_de_passos")
            no = self._no(grafo, no_id)
            if no is None:
                return self._terminar(conversa, "bloco_perdido")
            conversa.fluxo_no = no_id
            dados, tipo = no.get("dados") or {}, no["tipo"]

            if tipo == "mensagem":
                self.a._enviar(conversa, self._texto(conversa, dados["texto"]), "bot")
                no_id = self._proximo(grafo, no_id, "padrao")
            elif tipo == "responder_ia":
                saida = "erro" if chamou_ia else self._responder_ia(conversa, dados)
                chamou_ia = True
                no_id = self._proximo(grafo, no_id, saida)
                if no_id is None and saida != "ok":
                    self.a._enviar(conversa, "Não consegui responder a essa pergunta agora.", "bot")
            elif tipo == "agenda":
                if self._oferecer_horarios(conversa, dados):
                    return
                no_id = self._proximo(grafo, no_id, "indisponivel")
            elif tipo == "botoes":
                self.a._enviar(conversa, self._texto(conversa, dados["texto"]), "bot", opcoes=dados.get("opcoes"))
                return
            elif tipo == "pergunta":
                self.a._enviar(conversa, self._texto(conversa, dados["texto"]), "bot")
                return
            elif tipo == "condicao":
                ok = avaliar(dados.get("regras", []), dados.get("combinador", "e"), self._contexto(conversa))
                no_id = self._proximo(grafo, no_id, "sim" if ok else "nao")
            elif tipo == "loop":
                no_id = self._loop(conversa, grafo, no)
            elif tipo == "definir_variavel":
                self._definir(conversa, dados)
                no_id = self._proximo(grafo, no_id, "padrao")
            elif tipo == "etiquetar":
                self._etiquetar(conversa, dados)
                no_id = self._proximo(grafo, no_id, "padrao")
            elif tipo == "esperar":
                minutos = int(dados["quantidade"]) * {"minutos": 1, "horas": 60, "dias": 1440}.get(
                    dados.get("unidade", "minutos"), 1)
                conversa.fluxo_espera_ate = agora() + timedelta(minutes=minutos)
                return
            elif tipo == "webhook":
                no_id = self._webhook(conversa, grafo, no)
            elif tipo == "transferir_fila":
                fila = self.s.get(Fila, dados.get("fila_id"))
                if fila is None:
                    return self._terminar(conversa, "fila_inexistente")
                self._evento(conversa, "fluxo_terminou", motivo="transferido", fila=fila.id)
                return self.a.colocar_na_fila(conversa, fila, motivo="automacao")
            elif tipo == "encerrar":
                if dados.get("mensagem"):
                    self.a._enviar(conversa, self._texto(conversa, dados["mensagem"]), "bot")
                self._evento(conversa, "fluxo_terminou", motivo="encerrado")
                return self.a.encerrar(conversa, None)
            else:  # fim
                return self._terminar(conversa, "concluido")
        self._terminar(conversa, "concluido")

    def _responder_ia(self, conversa: Conversa, dados: dict) -> str:
        rascunho = self._estado(conversa).get("rascunho", False)
        if conversa.canal.tipo == TipoCanal.SIMULADO and not rascunho:
            return "erro"
        codigo = dados.get("assistente_id")
        assistente = self.s.get(AssistenteIA, codigo) if type(codigo) is int else None
        pergunta = self._texto(conversa, str(dados.get("pergunta") or "")).strip()[:6000]
        if assistente is None or not pergunta:
            return "erro"
        try:
            resposta = assistentes.responder(
                self.s, assistente, pergunta, rascunho=rascunho, exigir_fontes=dados.get("exigir_fontes", True),
                memoria_individual="" if rascunho else conversa.contato.memoria_ia,
            )
        except assistentes.SemFontesIA:
            if not rascunho:
                memoria_ia.registrar_pendencia(self.s, assistente.id, pergunta)
            return "sem_contexto"
        except ia.ErroIA:
            self._evento(conversa, "ia_falhou", assistente_id=assistente.id, modelo=assistente.modelo,
                         provedor=assistente.provedor, falha=True)
            return "erro"
        mensagem = self.a._enviar(conversa, resposta.texto, "ia")
        self._evento(
            conversa, "ia_respondeu", assistente_id=assistente.id, mensagem_id=mensagem.id,
            tokens_entrada=resposta.tokens_entrada, tokens_saida=resposta.tokens_saida,
            modelo=resposta.modelo, provedor=resposta.provedor, duracao_ms=resposta.duracao_ms,
            reserva=resposta.reserva,
        )
        return "ok"

    def _texto_horario(self, horario: HorarioAgenda) -> str:
        momento = horario.inicio.astimezone(ZoneInfo(self.a.empresa().fuso))
        return f"{momento:%d/%m/%Y %H:%M} · {horario.recurso}"

    def _oferecer_horarios(self, conversa: Conversa, dados: dict) -> bool:
        recurso = self._texto(conversa, str(dados.get("recurso") or "")).strip()
        horarios = agenda.disponiveis(self.s, recurso, limite=5)
        if not horarios:
            return False
        opcoes = [{"id": f"horario_{horario.id}", "texto": self._texto_horario(horario)} for horario in horarios]
        estado = self._estado(conversa)
        estado["agenda"] = opcoes
        conversa.fluxo_estado = estado
        cabecalho = self._texto(conversa, str(dados.get("texto") or "Qual horário você prefere?"))
        linhas = "\n".join(f"{i}. {opcao['texto']}" for i, opcao in enumerate(opcoes, start=1))
        self.a._enviar(conversa, f"{cabecalho}\n\n{linhas}", "bot", opcoes=opcoes)
        return True

    def _escolher_horario(self, conversa: Conversa, estado: dict, texto: str) -> str:
        opcoes = estado.pop("agenda", [])
        conversa.fluxo_estado = estado
        escolhida = self._opcao(opcoes, texto)
        if not escolhida:
            return "indisponivel"
        horario_id = int(escolhida["id"].removeprefix("horario_"))
        if conversa.canal.tipo != TipoCanal.SIMULADO:
            try:
                agenda.reservar(self.s, horario_id, conversa.contato_id, conversa.id)
            except agenda.ErroAgenda:
                return "indisponivel"
        estado["variaveis"]["agenda_id"] = str(horario_id)
        estado["variaveis"]["agenda_horario"] = escolhida["texto"]
        conversa.fluxo_estado = estado
        return "ok"

    def _loop(self, conversa: Conversa, grafo: dict, no: dict) -> str | None:
        estado, dados = self._estado(conversa), no.get("dados") or {}
        contagem = estado["loops"].get(no["id"], 0)
        if dados.get("modo", "vezes") == "vezes":
            continuar = contagem < int(dados.get("vezes", 1))
        else:
            continuar = contagem < 100 and avaliar(
                dados.get("regras", []), dados.get("combinador", "e"), self._contexto(conversa))
        if continuar:
            estado["loops"][no["id"]] = contagem + 1
            estado["variaveis"]["repeticao"] = str(contagem + 1)
            conversa.fluxo_estado = estado
            return self._proximo(grafo, no["id"], "corpo")
        estado["loops"].pop(no["id"], None)
        conversa.fluxo_estado = estado
        return self._proximo(grafo, no["id"], "fim")

    def _definir(self, conversa: Conversa, dados: dict) -> None:
        estado = self._estado(conversa)
        nome = dados["variavel"].strip()
        valor = interpolar(str(dados.get("valor", "")), self._contexto(conversa))
        if dados.get("operacao") == "somar":
            atual, soma = _numero(estado["variaveis"].get(nome, "0")) or 0, _numero(valor) or 0
            total = atual + soma
            valor = str(int(total)) if total == int(total) else str(total)
        estado["variaveis"][nome] = valor
        conversa.fluxo_estado = estado

    def _etiquetar(self, conversa: Conversa, dados: dict) -> None:
        etiqueta = interpolar(dados["etiqueta"], self._contexto(conversa)).strip()
        atuais = list(conversa.contato.etiquetas or [])
        if dados.get("acao") == "remover":
            atuais = [e for e in atuais if normalizar(e) != normalizar(etiqueta)]
        elif normalizar(etiqueta) not in {normalizar(e) for e in atuais}:
            atuais.append(etiqueta)
        conversa.contato.etiquetas = sorted(atuais)

    def _webhook(self, conversa: Conversa, grafo: dict, no: dict) -> str | None:
        dados, contexto = no.get("dados") or {}, self._contexto(conversa)
        try:
            status, corpo = _chamar_webhook(
                interpolar(dados["url"], contexto), dados.get("metodo", "POST"),
                interpolar(str(dados.get("corpo", "")), contexto))
        except httpx.HTTPError:
            return self._proximo(grafo, no["id"], "erro")
        if dados.get("variavel", "").strip():
            valor = _campo_json(corpo, dados["campo"]) if dados.get("campo") else corpo
            estado = self._estado(conversa)
            estado["variaveis"][dados["variavel"].strip()] = valor
            conversa.fluxo_estado = estado
        return self._proximo(grafo, no["id"], "ok" if 200 <= status < 300 else "erro")

    # -- apoio --

    def _terminar(self, conversa: Conversa, motivo: str) -> None:
        if conversa.fluxo_id is not None:
            self._evento(conversa, "fluxo_terminou", motivo=motivo)
        conversa.fluxo_id = conversa.fluxo_no = conversa.fluxo_estado = conversa.fluxo_espera_ate = None
        conversa.etapa_bot = None

    def _evento(self, conversa: Conversa, tipo: str, **detalhe) -> None:
        self.s.add(EventoConversa(conversa_id=conversa.id, tipo=tipo, detalhe=detalhe, criado_em=agora()))

    def _carregar(self, conversa: Conversa) -> tuple[Fluxo | None, dict | None]:
        fluxo = self.s.get(Fluxo, conversa.fluxo_id) if conversa.fluxo_id else None
        if fluxo is None:
            return None, None
        rascunho = (conversa.fluxo_estado or {}).get("rascunho", False)
        return fluxo, (fluxo.rascunho if rascunho else fluxo.publicado)

    @staticmethod
    def _no(grafo: dict | None, no_id: str | None) -> dict | None:
        return next((n for n in (grafo or {}).get("nos", []) if n["id"] == no_id), None)

    @staticmethod
    def _proximo(grafo: dict, no_id: str, saida: str) -> str | None:
        lig = next((x for x in grafo.get("ligacoes", []) if x["de"] == no_id and x["saida"] == saida), None)
        return lig["para"] if lig else None

    @staticmethod
    def _estado(conversa: Conversa) -> dict:
        estado = copy.deepcopy(conversa.fluxo_estado or {})
        for chave in ("variaveis", "loops", "tentativas"):
            estado.setdefault(chave, {})
        return estado

    def _contexto(self, conversa: Conversa) -> dict[str, str]:
        empresa, contato = self.a.empresa(), conversa.contato
        momento = agora().astimezone(ZoneInfo(empresa.fuso))
        contexto = {
            "contato.nome": contato.nome, "nome": (contato.nome or "").split(" ")[0],
            "contato.telefone": contato.telefone, "telefone": contato.telefone,
            "contato.email": contato.email or "", "contato.etiquetas": ",".join(contato.etiquetas or []),
            "hora": momento.strftime("%H:%M"), "dia_semana": DIAS[momento.weekday()],
            "horario_comercial": "sim" if dentro_do_horario(empresa, agora()) else "nao",
            "empresa": empresa.nome, "canal": conversa.canal.nome,
        }
        contexto.update({k: str(v) for k, v in (self._estado(conversa)["variaveis"]).items()})
        return contexto

    def _texto(self, conversa: Conversa, texto: str) -> str:
        return interpolar(texto, self._contexto(conversa))

    @staticmethod
    def _opcao(opcoes: list[dict], texto: str) -> dict | None:
        limpo = normalizar(texto).strip(" .!")
        for i, o in enumerate(opcoes, 1):
            if limpo in (str(i), normalizar(o["id"]), normalizar(o["texto"])):
                return o
        return next((o for o in opcoes if normalizar(o["texto"]) in limpo and len(limpo) <= 3 * len(o["texto"])),
                    None)

    @staticmethod
    def _valida(tipo: str, texto: str) -> bool:
        texto = texto.strip()
        if tipo == "numero":
            return _numero(texto) is not None
        if tipo == "email":
            return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", texto))
        if tipo == "telefone":
            return len(so_digitos(texto)) >= 10
        return bool(texto)


def retomar_esperas(atendimento) -> int:
    """Anda as automações cuja espera terminou. Devolve quantas foram retomadas."""
    vencidas = list(atendimento.s.scalars(
        select(Conversa).where(Conversa.fluxo_espera_ate <= agora(), Conversa.estado == EstadoConversa.BOT)
        .order_by(Conversa.fluxo_espera_ate, Conversa.id).limit(20)
        .with_for_update(skip_locked=True)))
    motor = Motor(atendimento)
    for conversa in vencidas:
        motor.retomar(conversa)
    atendimento.confirmar()
    return len(vencidas)
