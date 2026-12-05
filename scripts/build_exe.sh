#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m PyInstaller --clean --noconfirm --distpath ejecutable Docket.spec
echo ""
echo "Ejecutable: $(pwd)/ejecutable/Docket"
