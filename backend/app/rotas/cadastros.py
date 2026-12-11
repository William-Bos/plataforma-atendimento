import re

from fastapi import APIRouter, HTTPException
from sqlalchemy import or_, select

from app.dependencias import Banco, Logado, exige
from app.esquemas import (
    ContatoEntrada,
    ContatoSaida,
    EmpresaEntrada,
    EmpresaSaida,
    ModoTeste,
    RespostaRapidaEntrada,
    RespostaRapidaSaida,
)
from app.modelos import Contato, Empresa, RespostaRapida

rotas = APIRouter(prefix="/api", tags=["cadastros"])
Acesso = exige("configuracoes")
Respostas = exige("respostas_rapidas")


@rotas.get("/empresa")
def ver_empresa(banco: Banco) -> EmpresaSaida:
    """Público: a tela de login usa nome, logo e cor."""
    empresa = banco.scalar(select(Empresa))
    if empresa is None:
        raise HTTPException(404, "Instalação ainda não configurada")
    return EmpresaSaida.model_validate(empresa)


@rotas.put("/empresa")
def salvar_empresa(dados: EmpresaEntrada, banco: Banco, _: Acesso) -> EmpresaSaida:
    empresa = banco.scalar(select(Empresa))
    for campo, valor in dados.model_dump().items():
        setattr(empresa, campo, valor)
    banco.commit()
    return EmpresaSaida.model_validate(empresa)


@rotas.get("/contatos")
def listar_contatos(banco: Banco, _: Logado, busca: str = "") -> list[ContatoSaida]:
    consulta = select(Contato).order_by(Contato.nome).limit(500)
    if busca:
        termo = f"%{busca.strip()}%"
        consulta = consulta.where(or_(Contato.nome.ilike(termo), Contato.telefone.ilike(termo),
                                      Contato.email.ilike(termo)))
    return [ContatoSaida.model_validate(c) for c in banco.scalars(consulta)]


@rotas.put("/contatos/{contato_id}")
def editar_contato(contato_id: int, dados: ContatoEntrada, banco: Banco, _: Logado) -> ContatoSaida:
    contato = banco.get(Contato, contato_id)
    if contato is None:
        raise HTTPException(404, "Contato não encontrado")
    contato.nome, contato.email, contato.observacoes = dados.nome, dados.email, dados.observacoes
    contato.etiquetas = sorted({e.strip() for e in dados.etiquetas if e.strip()})
    contato.campos = dados.campos
    banco.commit()
    return ContatoSaida.model_validate(contato)


@rotas.get("/respostas-rapidas")
def listar_respostas(banco: Banco, _: Logado) -> list[RespostaRapidaSaida]:
    return [RespostaRapidaSaida.model_validate(r)
            for r in banco.scalars(select(RespostaRapida).order_by(RespostaRapida.atalho))]


@rotas.post("/respostas-rapidas", status_code=201)
def criar_resposta(dados: RespostaRapidaEntrada, banco: Banco, _: Respostas) -> RespostaRapidaSaida:
    if banco.scalar(select(RespostaRapida).where(RespostaRapida.atalho == dados.atalho)):
        raise HTTPException(409, "Já existe esse atalho")
    resposta = RespostaRapida(atalho=dados.atalho, texto=dados.texto)
    banco.add(resposta)
    banco.commit()
    return RespostaRapidaSaida.model_validate(resposta)


@rotas.delete("/respostas-rapidas/{resposta_id}", status_code=204)
def apagar_resposta(resposta_id: int, banco: Banco, _: Respostas) -> None:
    resposta = banco.get(RespostaRapida, resposta_id)
    if resposta:
        banco.delete(resposta)
        banco.commit()


@rotas.get("/empresa/modo-teste")
def ver_modo_teste(banco: Banco, _: Acesso) -> ModoTeste:
    """Só a gestão vê: a lista de números não aparece na rota pública /empresa."""
    empresa = banco.scalar(select(Empresa))
    return ModoTeste(ativo=empresa.modo_teste, numeros=empresa.numeros_teste or [])


@rotas.put("/empresa/modo-teste")
def salvar_modo_teste(dados: ModoTeste, banco: Banco, _: Acesso) -> ModoTeste:
    empresa = banco.scalar(select(Empresa))
    numeros = list(dict.fromkeys(n.strip() for n in dados.numeros if len(re.sub(r"\D", "", n)) >= 8))
    if dados.ativo and not numeros:
        raise HTTPException(422, "Cadastre pelo menos um número liberado para ligar o modo teste")
    empresa.modo_teste, empresa.numeros_teste = dados.ativo, numeros
    banco.commit()
    return ModoTeste(ativo=empresa.modo_teste, numeros=numeros)
