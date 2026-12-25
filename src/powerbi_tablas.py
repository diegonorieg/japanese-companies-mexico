"""Fase 3: tablas puente para el dashboard de Power BI.

Uso:  python src/powerbi_tablas.py
Salidas (Dashboards/PowerBI/):
  dim_planta_armadora.csv     plantas de las armadoras japonesas (coordenadas aproximadas, fuentes públicas)
  dim_estado.csv              32 estados con región, centroide y conteos de empresas
  puente_planta_proveedores.csv  proveedores japoneses automotrices a ≤50 km de cada planta
  resumen_marca.csv           por marca: plantas, estados y proveedores cercanos
  puntos_mapa.csv             empresas + plantas en una sola tabla para el visual de Azure Maps
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Dashboards" / "PowerBI"
RADIO_KM = 50

PLANTAS = [  # marca, planta, municipio, estado, lat, lon, inicio, nota
    ("Nissan", "Aguascalientes A1", "Aguascalientes", "Aguascalientes", 21.817, -102.283, 1992, ""),
    ("Nissan", "Aguascalientes A2", "Aguascalientes", "Aguascalientes", 21.756, -102.262, 2013, ""),
    ("Nissan", "COMPAS (con Mercedes-Benz)", "Aguascalientes", "Aguascalientes", 21.737, -102.290, 2017, "Joint venture; verificar estatus"),
    ("Nissan", "CIVAC", "Jiutepec", "Morelos", 18.888, -99.168, 1966, "Cierre anunciado en 2025; verificar estatus"),
    ("Toyota", "TMMBC", "Tecate", "Baja California", 32.551, -116.585, 2004, "Pickups Tacoma"),
    ("Toyota", "TMMGT", "Apaseo el Grande", "Guanajuato", 20.553, -100.687, 2019, "Pickups Tacoma"),
    ("Honda", "Celaya", "Celaya", "Guanajuato", 20.523, -100.878, 2014, ""),
    ("Honda", "El Salto", "El Salto", "Jalisco", 20.519, -103.181, 1995, "Motocicletas y partes; verificar líneas de autos"),
    ("Mazda", "Salamanca (MMVO)", "Salamanca", "Guanajuato", 20.572, -101.197, 2014, ""),
]
REGION = {
    "Aguascalientes": "Bajío", "Guanajuato": "Bajío", "Querétaro": "Bajío", "San Luis Potosí": "Bajío",
    "Jalisco": "Bajío", "Zacatecas": "Bajío", "Michoacán": "Bajío",
    "Baja California": "Norte", "Sonora": "Norte", "Chihuahua": "Norte", "Coahuila": "Norte",
    "Nuevo León": "Norte", "Tamaulipas": "Norte", "Sinaloa": "Norte",
    "Ciudad de México": "Centro", "Estado de México": "Centro", "Hidalgo": "Centro", "Morelos": "Centro",
    "Puebla": "Centro", "Tlaxcala": "Centro",
    "Veracruz": "Sur-Sureste", "Tabasco": "Sur-Sureste", "Yucatán": "Sur-Sureste",
    "Quintana Roo": "Sur-Sureste", "Guerrero": "Sur-Sureste",
    "Baja California Sur": "Norte", "Durango": "Norte", "Nayarit": "Bajío", "Colima": "Bajío",
    "Campeche": "Sur-Sureste", "Chiapas": "Sur-Sureste", "Oaxaca": "Sur-Sureste",
}
GEONAMES_STATE = {"Ciudad de México": "Distrito Federal", "Estado de México": "México", "Coahuila": "Coahuila de Zaragoza",
                  "Michoacán": "Michoacán de Ocampo", "Veracruz": "Veracruz de Ignacio de la Llave"}


def km(lat1, lon1, lat2, lon2):
    p = np.radians
    a = np.sin(p(lat2 - lat1) / 2) ** 2 + np.cos(p(lat1)) * np.cos(p(lat2)) * np.sin(p(lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    emp = pd.read_csv(ROOT / "Processed" / "japanese_companies_mx_public_geo.csv", dtype={"postal_code": str, "year": "Int64"})
    plantas = pd.DataFrame(PLANTAS, columns=["marca", "planta", "municipio", "estado", "lat", "lon", "inicio", "nota"])
    plantas.insert(0, "planta_id", range(1, len(plantas) + 1))
    plantas.to_csv(OUT / "dim_planta_armadora.csv", index=False, encoding="utf-8-sig")

    est = emp.groupby("state").agg(empresas=("id", "count"),
                                   automotrices=("sector", lambda s: (s == "Automotriz").sum()),
                                   lat=("lat", "median"), lon=("lon", "median")).reset_index()
    est = est.rename(columns={"state": "estado"})
    # los 32 estados (la IED de SE cubre todo el país); centroide de GeoNames donde no hay empresas
    geo = pd.read_csv(ROOT / "Raw" / "geonames_mx_postal_codes.csv").groupby("state")[["latitude", "longitude"]].mean()
    todos = pd.DataFrame({"estado": sorted(REGION)})
    est = todos.merge(est, on="estado", how="left")
    g = est["estado"].map(lambda e: GEONAMES_STATE.get(e, e))
    est["lat"] = est["lat"].fillna(g.map(geo["latitude"]))
    est["lon"] = est["lon"].fillna(g.map(geo["longitude"]))
    est[["empresas", "automotrices"]] = est[["empresas", "automotrices"]].fillna(0).astype(int)
    est["region"] = est["estado"].map(REGION).fillna("Otra")
    est["plantas_armadoras"] = est["estado"].map(plantas["estado"].value_counts()).fillna(0).astype(int)
    est.to_csv(OUT / "dim_estado.csv", index=False, encoding="utf-8-sig")

    auto = emp[(emp["sector"] == "Automotriz") & (emp["geo_precision"] != "estado")]
    rows = []
    for p in plantas.itertuples():
        d = km(p.lat, p.lon, auto["lat"].values, auto["lon"].values)
        for (_, e), dist in zip(auto.iterrows(), d):
            if dist <= RADIO_KM:
                rows.append({"planta_id": p.planta_id, "marca": p.marca, "planta": p.planta,
                             "empresa_id": e["id"], "empresa": e["branch"], "matriz": e["parent_jp"],
                             "anio_llegada": e["year"], "distancia_km": round(float(dist), 1)})
    puente = pd.DataFrame(rows)
    puente.to_csv(OUT / "puente_planta_proveedores.csv", index=False, encoding="utf-8-sig")

    # Capa única para el visual de Azure Maps: empresas + plantas (Azure Maps usa una sola fuente)
    e = emp[emp["geo_precision"] != "estado"]
    pts = pd.concat([
        pd.DataFrame({"punto_id": "E" + e["id"].astype(str), "tipo": "Empresa japonesa", "nombre": e["branch"],
                      "matriz": e["parent_jp"].fillna(e["parent_en"]), "sector": e["sector"], "estado": e["state"],
                      "anio": e["year"], "lat": e["lat"], "lon": e["lon"], "tamano": 1}),
        pd.DataFrame({"punto_id": "P" + plantas["planta_id"].astype(str), "tipo": "Planta armadora",
                      "nombre": plantas["marca"] + " " + plantas["planta"], "matriz": plantas["marca"],
                      "sector": "Planta armadora", "estado": plantas["estado"], "anio": plantas["inicio"].astype("Int64"),
                      "lat": plantas["lat"], "lon": plantas["lon"], "tamano": 8}),
    ])
    pts.to_csv(OUT / "puntos_mapa.csv", index=False, encoding="utf-8-sig")

    res = (plantas.groupby("marca").agg(plantas=("planta", "count"),
                                         estados=("estado", lambda s: ", ".join(sorted(set(s))))).reset_index())
    prov = puente.groupby("marca")["empresa_id"].nunique().rename(f"proveedores_{RADIO_KM}km")
    res = res.merge(prov, on="marca", how="left").fillna({f"proveedores_{RADIO_KM}km": 0})
    res.to_csv(OUT / "resumen_marca.csv", index=False, encoding="utf-8-sig")
    print(res.to_string(index=False))
    print(puente.groupby("planta").size().sort_values(ascending=False).to_string())


if __name__ == "__main__":
    main()
