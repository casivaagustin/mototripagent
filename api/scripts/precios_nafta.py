"""Baja los precios de nafta vigentes, los valida y los guarda en un archivo (ADR-0021).

    python -m scripts.precios_nafta <destino.csv>

El sitio de Energía no responde desde afuera del país: si el servidor está en el exterior, se corre
desde una máquina en Argentina y se copia a `$CACHE_DIR/energia-surtidor.csv`. La app toma el archivo
nuevo sin reiniciar.
"""

import sys
from pathlib import Path

from app.clients.energia import download

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    download(Path(sys.argv[1]))
    print(f"precios de nafta actualizados: {sys.argv[1]}")
