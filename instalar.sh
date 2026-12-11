#!/usr/bin/env bash
# Instala a plataforma numa VPS Ubuntu/Debian limpa.
# Uso: sudo ./instalar.sh atendimento.suaempresa.com.br
set -euo pipefail

DOMINIO="${1:-}"
if [ -z "$DOMINIO" ]; then
  echo "Informe o domínio: sudo ./instalar.sh atendimento.suaempresa.com.br"
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "Instalando o Docker..."
  curl -fsSL https://get.docker.com | sh
fi

if [ ! -f .env ]; then
  echo "Gerando o arquivo .env..."
  umask 077
  cat > .env <<CONF
DOMINIO=$DOMINIO
SENHA_BANCO=$(openssl rand -hex 24)
PORTA_PAINEL=127.0.0.1:8080
CONF
fi

if ! grep -q '^IA_CHAVE_CRIPTOGRAFIA=.' .env; then
  printf '\nIA_CHAVE_CRIPTOGRAFIA=%s\n' "$(openssl rand -hex 32)" >> .env
fi
if ! grep -q '^LICENCA_INSTALACAO=.' .env; then
  printf '\nLICENCA_INSTALACAO=%s\n' "$(openssl rand -hex 16)" >> .env
fi
if ! grep -q '^CODIGO_INSTALACAO=.' .env; then
  printf '\nCODIGO_INSTALACAO=%s\n' "$(openssl rand -hex 6)" >> .env
fi
chmod 600 .env

PERFIS=(--profile producao)
if [ "${CONECTA:-0}" = "1" ]; then
  if ! grep -q '^CONECTA_TOKEN=.' .env; then
    printf '\nCONECTA_TOKEN=%s\n' "$(openssl rand -hex 32)" >> .env
  fi
  PERFIS+=(--profile conecta)
fi
docker compose "${PERFIS[@]}" up -d --build
echo
echo "Pronto. Aponte o DNS de $DOMINIO para o IP desta VPS e abra https://$DOMINIO"
echo "No primeiro acesso, o painel pede os dados da empresa e do primeiro gestor."
echo "Código da primeira configuração: $(grep '^CODIGO_INSTALACAO=' .env | cut -d= -f2)"
