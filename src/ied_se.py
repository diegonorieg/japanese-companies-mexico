"""ETL de IED oficial — Secretaría de Economía (RNIE).

Entrada: Raw/SE_IED/*_Flujos_{EF,PO,TI}_AC_*.xlsx (flujos trimestrales ACUMULADOS en el año, MDD corrientes)
Salida:  Processed/ied_se/*.csv en formato largo, con:
         anio, trimestre, fecha (fin de trimestre), ied_acum (acumulado en el año), ied_trim (flujo del trimestre),
         confidencial (True cuando SE publica "C").
Uso: python src/ied_se.py
Nota: la publicación "3T" de SE solo trae datos revisados hasta el último trimestre cerrado (p. ej. 2026-2T).
"""
from pathlib import Path
import re
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "Raw" / "SE_IED"
OUT = ROOT / "Processed" / "ied_se"
TIPOS = {"Nuevas inversiones", "Reinversión de utilidades", "Cuentas entre compañías"}


def read_block(path, sheet):
    d = pd.read_excel(path, sheet_name=sheet, header=None)
    years = d.iloc[2, 1:].copy()
    years = years.astype(str).str.extract(r"(\d{4})")[0].astype(float).ffill().astype(int)
    qs = d.iloc[3, 1:].astype(float).astype(int)
    body = d.iloc[4:].copy()
    body = body[body.iloc[:, 1:].notna().any(axis=1)]        # quita notas al pie
    labels = body.iloc[:, 0].astype(str).str.strip()
    vals = body.iloc[:, 1:]
    vals.columns = pd.MultiIndex.from_arrays([years.values, qs.values], names=["anio", "trimestre"])
    vals.index = range(len(vals))
    return labels.reset_index(drop=True), vals


def to_long(labels, vals, parent_test, dim_names):
    """parent_test(label) -> True si la fila es nivel padre (p. ej. un estado)."""
    parent, rows = None, []
    for i, lab in labels.items():
        if lab == "Total general":
            p, c = "Total", "Total"
        elif parent_test(lab):
            parent = lab; p, c = lab, "Total"
        else:
            p, c = parent, lab
        rows.append((p, c))
    keys = pd.DataFrame(rows, columns=dim_names)
    long = vals.stack(["anio", "trimestre"], future_stack=True).rename("raw").reset_index()
    long = long.merge(keys, left_on="level_0", right_index=True).drop(columns="level_0")
    long["confidencial"] = long["raw"].astype(str).str.strip().eq("C")
    long["ied_acum"] = pd.to_numeric(long["raw"], errors="coerce")
    long = long.drop(columns="raw")
    long = long.sort_values(dim_names + ["anio", "trimestre"])
    prev = long.groupby(dim_names + ["anio"], dropna=False)["ied_acum"].shift()
    long["ied_trim"] = np.where(long["trimestre"] == 1, long["ied_acum"], long["ied_acum"] - prev)
    long["fecha"] = pd.PeriodIndex.from_fields(year=long["anio"], quarter=long["trimestre"], freq="Q").to_timestamp(how="end").normalize()
    return long[dim_names + ["anio", "trimestre", "fecha", "ied_acum", "ied_trim", "confidencial"]]


def scian_nivel(lab):
    m = re.match(r"^(\d{2,4}(?:-\d{2})?)\s", lab)
    if not m:
        return None
    code = m.group(1)
    return 2 if ("-" in code or len(code) == 2) else len(code)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    f = {k: next(RAW.glob(f"*_Flujos_{k}_AC_*.xlsx")) for k in ("EF", "PO", "TI")}

    l, v = read_block(f["TI"], "Por Entidad Federativa")
    estados = set(l) - {"Total general"}
    l, v = read_block(f["TI"], "Por Origen")
    paises = set(l) - {"Total general"}

    is_estado = lambda s: s in estados
    is_pais = lambda s: s in paises
    is_actividad = lambda s: scian_nivel(s) is not None

    jobs = {
        "tipo": (f["TI"], "Por Tipo de Inversión", lambda s: False, ["total", "tipo"]),
        "estado": (f["TI"], "Por Entidad Federativa", lambda s: False, ["total", "estado"]),
        "pais": (f["TI"], "Por Origen", lambda s: False, ["total", "pais"]),
        "actividad": (f["TI"], "Por Actividad Económica", lambda s: False, ["total", "actividad"]),
        "estado_tipo": (f["EF"], "EF por Tipo de Inversión", is_estado, ["estado", "tipo"]),
        "estado_pais": (f["EF"], "EF por Origen", is_estado, ["estado", "pais"]),
        "estado_actividad": (f["EF"], "EF por Actividad Económica", is_estado, ["estado", "actividad"]),
        "pais_tipo": (f["PO"], "Origen por Tipo de Inversión", is_pais, ["pais", "tipo"]),
        "pais_actividad": (f["PO"], "Origen por Actividad Económ", is_pais, ["pais", "actividad"]),
    }
    for name, (path, sheet, ptest, dims) in jobs.items():
        labels, vals = read_block(path, sheet)
        long = to_long(labels, vals, ptest, dims)
        if dims[0] == "total":
            long = long.drop(columns="total")
        if "actividad" in long.columns:
            long["scian_nivel"] = long["actividad"].map(lambda s: 0 if s == "Total" else scian_nivel(s))
            long["scian"] = long["actividad"].str.extract(r"^(\d{2,4}(?:-\d{2})?)")[0]
            long = long[long["scian_nivel"].isin([0, 2, 3, 4])]
        long = long[(long["ied_acum"].fillna(0) != 0) | long["confidencial"]]   # quita ceros (países sin flujo)
        long.to_csv(OUT / f"ied_{name}.csv", index=False, encoding="utf-8-sig")
        print(f"{name:18s} {len(long):>8,} filas · {long['anio'].min()}–{long['anio'].max()} · último: "
              f"{long.loc[long.anio == long.anio.max(), 'trimestre'].max()}T")


if __name__ == "__main__":
    main()
