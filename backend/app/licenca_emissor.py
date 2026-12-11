"""Ferramenta para emitir licenças offline fora das instalações dos clientes."""

import argparse
import os
from datetime import date
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.servicos.licenca import DadosLicenca, emitir


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    comandos = cli.add_subparsers(dest="comando", required=True)
    gerar = comandos.add_parser("gerar-chave", help="Cria uma chave privada e imprime a chave pública")
    gerar.add_argument("arquivo", type=Path)
    licenca = comandos.add_parser("emitir", help="Assina a licença de uma instalação")
    licenca.add_argument("arquivo", type=Path, help="Arquivo da chave privada")
    licenca.add_argument("instalacao", help="Identificador exibido no painel do cliente")
    licenca.add_argument("vence_em", type=date.fromisoformat)
    licenca.add_argument("edicoes", nargs="+", choices=["conecta", "oficial"])
    argumentos = cli.parse_args()
    if argumentos.comando == "gerar-chave":
        chave = Ed25519PrivateKey.generate()
        with open(os.open(argumentos.arquivo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as arquivo:
            arquivo.write(chave.private_bytes_raw())
        print(chave.public_key().public_bytes_raw().hex())
    else:
        chave = Ed25519PrivateKey.from_private_bytes(argumentos.arquivo.read_bytes())
        print(emitir(DadosLicenca(
            instalacao=argumentos.instalacao, vence_em=argumentos.vence_em, edicoes=set(argumentos.edicoes),
        ), chave))


if __name__ == "__main__":
    main()
