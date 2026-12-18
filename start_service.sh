#!/usr/bin/env bash
# start_service.sh - ejecuta Log Sense en el servidor.
#
# La aplicacion es una consola interactiva; en EC2 se corre una
# demostracion de extremo a extremo no interactiva que ejercita los
# componentes reales del sistema:
#   ingesta -> parser -> LogEntry -> BPlusTree -> busqueda ->
#   reportes -> persistencia -> validacion.
#
# Para uso interactivo conectese por SSH y ejecute: python3 main.py
set -euo pipefail

cd "$(dirname "$0")"

echo "== Log Sense: demostracion de extremo a extremo =="
echo

echo "--- 1. Carga, busqueda, reportes y validacion ---"
python3 prueba_general.py

echo
echo "--- 2. Persistencia (guardado y recuperacion) ---"
python3 prueba_persistencia.py

echo
echo "== Log Sense finalizado correctamente =="
