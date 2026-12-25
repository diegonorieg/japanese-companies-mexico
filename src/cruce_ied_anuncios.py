"""Cruce por estado: inversión ANUNCIADA (Cluster Industrial, autopartes+OEM, ene–sep 2026)
vs IED REALIZADA (Secretaría de Economía, SCIAN 336 equipo de transporte, acumulado al último trimestre).
Salida: Processed/cruce_anuncios_vs_ied_estado.csv"""
from pathlib import Path
import unicodedata
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
n = lambda s: unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper().split(" DE ZARAGOZA")[0] \
    .replace(" DE OCAMPO", "").replace(" DE IGNACIO DE LA LLAVE", "").replace("MEXICO", "MEXICO").strip()

def main():
    ea = pd.read_csv(ROOT / "Processed/ied_se/ied_estado_actividad.csv")
    ep = pd.read_csv(ROOT / "Processed/ied_se/ied_estado_pais.csv")
    anio = ea.anio.max(); q = ea[ea.anio == anio].trimestre.max()
    se336 = ea[(ea.scian == "336") & (ea.anio == anio) & (ea.trimestre == q)].groupby("estado").ied_acum.sum()
    setot = ea[(ea.actividad == "Total") & (ea.anio == anio) & (ea.trimestre == q)].groupby("estado").ied_acum.sum()
    sejp = ep[(ep.pais == "Japón") & (ep.anio == anio) & (ep.trimestre == q)].groupby("estado").ied_acum.sum()
    se = pd.DataFrame({"ied_total_mdd": setot, "ied_336_mdd": se336, "ied_japon_mdd": sejp})
    se.index = se.index.map(n)
    ci = pd.read_csv(ROOT / "Processed/cluster_industrial/inversion_estado_ene_sep2026.csv")
    ci = ci[ci.tabla == "autopartes_oem"].set_index(ci[ci.tabla == "autopartes_oem"].estado.map(n))
    ci = ci[["estado", "monto_mdd", "proyectos", "proyectos_ev"]].rename(columns={"monto_mdd": "anunciado_mdd"})
    x = ci.join(se, how="outer")
    x["estado"] = x["estado"].fillna(pd.Series(x.index, index=x.index).str.title())
    x["periodo_ied"] = f"{anio}-{q}T acumulado"
    x["periodo_anuncios"] = "2026 ene-sep"
    x["ratio_anunciado_vs_ied336"] = (x.anunciado_mdd / x.ied_336_mdd).where(x.ied_336_mdd > 0)
    x = x.sort_values("anunciado_mdd", ascending=False)
    x.reset_index(drop=True).to_csv(ROOT / "Processed/cruce_anuncios_vs_ied_estado.csv", index=False, encoding="utf-8-sig")
    print(x[["estado", "anunciado_mdd", "proyectos", "ied_336_mdd", "ied_japon_mdd", "ied_total_mdd"]].head(14).round(0).to_string(index=False))

if __name__ == "__main__":
    main()
