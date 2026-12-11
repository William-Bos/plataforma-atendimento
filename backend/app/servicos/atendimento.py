"""Regras do atendimento: estados da conversa, bot de entrada, filas e distribuição.

Toda mudança de estado passa por `_mudar_estado`, que valida a transição e grava um `EventoConversa`.
Os avisos de tempo real só saem depois do commit (`confirmar`).
"""

from datetime import timedelta

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.canais.base import canal_para
from app.modelos import (
    Canal,
    Contato,
    Conversa,
    Empresa,
    EstadoConversa,
    EventoConversa,
    Fila,
    FilaMembro,
    Fluxo,
    Mensagem,
    Presenca,
    TipoCanal,
    TipoMensagem,
    Usuario,
)
from app.permissoes import tem_permissao
from app.relogio import agora
from app.servicos.horario import dentro_do_horario
from app.servicos.integracoes import registrar_eventos
from app.tempo_real import avisar

E = EstadoConversa

TRANSICOES: dict[E, set[E]] = {
    E.BOT: {E.FILA, E.HUMANO, E.ENCERRADA},
    E.FILA: {E.FILA, E.HUMANO, E.BOT, E.ENCERRADA},
    E.HUMANO: {E.FILA, E.HUMANO, E.BOT, E.ENCERRADA},
    E.ENCERRADA: set(),
}

INTERVALO_AVISO_FILA = timedelta(minutes=5)
PALAVRAS_HUMANO = {"atendente", "humano", "pessoa", "falar com alguem", "falar com alguém"}


class ErroAtendimento(Exception):
    def __init__(self, mensagem: str, status: int = 400):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status = status


def validar_transicao(de: E, para: E) -> None:
    if para not in TRANSICOES[de]:
        raise ErroAtendimento(f"Não é possível passar de {de} para {para}", 409)


class Atendimento:
    def __init__(self, sessao: Session):
        self.s = sessao
        self._eventos: list[dict] = []

    # ---------- infraestrutura ----------

    def confirmar(self) -> None:
        eventos_externos = {
            (evento["tipo"], evento["conversaId"]): evento
            for evento in self._eventos if "conversaId" in evento
        }
        registrar_eventos(self.s, list(eventos_externos.values()))
        self.s.commit()
        eventos, self._eventos = self._eventos, []
        for evento in eventos:
            avisar({"tipo": evento["tipo"]})

    def _avisar(self, tipo: str, conversa: Conversa, *, externo: bool = True) -> None:
        evento = {"tipo": tipo}
        if externo and conversa.canal.tipo != TipoCanal.SIMULADO:
            evento["conversaId"] = conversa.id
        self._eventos.append(evento)

    def empresa(self) -> Empresa:
        empresa = self.s.scalar(select(Empresa))
        if empresa is None:
            raise ErroAtendimento("A instalação ainda não foi configurada", 409)
        return empresa

    def _registrar(self, conversa: Conversa, tipo: TipoMensagem, texto: str, origem: str,
                   usuario: Usuario | None = None, opcoes: list[dict] | None = None) -> Mensagem:
        msg = Mensagem(conversa_id=conversa.id, tipo=tipo, texto=texto, origem=origem,
                       usuario_id=usuario.id if usuario else None, opcoes=opcoes, criada_em=agora())
        self.s.add(msg)
        if tipo in (TipoMensagem.ENTRADA, TipoMensagem.SAIDA):
            conversa.ultima_mensagem_em = msg.criada_em
        self.s.flush()
        self._avisar("mensagem", conversa, externo=tipo in (TipoMensagem.ENTRADA, TipoMensagem.SAIDA))
        return msg

    def _enviar(self, conversa: Conversa, texto: str, origem: str, usuario: Usuario | None = None,
                opcoes: list[dict] | None = None) -> Mensagem:
        msg = self._registrar(conversa, TipoMensagem.SAIDA, texto, origem, usuario, opcoes)
        if conversa.canal.tipo in (TipoCanal.CONECTA, TipoCanal.OFICIAL):
            msg.envio_pendente = self.pode_receber(conversa.canal, conversa.contato.telefone)
            if not msg.envio_pendente:
                msg.entrega = "bloqueada"
        else:
            canal_para(conversa.canal).enviar(conversa.canal, conversa.contato.telefone, texto, opcoes)
        return msg

    def _sistema(self, conversa: Conversa, texto: str) -> None:
        self._registrar(conversa, TipoMensagem.SISTEMA, texto, "sistema")

    def _mudar_estado(self, conversa: Conversa, para: E, tipo: str, usuario: Usuario | None = None,
                      **detalhe) -> None:
        de = E(conversa.estado)
        validar_transicao(de, para)
        conversa.estado = para
        # automação só roda enquanto a conversa está com o bot; qualquer mudança de estado a encerra
        conversa.fluxo_id = conversa.fluxo_no = conversa.fluxo_estado = conversa.fluxo_espera_ate = None
        momento = agora()
        if para == E.FILA:
            conversa.entrou_na_fila_em = momento
            conversa.aviso_fila_em = momento
            conversa.atendente_id = None
        if para == E.BOT:
            conversa.fila_id = None
            conversa.atendente_id = None
            conversa.etapa_bot = None
        if para == E.ENCERRADA:
            conversa.encerrada_em = momento
        self.s.add(EventoConversa(conversa_id=conversa.id, tipo=tipo, de_estado=de, para_estado=para,
                                  usuario_id=usuario.id if usuario else None, detalhe=detalhe, criado_em=momento))
        self.s.flush()
        self._avisar("conversa", conversa)

    # ---------- mensagem que chega do WhatsApp ----------

    def pode_receber(self, canal: Canal, telefone: str) -> bool:
        """Modo teste: nos canais reais, só os números liberados falam com a plataforma."""
        from app.servicos.fluxos import mesmo_numero

        empresa = self.empresa()
        if canal.tipo == TipoCanal.SIMULADO or not empresa.modo_teste:
            return True
        return any(mesmo_numero(telefone, n) for n in empresa.numeros_teste or [])

    def receber(self, canal: Canal, telefone: str, nome: str, texto: str,
                fluxo_teste: Fluxo | None = None, *, id_externo: str | None = None) -> Conversa | None:
        if canal.tipo != TipoCanal.SIMULADO and texto.strip().casefold() in {"sair", "parar mensagens"}:
            self.s.execute(select(func.pg_advisory_xact_lock(func.hashtextextended("contato:" + telefone, 0))))
            contato = self.s.scalar(select(Contato).where(Contato.telefone == telefone))
            if contato is not None:
                contato.marketing_bloqueado = True
                # com alguém atendendo (ou na fila), a mensagem segue para a equipe: "sair" pode ser só conversa
                em_atendimento = self.s.scalar(select(Conversa.id).where(
                    Conversa.contato_id == contato.id, Conversa.canal_id == canal.id,
                    Conversa.estado.in_([E.FILA, E.HUMANO]),
                ))
                if em_atendimento is None:
                    self.confirmar()
                    return None
            else:
                return None
        if not self.pode_receber(canal, telefone):
            return None
        self.s.execute(
            select(func.pg_advisory_xact_lock(func.hashtextextended("contato:" + telefone, 0)))
        )
        if id_externo and self.s.scalar(select(Mensagem.id).where(Mensagem.id_externo == id_externo)):
            return None
        contato = self.s.scalar(select(Contato).where(Contato.telefone == telefone))
        if contato is None:
            contato = Contato(telefone=telefone, nome=nome or telefone, criado_em=agora())
            self.s.add(contato)
            self.s.flush()
        conversa = self.s.scalar(
            select(Conversa).where(
                Conversa.contato_id == contato.id, Conversa.canal_id == canal.id, Conversa.estado != E.ENCERRADA
            )
            .with_for_update()
        )
        nova = conversa is None
        if nova:
            conversa = Conversa(contato_id=contato.id, canal_id=canal.id, estado=E.BOT, criada_em=agora())
            self.s.add(conversa)
            self.s.flush()
            self.s.refresh(conversa)
            self._avisar("conversa", conversa)
        primeira_entrada = nova or self.s.scalar(select(Mensagem.id).where(
            Mensagem.conversa_id == conversa.id, Mensagem.tipo == TipoMensagem.ENTRADA,
        ).limit(1)) is None
        self._registrar(conversa, TipoMensagem.ENTRADA, texto, "contato").id_externo = id_externo

        estado = E(conversa.estado)
        if estado == E.BOT:
            self._bot(conversa, texto, primeira_entrada, fluxo_teste)
        elif estado == E.FILA:
            self._avisar_posicao(conversa)
        else:
            conversa.nao_lidas += 1
        self.confirmar()
        return conversa

    def _filas_ativas(self) -> list[Fila]:
        return list(self.s.scalars(select(Fila).where(Fila.ativa).order_by(Fila.ordem, Fila.nome)))

    def _menu(self, filas: list[Fila]) -> tuple[str, list[dict]]:
        linhas = [f"{i}. {f.nome}" for i, f in enumerate(filas, start=1)]
        opcoes = [{"id": f"fila_{f.id}", "texto": f.nome} for f in filas]
        return "Com qual setor você quer falar?\n" + "\n".join(linhas), opcoes

    def _bot(self, conversa: Conversa, texto: str, nova: bool, fluxo_teste: Fluxo | None) -> None:
        """Com o bot: uma automação em andamento, uma automação cujo gatilho confere ou o menu padrão."""
        from app.servicos.fluxos import Motor

        motor = Motor(self)
        if fluxo_teste is not None and conversa.fluxo_id is None:
            motor.iniciar(conversa, fluxo_teste, texto, rascunho=True)
        elif conversa.fluxo_id is not None:
            motor.responder(conversa, texto)
        elif (fluxo := motor.escolher(conversa, texto, nova)) is not None:
            motor.iniciar(conversa, fluxo, texto)
        else:
            self._bot_de_entrada(conversa, texto)

    def reiniciar_simulacao(self, telefone: str) -> None:
        """Fecha, sem avisar o contato, a conversa aberta de um número do simulador."""
        conversa = self.s.scalar(select(Conversa).join(Contato).join(Canal).where(
            Contato.telefone == telefone, Canal.tipo == TipoCanal.SIMULADO, Conversa.estado != E.ENCERRADA))
        if conversa is not None:
            anterior = conversa.atendente_id
            self._mudar_estado(conversa, E.ENCERRADA, "reiniciada_no_simulador")
            if anterior:
                self._liberou(anterior)
        self.confirmar()

    def _bot_de_entrada(self, conversa: Conversa, texto: str) -> None:
        """Bot simples de entrada: boas-vindas e escolha do setor.

        Será substituído pelos fluxos do construtor de bots e pela IA nas próximas fases.
        """
        empresa = self.empresa()
        filas = self._filas_ativas()
        if conversa.etapa_bot is None:
            conversa.etapa_bot = "menu"
            nome = conversa.contato.nome.split()[0] if conversa.contato.nome else ""
            saudacao = empresa.mensagem_boas_vindas.replace("{nome}", nome)
            if not filas:
                self._enviar(conversa, saudacao, "bot")
                return
            menu, opcoes = self._menu(filas)
            self._enviar(conversa, f"{saudacao}\n\n{menu}", "bot", opcoes=opcoes)
            return

        escolha = _escolher_fila(texto, filas)
        if escolha is None and len(filas) == 1 and _quer_humano(texto):
            escolha = filas[0]
        if escolha is None:
            if not filas:
                return
            menu, opcoes = self._menu(filas)
            self._enviar(conversa, "Não entendi. " + menu, "bot", opcoes=opcoes)
            return
        self.colocar_na_fila(conversa, escolha, motivo="escolha_do_contato")

    # ---------- filas ----------

    def colocar_na_fila(self, conversa: Conversa, fila: Fila, motivo: str, usuario: Usuario | None = None) -> None:
        tipo = "transferencia_fila" if conversa.estado in (E.FILA, E.HUMANO) else "entrou_na_fila"
        conversa.fila_id = fila.id
        self._mudar_estado(conversa, E.FILA, tipo, usuario, fila_id=fila.id, motivo=motivo)
        self._sistema(conversa, f"Conversa na fila {fila.nome}")
        empresa = self.empresa()
        if not dentro_do_horario(empresa, agora()):
            self._enviar(conversa, empresa.mensagem_fora_horario, "bot")
        elif usuario is None:
            self._enviar(conversa, f"Certo! Já vou te passar para alguém do setor {fila.nome}. "
                                   "Aguarde um instante, por favor.", "bot")
        self.distribuir(fila.id)

    def posicao_na_fila(self, conversa: Conversa) -> int:
        return 1 + (self.s.scalar(
            select(func.count()).select_from(Conversa).where(
                Conversa.estado == E.FILA, Conversa.fila_id == conversa.fila_id,
                Conversa.entrou_na_fila_em < conversa.entrou_na_fila_em,
            )
        ) or 0)

    def _avisar_posicao(self, conversa: Conversa) -> None:
        momento = agora()
        if conversa.aviso_fila_em and momento - conversa.aviso_fila_em < INTERVALO_AVISO_FILA:
            return
        conversa.aviso_fila_em = momento
        posicao = self.posicao_na_fila(conversa)
        self._enviar(conversa, f"Você é o {posicao}º da fila. Já já alguém te atende.", "bot")

    def carga(self, usuario_id: int) -> int:
        return self.s.scalar(
            select(func.count()).select_from(Conversa)
            .where(Conversa.atendente_id == usuario_id, Conversa.estado == E.HUMANO)
        ) or 0

    def distribuir(self, fila_id: int) -> None:
        """Entrega as conversas que esperam na fila para quem está online e tem espaço.

        Critério: menor carga; empate vai para quem recebeu há mais tempo.
        """
        self.s.execute(text("SELECT pg_advisory_xact_lock(:chave)"), {"chave": 7000 + fila_id})
        esperando = list(self.s.scalars(
            select(Conversa).where(Conversa.estado == E.FILA, Conversa.fila_id == fila_id)
            .order_by(Conversa.entrou_na_fila_em).with_for_update()
        ))
        if not esperando:
            return
        candidatos = list(self.s.scalars(
            select(Usuario).join(FilaMembro, FilaMembro.usuario_id == Usuario.id)
            .where(FilaMembro.fila_id == fila_id, Usuario.ativo, Usuario.presenca == Presenca.ONLINE)
        ))
        cargas = {u.id: self.carga(u.id) for u in candidatos}
        for conversa in esperando:
            livres = [u for u in candidatos if cargas[u.id] < u.limite_conversas]
            if not livres:
                return
            livres.sort(key=lambda u: (cargas[u.id], u.ultima_atribuicao_em or agora().replace(year=1970)))
            escolhido = livres[0]
            self._atribuir(conversa, escolhido, "distribuicao")
            cargas[escolhido.id] += 1

    def distribuir_todas(self) -> None:
        for fila in self._filas_ativas():
            self.distribuir(fila.id)

    def _atribuir(self, conversa: Conversa, usuario: Usuario, tipo: str, por: Usuario | None = None) -> None:
        conversa.atendente_id = usuario.id
        usuario.ultima_atribuicao_em = agora()
        self._mudar_estado(conversa, E.HUMANO, tipo, por or usuario, atendente_id=usuario.id)
        self._sistema(conversa, f"{usuario.nome} assumiu a conversa")
        primeiro = usuario.nome.split()[0]
        self._enviar(conversa, f"Oi! Aqui é {primeiro}, vou continuar seu atendimento.", "apresentacao", usuario)

    # ---------- ações do painel ----------

    def _pode_mexer(self, conversa: Conversa, usuario: Usuario) -> None:
        if tem_permissao(usuario, "conversas_todas"):
            return
        if conversa.estado == E.HUMANO and conversa.atendente_id != usuario.id:
            raise ErroAtendimento("Esta conversa está com outra pessoa", 403)

    def assumir(self, conversa: Conversa, usuario: Usuario) -> None:
        if conversa.estado == E.HUMANO and conversa.atendente_id == usuario.id:
            return
        self._pode_mexer(conversa, usuario)
        if conversa.estado == E.ENCERRADA:
            raise ErroAtendimento("Conversa encerrada", 409)
        if conversa.estado == E.BOT:
            validar_transicao(E.BOT, E.HUMANO)
        self._atribuir(conversa, usuario, "assumiu", usuario)
        self.confirmar()

    def responder(self, conversa: Conversa, usuario: Usuario, texto: str) -> Mensagem:
        if conversa.estado != E.HUMANO or conversa.atendente_id != usuario.id:
            raise ErroAtendimento("Assuma a conversa antes de responder", 409)
        msg = self._enviar(conversa, texto, "atendente", usuario)
        conversa.nao_lidas = 0
        self.confirmar()
        return msg

    def anotar(self, conversa: Conversa, usuario: Usuario, texto: str) -> Mensagem:
        msg = self._registrar(conversa, TipoMensagem.NOTA, texto, "atendente", usuario)
        self.confirmar()
        return msg

    def enviar_modelo(self, conversa: Conversa, usuario: Usuario, texto: str, modelo: dict) -> Mensagem:
        if conversa.canal.tipo != TipoCanal.OFICIAL:
            raise ErroAtendimento("Modelos aprovados são enviados pelo WhatsApp Oficial", 409)
        if conversa.estado != E.HUMANO or conversa.atendente_id != usuario.id:
            raise ErroAtendimento("Assuma a conversa antes de enviar um modelo", 409)
        if not self.pode_receber(conversa.canal, conversa.contato.telefone):
            raise ErroAtendimento("O contato está fora da lista do modo teste", 409)
        msg = self._registrar(conversa, TipoMensagem.SAIDA, texto, "atendente", usuario)
        msg.modelo_envio, msg.envio_pendente = modelo, True
        self.confirmar()
        return msg

    def transferir_para_fila(self, conversa: Conversa, usuario: Usuario, fila: Fila) -> None:
        self._pode_mexer(conversa, usuario)
        anterior = conversa.atendente_id
        self.colocar_na_fila(conversa, fila, motivo="transferencia", usuario=usuario)
        self._enviar(conversa, f"Vou te passar para o setor {fila.nome}. Só um instante.", "atendente", usuario)
        if anterior:
            self._liberou(anterior)
        self.confirmar()

    def transferir_para_pessoa(self, conversa: Conversa, usuario: Usuario, destino: Usuario) -> None:
        self._pode_mexer(conversa, usuario)
        if not destino.ativo:
            raise ErroAtendimento("Essa pessoa está desativada")
        anterior = conversa.atendente_id
        self._atribuir(conversa, destino, "transferencia_pessoa", usuario)
        if anterior and anterior != destino.id:
            self._liberou(anterior)
        self.confirmar()

    def devolver_ao_bot(self, conversa: Conversa, usuario: Usuario) -> None:
        self._pode_mexer(conversa, usuario)
        anterior = conversa.atendente_id
        self._mudar_estado(conversa, E.BOT, "devolvida_ao_bot", usuario)
        self._sistema(conversa, "Conversa devolvida ao atendimento automático")
        if anterior:
            self._liberou(anterior)
        self.confirmar()

    def encerrar(self, conversa: Conversa, usuario: Usuario | None) -> None:
        if usuario:
            self._pode_mexer(conversa, usuario)
        anterior = conversa.atendente_id
        self._mudar_estado(conversa, E.ENCERRADA, "encerrada", usuario)
        self._enviar(conversa, "Atendimento encerrado. Se precisar, é só mandar uma nova mensagem!", "sistema")
        if anterior:
            self._liberou(anterior)
        self.confirmar()

    def mudar_presenca(self, usuario: Usuario, presenca: Presenca) -> None:
        usuario.presenca = presenca
        self.s.flush()
        if presenca == Presenca.ONLINE:
            for fila in usuario.filas:
                self.distribuir(fila.id)
        self._eventos.append({"tipo": "equipe"})
        self.confirmar()

    def _liberou(self, usuario_id: int) -> None:
        """Quem liberou espaço pode receber a próxima conversa das suas filas."""
        usuario = self.s.get(Usuario, usuario_id)
        if usuario and usuario.presenca == Presenca.ONLINE:
            for fila in usuario.filas:
                self.distribuir(fila.id)


def _normalizar(texto: str) -> str:
    import unicodedata

    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().split())


def _escolher_fila(texto: str, filas: list[Fila]) -> Fila | None:
    limpo = _normalizar(texto).strip(" .!")
    if limpo.startswith("fila_"):
        for f in filas:
            if limpo == f"fila_{f.id}":
                return f
    if limpo.isdigit():
        indice = int(limpo) - 1
        return filas[indice] if 0 <= indice < len(filas) else None
    for f in filas:
        if _normalizar(f.nome) in limpo:
            return f
    return None


def _quer_humano(texto: str) -> bool:
    limpo = _normalizar(texto)
    return any(_normalizar(p) in limpo for p in PALAVRAS_HUMANO)
