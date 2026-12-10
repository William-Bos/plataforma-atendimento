from datetime import datetime
from zoneinfo import ZoneInfo

from app.modelos import Empresa

DIAS = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]


def dentro_do_horario(empresa: Empresa, momento: datetime) -> bool:
    if not empresa.horario:
        return True
    local = momento.astimezone(ZoneInfo(empresa.fuso))
    faixa = empresa.horario.get(DIAS[local.weekday()])
    if not faixa:
        return False
    inicio, fim = faixa
    return inicio <= local.strftime("%H:%M") < fim
