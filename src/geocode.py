"""Geocodificación sin internet: dirección -> lat/lon con el catálogo de CP de GeoNames.

Estrategia en cascada (columna `geo_precision`):
  1. "cp"         código postal de 5 dígitos que existe en el catálogo (del estado de la hoja o de otro;
                  si es de otro estado se marca `state_mismatch` para revisar la hoja de origen)
  2. "cp_aprox"   CP que no está en GeoNames: se usa el promedio de los CP con el mismo prefijo (4 o 3 dígitos)
  3. "municipio"  nombre de un municipio del estado encontrado en la dirección o en la historia
  4. "estado"     sin pista: centroide del estado (solo sirve para conteos, no para ubicar en el mapa)

Uso:  python src/geocode.py
Entrada:  Processed/japanese_companies_mx.csv · Raw/geonames_mx_postal_codes.csv (GeoNames, CC BY 4.0)
Salida:   Processed/japanese_companies_mx_geo.csv · Processed/japanese_companies_mx_public_geo.csv
"""
from pathlib import Path
import re
import unicodedata
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "Raw" / "geonames_mx_postal_codes.csv"

# Nombre en nuestro dataset -> nombre en GeoNames
STATE_GEONAMES = {
    "Ciudad de México": "Distrito Federal", "Estado de México": "México",
    "Coahuila": "Coahuila de Zaragoza", "Michoacán": "Michoacán de Ocampo",
    "Veracruz": "Veracruz de Ignacio de la Llave",
}


def fold(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", s)


def load_catalog():
    g = pd.read_csv(GEO, dtype={"zipcode": str})
    g["zipcode"] = g["zipcode"].str.zfill(5)
    cp = g.groupby(["state", "zipcode"], as_index=False)[["latitude", "longitude"]].mean()
    mun = g.groupby(["state", "province"], as_index=False)[["latitude", "longitude"]].mean()
    mun["key"] = mun["province"].map(fold).str.strip()
    st = g.groupby("state", as_index=False)[["latitude", "longitude"]].mean()
    return cp, mun, st


def main():
    df = pd.read_csv(ROOT / "Processed" / "japanese_companies_mx.csv", dtype={"year": "Int64"})
    cp, mun, st = load_catalog()
    cp_idx = {(r.state, r.zipcode): (r.latitude, r.longitude) for r in cp.itertuples()}
    cp_any = {r.zipcode: (r.state, r.latitude, r.longitude) for r in cp.itertuples()}
    pref = {n: cp.assign(p=cp["zipcode"].str[:n]).groupby(["state", "p"])[["latitude", "longitude"]].mean()
            for n in (4, 3)}
    st_idx = {r.state: (r.latitude, r.longitude) for r in st.itertuples()}
    mun_by_state = {s: g.sort_values("key", key=lambda k: -k.str.len()) for s, g in mun.groupby("state")}

    out = []
    for r in df.itertuples():
        gstate = STATE_GEONAMES.get(r.state, r.state)
        addr = str(r.address or "")
        lat = lon = None; prec = None; cp_found = None; mismatch = False
        # 1) CP: primero los que siguen a "C.P.", luego cualquier número de 5 dígitos
        cands = re.findall(r"C\.?\s*P\.?[\s.,:]*(\d{5})", addr, flags=re.I) + re.findall(r"(?<!\d)(\d{5})(?!\d)", addr)
        for c in cands:
            if (gstate, c) in cp_idx:
                (lat, lon), prec, cp_found = cp_idx[(gstate, c)], "cp", c
                break
        if prec is None:
            for c in cands:
                if c in cp_any:
                    st_other, lat, lon = cp_any[c]
                    prec, cp_found, mismatch = "cp", c, st_other != gstate
                    break
        if prec is None:
            for c in cands:
                for n in (4, 3):
                    if (gstate, c[:n]) in pref[n].index:
                        lat, lon = pref[n].loc[(gstate, c[:n])]
                        prec, cp_found = "cp_aprox", c
                        break
                if prec:
                    break
        # 2) municipio (el nombre más largo que aparezca, para no confundir "Juárez" con "Ciudad Juárez")
        if prec is None and gstate in mun_by_state:
            text = " " + fold(addr + " " + str(r.history or "")) + " "
            for m in mun_by_state[gstate].itertuples():
                if len(m.key) >= 4 and f" {m.key} " in text:
                    lat, lon, prec = m.latitude, m.longitude, "municipio"
                    break
        # 3) estado
        if prec is None and gstate in st_idx:
            (lat, lon), prec = st_idx[gstate], "estado"
        out.append((cp_found, lat, lon, prec, mismatch))

    df[["postal_code", "lat", "lon", "geo_precision", "state_mismatch"]] = pd.DataFrame(out, index=df.index)
    df.to_csv(ROOT / "Processed" / "japanese_companies_mx_geo.csv", index=False, encoding="utf-8-sig")
    public = df.drop(columns=["ceo", "history", "news_1", "news_2", "news_3", "year_raw", "address"])
    public.to_csv(ROOT / "Processed" / "japanese_companies_mx_public_geo.csv", index=False, encoding="utf-8-sig")

    summary = df["geo_precision"].value_counts()
    print(summary.to_string())
    ok = len(df) - summary.get("estado", 0)
    print(f"Ubicables (CP, CP aprox. o municipio): {ok} de {len(df)} ({ok/len(df):.0%})")
    print(f"Dirección en otro estado que su hoja: {int(df['state_mismatch'].sum())}")


if __name__ == "__main__":
    main()
