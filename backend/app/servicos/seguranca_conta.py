"""Proteções da conta: bloqueio de tentativas, senha forte e autenticador (TOTP, RFC 6238)."""

import base64
import hashlib
import hmac
import secrets
import struct
from datetime import timedelta
from urllib.parse import quote

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import configuracao
from app.modelos import TentativaLogin, Usuario
from app.relogio import agora

JANELA = timedelta(minutes=15)
MAX_POR_EMAIL = 8
MAX_POR_IP = 20

SENHAS_FRACAS = {
    "12345678", "123456789", "1234567890", "password", "password1", "senha123", "senha1234",
    "qwerty123", "abc12345", "painel123", "11111111", "00000000", "admin123", "mudar123",
}


# ---------- bloqueio de tentativas (guardado no banco: vale por IP e por e-mail, sobrevive a reinício) ----------

def _chaves(email: str, ip: str) -> tuple[str, str]:
    return "email:" + email[:200], "ip:" + ip[:45]


def bloqueado(banco: Session, email: str, ip: str) -> bool:
    limite = agora() - JANELA
    banco.execute(delete(TentativaLogin).where(TentativaLogin.criado_em < limite))
    chave_email, chave_ip = _chaves(email, ip)
    contagem = dict(banco.execute(
        select(TentativaLogin.chave, func.count()).where(
            TentativaLogin.chave.in_([chave_email, chave_ip]), TentativaLogin.criado_em >= limite,
        ).group_by(TentativaLogin.chave)
    ).all())
    return contagem.get(chave_email, 0) >= MAX_POR_EMAIL or contagem.get(chave_ip, 0) >= MAX_POR_IP


def registrar_falha(banco: Session, email: str, ip: str) -> None:
    for chave in _chaves(email, ip):
        banco.add(TentativaLogin(chave=chave, criado_em=agora()))
    banco.commit()


def limpar_falhas(banco: Session, email: str) -> None:
    banco.execute(delete(TentativaLogin).where(TentativaLogin.chave == "email:" + email[:200]))
    banco.commit()


# ---------- política de senha ----------

def validar_senha(senha: str, email: str = "") -> str:
    """Devolve a senha se for aceitável; senão levanta ValueError com a explicação."""
    if len(senha) < 8:
        raise ValueError("A senha precisa ter pelo menos 8 caracteres.")
    if senha.lower() in SENHAS_FRACAS or len(set(senha)) < 4:
        raise ValueError("Essa senha é muito comum. Escolha outra.")
    if not any(c.isalpha() for c in senha) or not any(c.isdigit() for c in senha):
        raise ValueError("A senha precisa ter letras e números.")
    usuario = email.split("@")[0].lower()
    if len(usuario) >= 4 and usuario in senha.lower():
        raise ValueError("A senha não pode conter o seu e-mail.")
    return senha


# ---------- autenticador (TOTP) ----------

def _cifrador() -> AESGCM:
    try:
        chave = bytes.fromhex(configuracao().ia_chave_criptografia)
        if len(chave) != 32:
            raise ValueError
    except ValueError:
        # Instalação sem chave própria (ex.: teste local): deriva uma do banco, que só a API conhece.
        chave = hashlib.sha256(b"totp|" + configuracao().database_url.encode()).digest()
    return AESGCM(chave)


def novo_segredo() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def cifrar_segredo(segredo: str) -> bytes:
    nonce = secrets.token_bytes(12)
    return nonce + _cifrador().encrypt(nonce, segredo.encode(), b"totp")


def abrir_segredo(dados: bytes) -> str | None:
    try:
        return _cifrador().decrypt(dados[:12], dados[12:], b"totp").decode()
    except (InvalidTag, ValueError):
        return None


def _codigo(segredo: str, passo: int) -> str:
    chave = base64.b32decode(segredo + "=" * (-len(segredo) % 8))
    resumo = hmac.new(chave, struct.pack(">Q", passo), hashlib.sha1).digest()
    desloc = resumo[-1] & 0x0F
    numero = (struct.unpack(">I", resumo[desloc:desloc + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{numero:06d}"


def passo_valido(segredo: str, codigo: str, depois_de: int | None = None) -> int | None:
    """Confere o código de 6 dígitos (tolera 30 s para cada lado). Devolve o passo usado ou None.
    `depois_de` impede reutilizar o mesmo código."""
    codigo = codigo.strip().replace(" ", "")
    if len(codigo) != 6 or not codigo.isdigit():
        return None
    atual = int(agora().timestamp()) // 30
    for passo in (atual - 1, atual, atual + 1):
        if depois_de is not None and passo <= depois_de:
            continue
        if hmac.compare_digest(_codigo(segredo, passo), codigo):
            return passo
    return None


def uri_autenticador(segredo: str, email: str, empresa: str) -> str:
    emissor = quote(empresa or "Plataforma")
    return f"otpauth://totp/{emissor}:{quote(email)}?secret={segredo}&issuer={emissor}&digits=6&period=30"


def gerar_codigos_recuperacao() -> tuple[list[str], list[str]]:
    """Devolve (códigos para mostrar uma vez, hashes para guardar)."""
    codigos = [f"{secrets.token_hex(2)}-{secrets.token_hex(2)}-{secrets.token_hex(2)}" for _ in range(8)]
    return codigos, [_hash_codigo(c) for c in codigos]


def _hash_codigo(codigo: str) -> str:
    return hashlib.sha256(codigo.strip().lower().encode()).hexdigest()


def usar_codigo_recuperacao(usuario: Usuario, codigo: str) -> bool:
    hash_ = _hash_codigo(codigo)
    guardados = list(usuario.codigos_recuperacao or [])
    if hash_ not in guardados:
        return False
    guardados.remove(hash_)
    usuario.codigos_recuperacao = guardados
    return True


def conferir_segundo_fator(usuario: Usuario, codigo: str) -> bool:
    segredo = abrir_segredo(usuario.totp_segredo) if usuario.totp_segredo else None
    if segredo:
        passo = passo_valido(segredo, codigo, usuario.totp_ultimo_passo)
        if passo is not None:
            usuario.totp_ultimo_passo = passo
            return True
    return usar_codigo_recuperacao(usuario, codigo)


# ---------- arquivos de texto enviados pelo painel (CSV, TXT, Markdown) ----------

def validar_texto_de_arquivo(texto: str) -> str:
    """Recusa conteúdo binário (executáveis, PDFs, imagens renomeados) e caracteres de controle."""
    if any(ord(c) < 32 and c not in "\n\r\t" for c in texto) or "\x7f" in texto or "\ufffd" in texto[:2000]:
        raise ValueError("O arquivo não parece ser um texto simples. Envie apenas .txt, .md ou .csv.")
    return texto


def neutralizar_formula(valor: str) -> str:
    """Evita que uma célula como =HYPERLINK(...) vire fórmula quando o dado for aberto numa planilha."""
    return "'" + valor if valor[:1] in ("=", "+", "-", "@", "\t", "\r") else valor
