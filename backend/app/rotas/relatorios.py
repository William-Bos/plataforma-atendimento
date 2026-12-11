from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import Field
from sqlalchemy import select

from app.dependencias import Banco, exige
from app.esquemas import Modelo
from app.modelos import Empresa
from app.servicos import relatorios
from app.servicos.atendimento import Atendimento

rotas = APIRouter(prefix="/api/relatorios", tags=["relatórios"])
Acesso = exige("relatorios")
Valor = Annotated[Decimal, Field(ge=0, le=100000, max_digits=12, decimal_places=6)]


class TarifaIA(Modelo):
    chave: str = Field(min_length=1, max_length=180)
    entrada: Valor
    saida: Valor


class TarifaWhatsApp(Modelo):
    categoria: str = Field(pattern=r"^[a-z_]{1,40}$")
    valor: Valor


class ConsumoIA(Modelo):
    chave: str
    provedor: str
    modelo: str
    execucoes: int
    tokens_entrada: int | None
    tokens_saida: int | None
    custo_estimado: Decimal | None
    tarifa: dict[str, str] | None


class ConsumoWhatsApp(Modelo):
    categoria: str
    quantidade: int
    tarifa: str | None
    custo_estimado: Decimal | None


class Relatorio(Modelo):
    conversas_entraram: int
    conversas_encerradas: int
    resolvidas_ia: int
    primeira_resposta_segundos: float | None
    ia: list[ConsumoIA]
    whatsapp: list[ConsumoWhatsApp]


@rotas.get("")
def consultar(inicio: date, fim: date, banco: Banco, _: Acesso) -> Relatorio:
    if fim < inicio or (fim - inicio).days > 365 or fim.year >= 9999:
        raise HTTPException(422, "Escolha um período de até 366 dias.")
    return Relatorio.model_validate(relatorios.consultar(banco, Atendimento(banco).empresa(), inicio, fim))


def _tarifas(banco: Banco, tipo: str, chave: str, valor) -> None:
    empresa = banco.scalar(select(Empresa).with_for_update())
    if empresa is None:
        raise HTTPException(409, "Conclua a instalação antes de salvar tarifas.")
    tarifas = dict(empresa.tarifas_relatorios)
    tarifas[tipo] = {**tarifas.get(tipo, {}), chave: valor}
    empresa.tarifas_relatorios = tarifas
    banco.commit()


@rotas.put("/tarifas/ia", status_code=204)
def salvar_tarifa_ia(dados: TarifaIA, banco: Banco, _: Acesso) -> None:
    _tarifas(banco, "ia", dados.chave, {"entrada": str(dados.entrada), "saida": str(dados.saida)})


@rotas.put("/tarifas/whatsapp", status_code=204)
def salvar_tarifa_whatsapp(dados: TarifaWhatsApp, banco: Banco, _: Acesso) -> None:
    _tarifas(banco, "whatsapp", dados.categoria, str(dados.valor))
