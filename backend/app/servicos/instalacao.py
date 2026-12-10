from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modelos import Canal, Empresa, Fila, Perfil, Presenca, RespostaRapida, TipoCanal, Usuario
from app.seguranca import gerar_hash_senha
from app.servicos.modelos_prontos import HORARIO_COMERCIAL, MODELOS


def instalada(sessao: Session) -> bool:
    return (sessao.scalar(select(func.count()).select_from(Empresa)) or 0) > 0


def instalar(sessao: Session, empresa: str, nome: str, email: str, senha: str, modelo: str) -> Usuario:
    """Primeira configuração: cria a empresa, o primeiro gestor e as filas do modelo escolhido."""
    base = MODELOS.get(modelo, MODELOS["clinica"])
    sessao.add(Empresa(
        nome=empresa, cor_primaria=base["cor"], horario=HORARIO_COMERCIAL,
        mensagem_boas_vindas=base["boas_vindas"].replace("{empresa}", empresa),
        mensagem_fora_horario=base["fora_horario"],
    ))
    gestor = Usuario(nome=nome, email=email.lower().strip(), senha_hash=gerar_hash_senha(senha),
                     perfil=Perfil.GESTOR, presenca=Presenca.ONLINE, limite_conversas=10)
    sessao.add(gestor)
    for ordem, (nome_fila, descricao) in enumerate(base["filas"]):
        fila = Fila(nome=nome_fila, descricao=descricao, ordem=ordem)
        fila.membros.append(gestor)
        sessao.add(fila)
    for atalho, texto in base["respostas"]:
        sessao.add(RespostaRapida(atalho=atalho, texto=texto))
    sessao.add(Canal(tipo=TipoCanal.SIMULADO, nome="Simulador", numero="simulador"))
    sessao.commit()
    return gestor
