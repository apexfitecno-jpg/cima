#!/usr/bin/env bash
# Crea una base PostgreSQL local DESECHABLE, aplica el esquema y ejecuta las pruebas.
# No toca Supabase ni ninguna base real.
set -euo pipefail
cd "$(dirname "$0")/../.."
PGBIN=${PGBIN:-/usr/lib/postgresql/16/bin}
TMP=$(mktemp -d)
trap '$PGBIN/pg_ctl -D "$TMP/data" stop -m fast >/dev/null 2>&1 || true; rm -rf "$TMP"' EXIT
RUNAS=""; [ "$(id -u)" = 0 ] && { chown -R postgres "$TMP"; RUNAS="runuser -u postgres --"; }
$RUNAS $PGBIN/initdb -D "$TMP/data" -A trust -U postgres >/dev/null
$RUNAS $PGBIN/pg_ctl -D "$TMP/data" -o "-k $TMP -p 55432 -c listen_addresses=''" -l "$TMP/log" start -w >/dev/null
PSQL="psql -X -t -h $TMP -p 55432 -U postgres -v ON_ERROR_STOP=1 -q"
$PSQL -c "create database cima_test"
$PSQL -d cima_test -f tests/db/auth_stub.sql
$PSQL -d cima_test -f db/schema.sql
$PSQL -d cima_test -f tests/db/test_schema.sql
# Bloque social en una base limpia (con las políticas del bucket)
$PSQL -c "create database cima_social"
$PSQL -d cima_social -f tests/db/auth_stub.sql
$PSQL -d cima_social -f db/schema.sql
$PSQL -d cima_social -c "$(sed -n '/-- 3) Fotos de publicaciones/,$p' db/storage.sql)"
$PSQL -d cima_social -f tests/db/test_social.sql
# Logros en una base limpia
$PSQL -c "create database cima_logros"
$PSQL -d cima_logros -f tests/db/auth_stub.sql
$PSQL -d cima_logros -f db/schema.sql
$PSQL -d cima_logros -f tests/db/test_logros.sql
# Modo Pro en una base limpia
$PSQL -c "create database cima_pro"
$PSQL -d cima_pro -f tests/db/auth_stub.sql
$PSQL -d cima_pro -f db/schema.sql
$PSQL -d cima_pro -f tests/db/test_pro.sql
# Resumen de sesiones antiguas en una base limpia
$PSQL -c "create database cima_resumen"
$PSQL -d cima_resumen -f tests/db/auth_stub.sql
$PSQL -d cima_resumen -f db/schema.sql
$PSQL -d cima_resumen -f tests/db/test_resumen.sql
# Plan de entrenamiento en una base limpia
$PSQL -c "create database cima_plan"
$PSQL -d cima_plan -f tests/db/auth_stub.sql
$PSQL -d cima_plan -f db/schema.sql
$PSQL -d cima_plan -f db/seed/catalogo_ejercicios.sql
$PSQL -d cima_plan -f tests/db/test_plan.sql
