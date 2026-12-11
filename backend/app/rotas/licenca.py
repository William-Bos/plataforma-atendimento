from fastapi import APIRouter, HTTPException
from pydantic import Field

from app.dependencias import Banco, exige
from app.esquemas import Modelo
from app.servicos.atendimento import Atendimento
from app.servicos.licenca import EstadoLicenca, verificar

rotas = APIRouter(prefix="/api/licenca", tags=["licença"])
Acesso = exige("canais")


class LicencaEntrada(Modelo):
    codigo: str = Field(min_length=1, max_length=4096)


@rotas.get("")
def consultar(banco: Banco, _: Acesso) -> EstadoLicenca:
    return verificar(Atendimento(banco).empresa().licenca_assinada)


@rotas.put("")
def ativar(dados: LicencaEntrada, banco: Banco, _: Acesso) -> EstadoLicenca:
    codigo = dados.codigo.strip()
    estado = verificar(codigo)
    if estado.estado != "ativa":
        raise HTTPException(422, "Use uma licença válida, dentro do prazo, emitida para esta instalação.")
    empresa = Atendimento(banco).empresa()
    empresa.licenca_assinada = codigo
    banco.commit()
    return estado
