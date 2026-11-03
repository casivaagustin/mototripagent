"""Tramos sin señal de celular (datos de guías de viaje) con su geometría real, a app/data/sin_senal.json.

    cd api && uv run python -m scripts.build_no_signal

Usa el ruteo del proyecto (Nominatim + OSRM, con caché) para trazar cada tramo entre sus dos pueblos.
"""

import json

from app.clients import routing
from app.geo import sample

# ruta, desde, hasta, provincia, km entre surtidores, última carga antes, primera después, nota, confirmado
TRAMOS = [
    ("RN 40", "Bajo Caracoles", "Gobernador Gregores", "Santa Cruz", 230, "Bajo Caracoles (no figura en el listado oficial: confirmá que haya nafta)", "Gobernador Gregores (YPF)", "Si en Bajo Caracoles no hay nafta, no sigas: la carga verificada más cercana es Gregores.", True),
    ("RN 40", "Perito Moreno", "Bajo Caracoles", "Santa Cruz", 130, "Perito Moreno (YPF y Axion)", "Bajo Caracoles (confirmá)", "En invierno puede haber nieve en el tramo.", True),
    ("RN 40", "Río Mayo", "Perito Moreno", "Chubut", 125, "Río Mayo (YPF)", "Perito Moreno (YPF y Axion)", None, True),
    ("RN 3", "Puerto San Julián", "Fitz Roy", "Santa Cruz", 270, "Puerto San Julián (YPF)", "Fitz Roy (bandera blanca)", None, True),
    ("RN 52", "Susques", "Paso de Jama", "Jujuy", 125, "Susques", "Paso de Jama (confirmá)", "A unos 4.200 m: la moto rinde menos y el paso puede cerrar por nieve o viento.", True),
    ("RN 40", "Cachi", "Cafayate", "Salta", 160, "Cachi (YPF)", "Cafayate (YPF)", "Gran parte de ripio; hay surtidores chicos en Seclantás, Molinos, Angastaco y San Carlos que no siempre tienen.", True),
    ("RN 40", "Barrancas, Neuquén", "Malargüe", "Neuquén y Mendoza", 210, "Barrancas (bandera blanca)", "Malargüe (YPF)", None, True),
    ("RN 25", "Paso de Indios", "Tecka", "Chubut", 165, "Paso de Indios (Puma)", "Tecka (YPF)", "En invierno puede cortarse por nieve y escarcha.", True),
    ("RN 23", "Valcheta", "Maquinchao", "Río Negro", 265, "Valcheta (YPF)", "Los Menucos y Maquinchao (YPF)", None, True),
    ("RP 23", "El Chaltén", "Tres Lagos", "Santa Cruz", 125, "El Chaltén", "Tres Lagos", "Sin confirmación oficial: relatos de viajeros.", False),
    ("RN 40", "Tres Lagos", "Bajo Caracoles", "Santa Cruz", 400, "Tres Lagos", "Bajo Caracoles", "Sin confirmación oficial: relatos de viajeros. En invierno, tramos solo 4x4.", False),
]


def main():
    out = []
    for ruta, a, b, prov, km, antes, despues, nota, ok in TRAMOS:
        pa, pb = routing.geocode(f"{a}, Argentina"), routing.geocode(f"{b}, Argentina")
        r = routing.route([(pa["lon"], pa["lat"]), (pb["lon"], pb["lat"])])
        coords = [[round(lon, 5), round(lat, 5)] for lon, lat in sample(r["coords"], r["cum_km"], 2)]
        out.append({"ruta": ruta, "desde": a.split(",")[0], "hasta": b.split(",")[0], "provincia": prov, "km_sin_surtidor": km,
                    "antes": antes, "despues": despues, "nota": nota, "confirmado": ok, "km_ruta": round(r["total_km"]), "coords": coords})
        print(f"{ruta} {a} → {b}: {round(r['total_km'])} km ({len(coords)} puntos)")
    dest = routing.__file__.replace("clients/routing.py", "data/sin_senal.json")
    with open(dest, "w") as f:
        json.dump(out, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
