"""Fase 4.5: tablas de inversión para Power BI (página "Investment").

Uso:  python src/powerbi_ied.py   (después de ied_se.py y cluster_industrial.py)
Salidas (Dashboards/PowerBI/):
  fact_ied_estado_sector.csv   IED oficial (SE) por estado y trimestre: total y equipo de transporte (336, 3361, 3363)
  fact_ied_estado_pais.csv     IED oficial (SE) por estado, país de origen y trimestre (solo países)
  fact_ied_pais.csv            IED oficial nacional por país (exacta: la suma por estado omite cifras confidenciales)
  fact_inversion_anunciada.csv proyectos anunciados (Cluster Industrial), con fecha de fin de trimestre
  fact_anunciado_estado.csv    anuncios ene–sep 2026 por estado (autopartes+OEM y parques)
Montos en millones de dólares corrientes. ied_mdd = flujo del trimestre (no acumulado).
"""
from pathlib import Path
import unicodedata
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SE = ROOT / "Processed" / "ied_se"
CI = ROOT / "Processed" / "cluster_industrial"
OUT = ROOT / "Dashboards" / "PowerBI"
DESDE = 2015

ESTADO_SE = {"Coahuila de Zaragoza": "Coahuila", "Michoacán de Ocampo": "Michoacán",
             "Veracruz de Ignacio de la Llave": "Veracruz"}
PAIS_GRUPO = {"Estados Unidos de América": "United States", "Estados Unidos": "United States", "USA": "United States",
              "Japón": "Japan", "Alemania": "Germany", "Corea, República de": "South Korea", "Corea del Sur": "South Korea",
              "China, República Popular de": "China", "China": "China", "Canadá": "Canada", "España": "Spain",
              "España (País Vasco)": "Spain", "Taiwán": "Taiwan", "México": "Mexico"}
SECTORES = {"Total": "Total", "336": "Transport equipment (336)", "3361": "Autos & trucks (3361)",
            "3363": "Auto parts (3363)"}


def fold(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper().strip()


def estado(s):
    s = ESTADO_SE.get(s, s)
    dim = pd.read_csv(OUT / "dim_estado.csv").estado
    m = {fold(e): e for e in dim}
    return m.get(fold(s), s)


def main():
    dim_estados = set(pd.read_csv(OUT / "dim_estado.csv").estado)
    cache = {}
    est = lambda s: cache.setdefault(s, estado(s))

    ea = pd.read_csv(SE / "ied_estado_actividad.csv")
    ea = ea[(ea.anio >= DESDE) & ea.scian.fillna("Total").isin(SECTORES) & (ea.estado != "Total")]
    ea = ea[(ea.scian.notna()) | (ea.actividad == "Total")]
    ea["sector"] = ea.scian.fillna("Total").map(SECTORES)
    f1 = ea.assign(estado=ea.estado.map(est))[["estado", "sector", "anio", "trimestre", "fecha", "ied_trim", "ied_acum", "confidencial"]] \
        .rename(columns={"ied_trim": "ied_mdd", "ied_acum": "ied_acum_anio_mdd"})

    ep = pd.read_csv(SE / "ied_estado_pais.csv")
    ep = ep[(ep.anio >= DESDE) & (ep.estado != "Total") & (ep.pais != "Total")]
    f2 = ep.assign(estado=ep.estado.map(est), pais_grupo=ep.pais.map(PAIS_GRUPO).fillna("Other"))
    f2 = f2[["estado", "pais", "pais_grupo", "anio", "trimestre", "fecha", "ied_trim", "confidencial"]].rename(columns={"ied_trim": "ied_mdd"})

    pn = pd.read_csv(SE / "ied_pais.csv")
    pn = pn[(pn.anio >= DESDE) & (pn.pais != "Total")]
    f5 = pn.assign(pais_grupo=pn.pais.map(PAIS_GRUPO).fillna("Other"))[
        ["pais", "pais_grupo", "anio", "trimestre", "fecha", "ied_trim", "confidencial"]].rename(columns={"ied_trim": "ied_mdd"})

    inv = pd.read_csv(CI / "inversion_anunciada.csv")
    per = inv.periodo.str.extract(r"(\d{4})-(\d)T").astype(int)
    inv["fecha"] = pd.PeriodIndex.from_fields(year=per[0], quarter=per[1], freq="Q").to_timestamp(how="end").normalize()
    inv["estado"] = inv.estado.map(est)
    inv["pais_grupo"] = inv.pais_origen.map(PAIS_GRUPO).fillna("Other")
    inv["es_japonesa"] = inv.pais_origen.eq("Japón")
    f3 = inv[["fecha", "periodo", "estado", "municipio", "empresa", "pais_origen", "pais_grupo", "es_japonesa", "sector",
              "tipo_inversion", "status", "monto_mdd", "empleos", "superficie_m2", "electromovilidad_texto",
              "descripcion", "en_base", "fuente"]]

    ae = pd.read_csv(CI / "inversion_estado_ene_sep2026.csv")
    ae = ae[~ae.estado.str.contains("COBERTURA|Cobertura", na=False)]
    ae["estado"] = ae.estado.map(est)
    ae["periodo"] = "2026 ene-sep"
    f4 = ae

    for name, df in [("fact_ied_estado_sector", f1), ("fact_ied_estado_pais", f2),
                     ("fact_inversion_anunciada", f3), ("fact_anunciado_estado", f4), ("fact_ied_pais", f5)]:
        fuera = sorted(set(df.estado.dropna()) - dim_estados) if "estado" in df else []
        if fuera:
            print(f"  ⚠ {name}: estados fuera de dim_estado: {fuera}")
        df.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig")
        print(f"{name:26s} {len(df):>7,} filas")


if __name__ == "__main__":
    main()
