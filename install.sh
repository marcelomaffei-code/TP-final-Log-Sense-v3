#!/usr/bin/env bash
# install.sh - prepara el entorno de Log Sense en una instancia EC2.
# Uso: ./install.sh
set -euo pipefail

echo "== Log Sense: instalacion =="

if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: python3 no esta instalado."
    echo "En Ubuntu/Debian instalelo con:"
    echo "  sudo apt-get update && sudo apt-get install -y python3"
    exit 1
fi

echo "Interpretador: $(python3 --version)"

python3 - <<'PY'
import sys

version = sys.version_info
if (version.major, version.minor) < (3, 11):
    raise SystemExit(
        "ERROR: Log Sense requiere Python 3.11 o superior "
        "(detectado %s.%s)." % version[:2]
    )
PY

echo "Dependencias externas: ninguna (solo biblioteca estandar)."
echo "Instalacion completada correctamente."
