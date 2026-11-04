"""Extrae los itinerarios día por día de una guía de planificación (PDF en data/, no versionado).

    cd api && uv run python -m scripts.ingest_itineraries ../data

Guarda solo datos (región, días, tramo, km, horas, km de ripio) en evals/dataset/itinerarios_guia.json,
como referencia de expertos para la evaluación.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "evals" / "dataset" / "itinerarios_guia.json"
HEADER = re.compile(r"PLANIFICADOR DE VIAJE · ([A-ZÁÉÍÓÚÑ ]+?) · (\d+) DÍAS")
DAY = re.compile(r"\n\s*(\d{1,2})\s*\n\s*DÍA\b")


def _hours(block: str) -> float | None:
    m = re.search(r"⏱\s*(\d+)\s*(½)?\s*h(?:\s*(\d+))?", block)
    if not m:
        return None
    return int(m.group(1)) + (0.5 if m.group(2) else 0) + (int(m.group(3)) / 60 if m.group(3) else 0)


def _gravel(block: str, km: int | None) -> int:
    flat = re.sub(r"\s+", " ", block)
    if not re.search(r"ripio", flat, re.I):
        return 0
    m = re.search(r"\+\s*(?:unos\s*)?(\d+)\s*(?:km)?", flat)
    if m:
        return int(m.group(1))
    return km or 0 if re.search(r"\bRipio\b", flat) else 0


def parse(text: str) -> list[dict]:
    its: dict[tuple, dict] = {}
    current = None
    for page in text.split("\f"):
        m = HEADER.search(page)
        if m:
            current = (m.group(1).strip().title(), int(m.group(2)))
        if not current:
            continue
        parts = DAY.split(page)
        for i in range(1, len(parts), 2):
            day, block = int(parts[i]), parts[i + 1]
            tramo = next((re.split(r"\s{2,}", l.strip())[0] for l in block.split("\n") if "→" in l), None)
            km = re.search(r"(\d[\d.]*)\s*km", block)
            km = int(km.group(1).replace(".", "")) if km else None
            its.setdefault(current, {})[day] = {"dia": day, "tramo": tramo, "km": km, "horas": _hours(block), "ripio_km": _gravel(block, km)}
    return [{"region": r, "dias": n, "etapas": [v for _, v in sorted(days.items())]} for (r, n), days in sorted(its.items())]


def main(folder: str):
    pdf = next(p for p in Path(folder).glob("*.pdf")
               if "Planificador de viaje" in subprocess.run(["pdfinfo", str(p)], capture_output=True, text=True).stdout)
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    data = parse(text)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    days = sum(len(i["etapas"]) for i in data)
    print(f"{len(data)} itinerarios, {days} días → {OUT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../data")
