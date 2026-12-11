"""Formatos de entrada e saída da API (JSON em camelCase)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from app.servicos.seguranca_conta import validar_senha


class Modelo(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class EmpresaSaida(Modelo):
    nome: str
    cor_primaria: str
    logo_url: str | None
    fuso: str
    horario: dict
    mensagem_boas_vindas: str
    mensagem_fora_horario: str
    inatividade_minutos: int = 30


class EmpresaEntrada(Modelo):
    nome: str = Field(min_length=2, max_length=120)
    cor_primaria: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    logo_url: str | None = None
    fuso: str = "America/Sao_Paulo"
    horario: dict[str, list[str] | None] = {}
    mensagem_boas_vindas: str = Field(min_length=1)
    mensagem_fora_horario: str = Field(min_length=1)
    inatividade_minutos: int = Field(default=30, ge=5, le=480)


class Instalacao(Modelo):
    empresa: str = Field(min_length=2, max_length=120)
    nome: str = Field(min_length=2)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    senha: str = Field(min_length=8, max_length=200)
    confirmacao: str | None = Field(default=None, max_length=200)
    modelo: str = "clinica"
    codigo: str = Field(default="", max_length=200)

    @field_validator("senha")
    @classmethod
    def _forte(cls, valor: str, info) -> str:
        return validar_senha(valor, str(info.data.get("email", "")))

    @model_validator(mode="after")
    def _confirma(self):
        if self.confirmacao is not None and self.confirmacao != self.senha:
            raise ValueError("A confirmação da senha não confere.")
        return self


class Login(Modelo):
    email: str = Field(max_length=200)
    senha: str = Field(max_length=200)
    codigo: str = Field(default="", max_length=40)


class TrocaSenha(Modelo):
    senha_atual: str = Field(max_length=200)
    nova_senha: str = Field(min_length=8, max_length=200)
    confirmacao: str = Field(max_length=200)


class CodigoDeVerificacao(Modelo):
    codigo: str = Field(max_length=40)


class DesativarSegundoFator(Modelo):
    senha: str = Field(max_length=200)
    codigo: str = Field(max_length=40)


class FilaResumo(Modelo):
    id: int
    nome: str


class UsuarioSaida(Modelo):
    id: int
    nome: str
    email: str
    perfil: str
    presenca: str
    limite_conversas: int
    ativo: bool
    filas: list[FilaResumo] = []
    papel_id: int | None = None
    papel_nome: str | None = None
    permissoes: list[str] = []
    sessao_minutos: int | None = None
    totp_ativo: bool = False


class UsuarioEntrada(Modelo):
    nome: str = Field(min_length=2)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    perfil: str = Field(pattern="^(GESTOR|ATENDENTE)$")
    limite_conversas: int = Field(ge=1, le=50, default=5)
    senha: str | None = Field(default=None, min_length=8, max_length=200)
    filas: list[int] = []
    papel_id: int | None = None
    sessao_minutos: int | None = Field(default=None, ge=5, le=720)

    @field_validator("senha")
    @classmethod
    def _forte(cls, valor: str | None, info) -> str | None:
        return validar_senha(valor, str(info.data.get("email", ""))) if valor else valor

    ativo: bool = True


class LoginSaida(Modelo):
    token: str
    usuario: UsuarioSaida


class FilaSaida(Modelo):
    id: int
    nome: str
    descricao: str
    ordem: int
    ativa: bool
    membros: list[int] = []
    esperando: int = 0


class FilaEntrada(Modelo):
    nome: str = Field(min_length=2, max_length=80)
    descricao: str = ""
    ordem: int = 0
    ativa: bool = True
    membros: list[int] = []


class ContatoSaida(Modelo):
    id: int
    telefone: str
    nome: str
    email: str | None
    observacoes: str
    etiquetas: list[str]
    campos: dict
    criado_em: datetime


class ContatoEntrada(Modelo):
    nome: str = Field(min_length=1)
    email: str | None = None
    observacoes: str = ""
    etiquetas: list[str] = []
    campos: dict[str, str] = {}


class MensagemSaida(Modelo):
    id: int
    tipo: str
    texto: str
    origem: str
    usuario_id: int | None
    autor: str | None = None
    opcoes: list | None
    envio_pendente: bool | None = None
    entrega: str | None = None
    criada_em: datetime


class ConversaSaida(Modelo):
    id: int
    estado: str
    contato: ContatoSaida
    canal: str
    canal_tipo: str
    fila_id: int | None
    fila: str | None
    atendente_id: int | None
    atendente: str | None
    nao_lidas: int
    ultima_mensagem_em: datetime
    ultima_mensagem: str | None
    entrou_na_fila_em: datetime | None
    criada_em: datetime


class Texto(Modelo):
    texto: str = Field(min_length=1, max_length=4000)


class Transferencia(Modelo):
    fila_id: int | None = None
    usuario_id: int | None = None


class Presenca(Modelo):
    presenca: str = Field(pattern="^(ONLINE|AUSENTE|OFFLINE)$")


class MensagemSimulador(Modelo):
    telefone: str = Field(min_length=8, max_length=20)
    nome: str = ""
    texto: str = Field(min_length=1, max_length=4000)
    fluxo_id: int | None = None  # testa o rascunho desta automação, ignorando gatilho e público


class RespostaRapidaSaida(Modelo):
    id: int
    atalho: str
    texto: str


class RespostaRapidaEntrada(Modelo):
    atalho: str = Field(min_length=1, max_length=40, pattern=r"^\S+$")
    texto: str = Field(min_length=1)


class FluxoResumo(Modelo):
    id: int
    nome: str
    descricao: str
    ativo: bool
    prioridade: int
    gatilho: dict
    publico: dict
    versao: int
    publicado_em_dia: bool = True  # False quando o rascunho tem mudanças não publicadas
    atualizado_em: datetime


class FluxoCompleto(FluxoResumo):
    rascunho: dict


class FluxoEntrada(Modelo):
    nome: str = Field(min_length=2, max_length=120)
    descricao: str = Field(default="", max_length=300)
    prioridade: int = Field(default=0, ge=-100, le=100)
    gatilho: dict = {}
    publico: dict = {}
    rascunho: dict | None = None


class FluxoNovo(Modelo):
    nome: str = Field(min_length=2, max_length=120)
    descricao: str = Field(default="", max_length=300)


class Ativar(Modelo):
    ativo: bool


class ReinicioSimulador(Modelo):
    telefone: str = Field(min_length=8, max_length=20)


class ModoTeste(Modelo):
    ativo: bool
    numeros: list[str] = []


class PapelEntrada(Modelo):
    nome: str = Field(min_length=2, max_length=80)
    descricao: str = Field(default="", max_length=200)
    permissoes: list[str] = []


class PapelSaida(PapelEntrada):
    id: int
    pessoas: int = 0
