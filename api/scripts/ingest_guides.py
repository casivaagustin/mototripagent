"""Extrae lugares georreferenciados de las guías de viaje en PDF (data/, no versionado) a un JSON del repo.

    cd api && uv run --with pdfplumber python -m scripts.ingest_guides ../data

Solo se guardan **datos** (nombre, categoría, provincia, coordenadas y atributos como si el camping acepta
motos), nunca los textos de las guías. Cada lugar sale de un link «Cómo llegar» a Google Maps: la
coordenada está en el link y el nombre es el título más cercano arriba de él, en su misma columna.
"""

import json
import re
import sys
from pathlib import Path

import pdfplumber

OUT = Path(__file__).resolve().parents[1] / "app" / "data" / "guia_lugares.json"
COORD = re.compile(r"destination=(-?\d+\.\d+),(-?\d+\.\d+)")
PROVINCES = ["Buenos Aires", "CABA", "Catamarca", "Chaco", "Chubut", "Córdoba", "Corrientes", "Entre Ríos", "Formosa", "Jujuy",
             "La Pampa", "La Rioja", "Mendoza", "Misiones", "Neuquén", "Río Negro", "Salta", "San Juan", "San Luis", "Santa Cruz",
             "Santa Fe", "Santiago del Estero", "Tierra del Fuego", "Tucumán"]


def _lines(words):
    lines: dict[int, list] = {}
    for w in words:
        lines.setdefault(round(w["top"]), []).append(w)
    return [(t, sorted(ws, key=lambda w: w["x0"])) for t, ws in sorted(lines.items())]


def _text(ws):
    return re.sub(r"\s+", " ", " ".join(w["text"] for w in ws)).strip()


def _province(text: str) -> str | None:
    found = [p for p in PROVINCES if re.search(rf"\b{re.escape(p)}\b", text, re.IGNORECASE)]
    return max(found, key=len) if found else None


def _page_province(page, words) -> str | None:
    """La provincia sale del encabezado o del pie de página («SANTA CRUZ · PATAGONIA»)."""
    edge = [w for w in words if w["top"] < 60 or w["bottom"] > page.height - 40]
    return _province(_text(edge))


def _column(page, link, words):
    """Dos columnas si hay otro link a la misma altura del otro lado de la página."""
    mid = page.width / 2
    twin = any(abs(h["top"] - link["top"]) < 5 and (h["x0"] < mid) != (link["x0"] < mid) for h in page.hyperlinks)
    if not twin:
        return words
    left = link["x0"] < mid
    return [w for w in words if (w["x0"] < mid - 10) == left]


def _title(lines, link, is_title, max_up=260):
    """Título más cercano arriba del link (puede ocupar dos renglones)."""
    above = [(t, ws) for t, ws in lines if link["top"] - max_up <= t <= link["top"] + 2 and any(is_title(w) for w in ws)]
    if not above:
        return None, None
    t, ws = above[-1]
    parts = [_text([w for w in ws if is_title(w)])]
    gap = 45 if parts[0].startswith("(") else 30  # «(camping sindical de …)» es la segunda línea del nombre
    prev = [(pt, pws) for pt, pws in above if t - gap <= pt < t]
    if prev:  # título en dos renglones
        parts.insert(0, _text([w for w in prev[-1][1] if is_title(w)]))
    return " ".join(parts), t


def pasaporte(path: Path) -> list[dict]:
    out = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            links = [h for h in page.hyperlinks if COORD.search(h.get("uri") or "")]
            if not links:
                continue
            words = page.extract_words(extra_attrs=["fontname", "size"])
            heading = _text([w for w in words if "Caveat" in w["fontname"] and w["size"] >= 28])
            province = _province(heading) or _page_province(page, words)
            category = "camping" if heading.lower().startswith("camping") else "turistico"
            kind = "secreto" if "secreto" in heading.lower() else ("camping" if category == "camping" else "lugar")
            for link in links:
                col = _column(page, link, words)
                lines = _lines(col)
                name, top = _title(lines, link, lambda w: "Caveat" in w["fontname"] and 14 <= w["size"] < 28)
                if not name:
                    continue
                block = _text([w for t, ws in lines if top <= t <= link["top"] for w in ws])
                attrs = {"tipo": kind}
                if category == "camping":
                    m = re.search(r"Moto (✓|✗|¿\?)", block)
                    attrs["motos"] = {"✓": True, "✗": False}.get(m.group(1)) if m else None
                    attrs["servicios"] = [s for s in ("duchas", "luz", "proveeduría", "parrillas/fogones", "wifi") if s in block]
                    attrs["administracion"] = next((a for a in ("Municipal", "Privado", "Sindical", "Nacional", "Provincial") if a in block), None)
                lat, lon = (float(x) for x in COORD.search(link["uri"]).groups())
                if name.startswith("("):  # solo se leyó el renglón entre paréntesis
                    name = name.strip("() ")
                    name = name[0].upper() + name[1:]
                cat = "camping" if name.lower().startswith(("camping", "zona de acampe")) else category
                out.append({"name": name, "category": cat, "province": province, "lat": lat, "lon": lon, "attrs": attrs})
    return out


def rutas_escenicas(path: Path) -> list[dict]:
    out = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            links = [h for h in page.hyperlinks if COORD.search(h.get("uri") or "")]
            if not links:
                continue
            words = page.extract_words(extra_attrs=["fontname", "size"])
            tramo = _text([w for w in words if "Oswald" in w["fontname"] and w["size"] >= 20]).title()
            header = _text([w for w in words if w["top"] < 90])
            province = _province(header) or _page_province(page, words)
            for link in links:
                lines = _lines(words)
                # miradores: título en Inter ~9,4 pt alineado con el link; se descarta «Ir al inicio del tramo»
                near = [(t, ws) for t, ws in lines if link["top"] - 140 <= t <= link["top"] + 2]
                if any("inicio" in _text(ws).lower() for t, ws in near if t >= link["top"] - 12):
                    continue
                # título del mirador: renglón en Inter ~9,4 pt que arranca alineado con el link (y puede seguir abajo)
                is_t = lambda w: "Inter" in w["fontname"] and 9.2 <= w["size"] <= 9.8 and w["x0"] >= link["x0"] - 30  # noqa: E731
                cand = [(t, [w for w in ws if is_t(w)]) for t, ws in near]
                cand = [(t, ws) for t, ws in cand if ws and abs(ws[0]["x0"] - link["x0"]) < 30]
                if not cand:
                    continue
                t0 = cand[-1][0]
                for t, ws in reversed(cand):  # el título es el primer renglón del último bloque de título
                    if t0 - t > 14:
                        break
                    t0 = t
                name = _text([w for t, ws in cand if t0 <= t <= t0 + 14 for w in ws])
                lat, lon = (float(x) for x in COORD.search(link["uri"]).groups())
                name = re.sub(r"^\d+\s+", "", name)
                if name.startswith("(") or len(name.split()) < 2:  # «Mirador», «(Huacalera)»: nombre por el tramo
                    name = f"Mirador · {tramo}"
                out.append({"name": name, "category": "turistico", "province": province,
                            "lat": lat, "lon": lon, "attrs": {"tipo": "mirador", "tramo": tramo}})
    return out


def main(folder: str):
    places = []
    for pdf in sorted(Path(folder).glob("*.pdf")):
        with pdfplumber.open(pdf) as doc:
            title = (doc.metadata or {}).get("Title", "")
        if title.startswith("Pasaporte Argentina"):
            places += pasaporte(pdf)
        elif title.startswith("Rutas escénicas"):
            places += rutas_escenicas(pdf)
    seen, unique = set(), []
    for p in places:  # el mismo punto puede aparecer en varias páginas
        key = (round(p["lat"], 4), round(p["lon"], 4), p["category"])
        if key not in seen:
            seen.add(key)
            unique.append(p)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(unique, ensure_ascii=False, indent=1))
    print(f"{len(unique)} lugares → {OUT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../data")


# ------------------------------------------------------------------ teléfonos útiles por provincia

PHONE = re.compile(r"(\+54[\d\s-]{8,}|\(0\d{2,4}\)\s?\d|0\d{2,4}\s?-\s?\d|0\d{3,4}-\d|0800-\d{3}-\d{4}|\*\d{3}\b)")
SECTIONS = {"POLICÍA": "policia_salud", "RUTAS": "rutas", "PARQUES": "parques", "HOSPITALES": "hospitales", "AUXILIO": "auxilio"}


def telefonos(path: Path) -> dict:
    """{provincia: {emergencias: [...], policia_salud|rutas|parques|hospitales|auxilio: [{nombre, telefono, detalle}]}}"""
    out: dict[str, dict] = {}
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = page.extract_words(extra_attrs=["fontname", "size"])
            if "TELÉFONOS" not in _text([w for w in words if w["top"] > page.height - 40]):
                continue
            heads = sorted(((w["top"], _province(_text([x for x in words if abs(x["top"] - w["top"]) < 3 and "Caveat" in x["fontname"]])))
                            for w in words if "Caveat" in w["fontname"] and w["size"] >= 20), key=lambda h: h[0])
            heads = [h for i, h in enumerate(heads) if h[1] and (i == 0 or heads[i - 1][1] != h[1])]
            mid = page.width / 2
            for i, (top, prov) in enumerate(heads):
                bottom = heads[i + 1][0] if i + 1 < len(heads) else page.height - 40
                data = out.setdefault(prov, {"emergencias": []})
                region = [w for w in words if top - 2 <= w["top"] < bottom - 2]
                data["emergencias"] += [w["text"].strip("·") for w in region if "Oswald" in w["fontname"] and w["text"].strip("·").isdigit()]
                for left in (True, False):
                    col = [w for w in region if (w["x0"] < mid - 5) == left]
                    lines: list[list] = []
                    for w in sorted(col, key=lambda w: (w["top"], w["x0"])):
                        if lines and abs(lines[-1][0]["top"] - w["top"]) < 2.5:
                            lines[-1].append(w)
                        else:
                            lines.append([w])
                    section, entry = None, None
                    for ws in lines:
                        ws.sort(key=lambda w: w["x0"])
                        text, size = _text(ws), max(w["size"] for w in ws)
                        if "Emoji" in ws[0]["fontname"] and size >= 8.5:
                            section = next((v for k, v in SECTIONS.items() if k in text.upper()), None)
                            entry = None
                            continue
                        if not section or "Caveat" in ws[0]["fontname"]:
                            continue
                        m = PHONE.search(text)
                        if m and size >= 7.5:  # renglón con nombre y teléfono
                            name, phone = text[: m.start()].strip(" —-"), text[m.start():].strip()
                            if not name and entry:  # el teléfono vino en un renglón propio, el nombre sigue abajo
                                entry["telefono"] = phone
                                continue
                            entry = {"nombre": name, "telefono": phone, "detalle": None}
                            data.setdefault(section, []).append(entry)
                        elif entry and 7.5 <= size < 8.5 and not m:  # nombre en dos renglones
                            entry["nombre"] = f"{entry['nombre']} {text}".strip()
                        elif entry and size < 7.5 and not entry["detalle"]:
                            entry["detalle"] = text
            for d in out.values():
                d["emergencias"] = sorted(set(d["emergencias"]), key=lambda x: (len(x), x))
    return out


def main_telefonos(folder: str):
    pdf = next(p for p in Path(folder).glob("*.pdf") if (pdfplumber.open(p).metadata or {}).get("Title") == "ruta.html")  # «Ruta segura con datos»
    data = telefonos(pdf)
    dest = OUT.parent / "telefonos.json"
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    print(f"teléfonos de {len(data)} provincias → {dest}")
