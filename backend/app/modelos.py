from datetime import datetime
from enum import StrEnum

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.permissoes import permissoes_de
from app.relogio import agora


class Perfil(StrEnum):
    GESTOR = "GESTOR"
    ATENDENTE = "ATENDENTE"


class Presenca(StrEnum):
    ONLINE = "ONLINE"
    AUSENTE = "AUSENTE"
    OFFLINE = "OFFLINE"


class EstadoConversa(StrEnum):
    BOT = "BOT"
    FILA = "FILA"
    HUMANO = "HUMANO"
    ENCERRADA = "ENCERRADA"


class TipoMensagem(StrEnum):
    ENTRADA = "ENTRADA"  # escrita pelo contato
    SAIDA = "SAIDA"  # enviada ao contato (bot, IA ou atendente)
    NOTA = "NOTA"  # nota interna, o contato nunca recebe
    SISTEMA = "SISTEMA"  # registro de evento mostrado no painel


class TipoCanal(StrEnum):
    SIMULADO = "SIMULADO"
    OFICIAL = "OFICIAL"
    CONECTA = "CONECTA"


def _agora() -> datetime:
    return agora()


class Empresa(Base):
    """Configuração da instalação: uma instalação atende uma empresa."""

    __tablename__ = "empresa"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    cor_primaria: Mapped[str] = mapped_column(String(7), default="#5b5fd6")
    logo_url: Mapped[str | None] = mapped_column(String(500))
    fuso: Mapped[str] = mapped_column(String(60), default="America/Sao_Paulo")
    # {"seg": ["08:00", "18:00"], ..., "dom": null}
    horario: Mapped[dict] = mapped_column(JSON, default=dict)
    mensagem_boas_vindas: Mapped[str] = mapped_column(Text)
    mensagem_fora_horario: Mapped[str] = mapped_column(Text)
    # a sessão cai depois deste tempo sem atividade (padrão da empresa; cada pessoa pode ter o seu)
    inatividade_minutos: Mapped[int] = mapped_column(Integer, default=30, server_default=text("30"))
    # modo teste: nos canais reais, só os números da lista falam com a plataforma
    modo_teste: Mapped[bool] = mapped_column(Boolean, default=False)
    numeros_teste: Mapped[list[str]] = mapped_column(JSON, default=list)
    conecta_digitando: Mapped[bool] = mapped_column(Boolean, default=False)
    conecta_intervalo: Mapped[int] = mapped_column(Integer, default=1)
    licenca_assinada: Mapped[str | None] = mapped_column(Text)
    tarifas_relatorios: Mapped[dict] = mapped_column(JSON, default=dict)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)


class Usuario(Base):
    __tablename__ = "usuario"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(300))
    perfil: Mapped[Perfil] = mapped_column(String(20))
    presenca: Mapped[Presenca] = mapped_column(String(20), default=Presenca.OFFLINE)
    limite_conversas: Mapped[int] = mapped_column(Integer, default=5)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    ultima_atribuicao_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)
    totp_segredo: Mapped[bytes | None] = mapped_column(LargeBinary)
    totp_ativo: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    totp_ultimo_passo: Mapped[int | None] = mapped_column(BigInteger)
    codigos_recuperacao: Mapped[list[str] | None] = mapped_column(JSON)
    papel_id: Mapped[int | None] = mapped_column(ForeignKey("papel.id", ondelete="SET NULL"))
    # minutos sem atividade até a sessão cair; vazio = usa o padrão da empresa
    sessao_minutos: Mapped[int | None] = mapped_column(Integer)

    papel: Mapped["Papel | None"] = relationship()

    @property
    def permissoes(self) -> list[str]:
        return permissoes_de(self)

    @property
    def papel_nome(self) -> str | None:
        return self.papel.nome if self.papel else None

    filas: Mapped[list["Fila"]] = relationship(secondary="fila_membro", back_populates="membros")


class Papel(Base):
    """Conjunto de permissões que define o que a pessoa vê e configura."""

    __tablename__ = "papel"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True)
    descricao: Mapped[str] = mapped_column(String(200), default="")
    permissoes: Mapped[list[str]] = mapped_column(JSON, default=list)


class TentativaLogin(Base):
    __tablename__ = "tentativa_login"

    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[str] = mapped_column(String(220))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)


class SessaoLogin(Base):
    __tablename__ = "sessao_login"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id", ondelete="CASCADE"))
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ultimo_uso_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    usuario: Mapped[Usuario] = relationship()


class Fila(Base):
    __tablename__ = "fila"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True)
    descricao: Mapped[str] = mapped_column(String(200), default="")
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    ativa: Mapped[bool] = mapped_column(Boolean, default=True)

    membros: Mapped[list[Usuario]] = relationship(secondary="fila_membro", back_populates="filas")


class FilaMembro(Base):
    __tablename__ = "fila_membro"

    fila_id: Mapped[int] = mapped_column(ForeignKey("fila.id", ondelete="CASCADE"), primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id", ondelete="CASCADE"), primary_key=True)


class FonteConhecimento(Base):
    __tablename__ = "fonte_conhecimento"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(160))
    tipo: Mapped[str] = mapped_column(String(15))
    referencia: Mapped[str | None] = mapped_column(String(1000))
    conteudo: Mapped[str] = mapped_column(Text)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)


class TrechoConhecimento(Base):
    __tablename__ = "trecho_conhecimento"

    id: Mapped[int] = mapped_column(primary_key=True)
    fonte_id: Mapped[int] = mapped_column(ForeignKey("fonte_conhecimento.id", ondelete="CASCADE"), index=True)
    texto: Mapped[str] = mapped_column(Text)
    vetor: Mapped[list[float] | None] = mapped_column(Vector())
    modelo_vetor: Mapped[str | None] = mapped_column(String(80))
    vetor_tentar_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AssistenteIA(Base):
    __tablename__ = "assistente_ia"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(100))
    provedor: Mapped[str] = mapped_column(String(25))
    modelo: Mapped[str] = mapped_column(String(150))
    prompt: Mapped[str] = mapped_column(Text)
    tom: Mapped[str] = mapped_column(String(160))
    chave_cifrada: Mapped[bytes | None] = mapped_column(LargeBinary)
    orientacoes_rascunho: Mapped[list[dict]] = mapped_column(JSON, default=list)
    orientacoes_publicadas: Mapped[list[dict]] = mapped_column(JSON, default=list)
    reserva_id: Mapped[int | None] = mapped_column(ForeignKey("assistente_ia.id", ondelete="SET NULL"))

    @property
    def tem_chave(self) -> bool:
        return self.chave_cifrada is not None


class Canal(Base):
    __tablename__ = "canal"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[TipoCanal] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(80))
    numero: Mapped[str] = mapped_column(String(30), unique=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict)


class Contato(Base):
    __tablename__ = "contato"

    id: Mapped[int] = mapped_column(primary_key=True)
    telefone: Mapped[str] = mapped_column(String(30), unique=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(200))
    observacoes: Mapped[str] = mapped_column(Text, default="")
    memoria_ia: Mapped[str] = mapped_column(Text, default="")
    marketing_bloqueado: Mapped[bool] = mapped_column(Boolean, default=False)
    etiquetas: Mapped[list[str]] = mapped_column(JSON, default=list)
    campos: Mapped[dict] = mapped_column(JSON, default=dict)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)


class Fluxo(Base):
    """Automação feita de blocos. `rascunho` é o que se edita; `publicado` é o que roda."""

    __tablename__ = "fluxo"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str] = mapped_column(String(300), default="")
    ativo: Mapped[bool] = mapped_column(Boolean, default=False)
    prioridade: Mapped[int] = mapped_column(Integer, default=0)
    # {"tipo": "palavra_chave" | "primeira_mensagem" | "fora_horario" | "qualquer", "palavras": [...]}
    gatilho: Mapped[dict] = mapped_column(JSON, default=dict)
    # quem pode entrar: {"numeros": [...], "etiquetas": [...]}; vazio = todos
    publico: Mapped[dict] = mapped_column(JSON, default=dict)
    rascunho: Mapped[dict] = mapped_column(JSON, default=dict)
    publicado: Mapped[dict | None] = mapped_column(JSON)
    versao: Mapped[int] = mapped_column(Integer, default=0)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)


class Conversa(Base):
    __tablename__ = "conversa"
    # No máximo uma conversa aberta por contato em cada canal.
    __table_args__ = (
        Index("uq_conversa_aberta", "contato_id", "canal_id", unique=True,
              postgresql_where=text("estado <> 'ENCERRADA'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    contato_id: Mapped[int] = mapped_column(ForeignKey("contato.id"))
    canal_id: Mapped[int] = mapped_column(ForeignKey("canal.id"))
    estado: Mapped[EstadoConversa] = mapped_column(String(20), default=EstadoConversa.BOT)
    fila_id: Mapped[int | None] = mapped_column(ForeignKey("fila.id"))
    atendente_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    etapa_bot: Mapped[str | None] = mapped_column(String(40))
    # automação (fluxo) em andamento: qual, em que bloco, variáveis e contadores de loop
    fluxo_id: Mapped[int | None] = mapped_column(ForeignKey("fluxo.id", ondelete="SET NULL"))
    fluxo_no: Mapped[str | None] = mapped_column(String(60))
    fluxo_estado: Mapped[dict | None] = mapped_column(JSON)
    fluxo_espera_ate: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    nao_lidas: Mapped[int] = mapped_column(Integer, default=0)
    entrou_na_fila_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    aviso_fila_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ultima_mensagem_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    contato: Mapped[Contato] = relationship()
    canal: Mapped[Canal] = relationship()
    fila: Mapped[Fila | None] = relationship()
    atendente: Mapped[Usuario | None] = relationship()


class Mensagem(Base):
    __tablename__ = "mensagem"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversa_id: Mapped[int] = mapped_column(ForeignKey("conversa.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[TipoMensagem] = mapped_column(String(20))
    texto: Mapped[str] = mapped_column(Text)
    # quem escreveu: contato, bot, ia, atendente ou sistema
    origem: Mapped[str] = mapped_column(String(20))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    opcoes: Mapped[list | None] = mapped_column(JSON)
    id_externo: Mapped[str | None] = mapped_column(String(220), unique=True)
    envio_pendente: Mapped[bool | None] = mapped_column(Boolean, index=True)
    enviada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    id_envio_externo: Mapped[str | None] = mapped_column(String(220), unique=True)
    entrega: Mapped[str | None] = mapped_column(String(24))
    entrega_atualizada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    modelo_envio: Mapped[dict | None] = mapped_column(JSON)
    categoria_cobrada: Mapped[str | None] = mapped_column(String(40))
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)

    usuario: Mapped[Usuario | None] = relationship()


class Campanha(Base):
    __tablename__ = "campanha"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(100))
    canal_id: Mapped[int] = mapped_column(ForeignKey("canal.id"))
    texto: Mapped[str] = mapped_column(Text)
    modelo: Mapped[dict | None] = mapped_column(JSON)
    estado: Mapped[str] = mapped_column(String(20))
    intervalo: Mapped[int] = mapped_column(Integer)
    proximo_envio: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)


class DestinoCampanha(Base):
    __tablename__ = "destino_campanha"

    id: Mapped[int] = mapped_column(primary_key=True)
    campanha_id: Mapped[int] = mapped_column(ForeignKey("campanha.id", ondelete="CASCADE"))
    telefone: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    origem_consentimento: Mapped[str] = mapped_column(String(240))
    estado: Mapped[str] = mapped_column(String(20), default="pendente")
    mensagem_id: Mapped[int | None] = mapped_column(ForeignKey("mensagem.id", ondelete="SET NULL"), unique=True)


class Integracao(Base):
    __tablename__ = "integracao"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(100))
    url: Mapped[str | None] = mapped_column(String(1000))
    chave_hash: Mapped[str] = mapped_column(String(64), unique=True)
    segredo_cifrado: Mapped[bytes | None] = mapped_column(LargeBinary)
    escopos: Mapped[list[str]] = mapped_column(JSON)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class EntregaIntegracao(Base):
    __tablename__ = "entrega_integracao"

    id: Mapped[int] = mapped_column(primary_key=True)
    integracao_id: Mapped[int] = mapped_column(ForeignKey("integracao.id", ondelete="CASCADE"))
    evento: Mapped[dict] = mapped_column(JSON)
    tentativas: Mapped[int] = mapped_column(Integer, default=0)
    proxima_tentativa: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora, index=True)
    estado: Mapped[str] = mapped_column(String(20), default="pendente")


class HorarioAgenda(Base):
    __tablename__ = "horario_agenda"

    id: Mapped[int] = mapped_column(primary_key=True)
    recurso: Mapped[str] = mapped_column(String(100))
    inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    fim: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class ReservaAgenda(Base):
    __tablename__ = "reserva_agenda"

    id: Mapped[int] = mapped_column(primary_key=True)
    horario_id: Mapped[int] = mapped_column(ForeignKey("horario_agenda.id"))
    contato_id: Mapped[int] = mapped_column(ForeignKey("contato.id"))
    conversa_id: Mapped[int | None] = mapped_column(ForeignKey("conversa.id", ondelete="SET NULL"))
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)
    cancelada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AprendizadoIA(Base):
    __tablename__ = "aprendizado_ia"

    id: Mapped[int] = mapped_column(primary_key=True)
    assistente_id: Mapped[int] = mapped_column(ForeignKey("assistente_ia.id", ondelete="CASCADE"))
    mensagem_id: Mapped[int | None] = mapped_column(ForeignKey("mensagem.id", ondelete="SET NULL"), unique=True)
    pergunta: Mapped[str] = mapped_column(Text)
    chave_pergunta: Mapped[str] = mapped_column(String(64))
    resposta: Mapped[str] = mapped_column(Text)
    origem: Mapped[str] = mapped_column(String(20))
    parecer: Mapped[str | None] = mapped_column(String(20))
    estado: Mapped[str] = mapped_column(String(20))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)


class EventoConversa(Base):
    __tablename__ = "evento_conversa"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversa_id: Mapped[int] = mapped_column(ForeignKey("conversa.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(40))
    de_estado: Mapped[str | None] = mapped_column(String(20))
    para_estado: Mapped[str | None] = mapped_column(String(20))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    detalhe: Mapped[dict] = mapped_column(JSON, default=dict)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)


class RespostaRapida(Base):
    __tablename__ = "resposta_rapida"
    __table_args__ = (UniqueConstraint("atalho"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    atalho: Mapped[str] = mapped_column(String(40))
    texto: Mapped[str] = mapped_column(Text)
