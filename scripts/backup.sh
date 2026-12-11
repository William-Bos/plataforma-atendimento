#!/bin/sh
set -eu
umask 077

diretorio=/backups
temporario=
trap 'if [ -n "$temporario" ]; then rm -f -- "$temporario"; fi' EXIT
trap 'exit 1' INT TERM

fazer_backup() {
    destino="$diretorio/plataforma-$(date -u +%F).dump"
    temporario="$(mktemp "$diretorio/.plataforma-XXXXXX")"
    pg_dump --format=custom --no-password --file="$temporario"
    pg_restore --list "$temporario" >/dev/null
    mv -f -- "$temporario" "$destino"
    temporario=
    find "$diretorio" -maxdepth 1 -type f -name 'plataforma-????-??-??.dump' -mtime +13 -delete
    printf 'Backup concluído: %s\n' "$destino"
}

if [ "${1:-}" = agora ]; then
    fazer_backup
    exit
fi

while true; do
    if [ ! -s "$diretorio/plataforma-$(date -u +%F).dump" ]; then
        fazer_backup
    fi
    sleep 900 &
    wait $!
done
