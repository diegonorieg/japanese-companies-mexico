"""ETL: consolida 日系企業調査.xlsx (25 hojas, una por estado) en una tabla limpia.

Uso:  python src/etl.py
Entrada:  Raw/日系企業調査.xlsx + Raw/altas_manuales.csv (opcional)
Salidas:  Processed/japanese_companies_mx.csv          (tabla completa, uso interno)
          Processed/japanese_companies_mx_public.csv   (sin nombres de directivos ni notas; apta para portafolio)
          Processed/data_quality_report.md
"""
from pathlib import Path
import re
import unicodedata
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "Raw" / "日系企業調査.xlsx"
ALTAS = ROOT / "Raw" / "altas_manuales.csv"   # empresas que no están en el Excel (con su fuente); se agregan al final
OUT = ROOT / "Processed"

# --- 1. Encabezados: cada hoja usa nombres distintos (y con errores de dedo) ---
HEADER_MAP = {
    "japanese name": "parent_jp", "company": "parent_jp",
    "company name": "parent_en", "company's name": "parent_en", "company’s name": "parent_en",
    "companay's name": "parent_en", "name's company": "parent_en", "subsidiaria nombre": "parent_en",
    "president & ceo": "ceo", "ceo & representante": "ceo",
    "mexico branch": "branch", "state": "state_raw",
    "year of establishment": "year_raw", "history in mexico": "history",
    "main products": "products", "main product": "products",
    "addresse": "address", "address": "address",
    "sector": "sector_raw", "sectors": "sector_raw", "sectort": "sector_raw",
    "subsector": "subsector", "subsecotr": "subsector", "sub sector?": "subsector",
    "what kind of sector?": "subsector",
    "hp": "website_parent", "hp (mx)": "website_mx",
    "➀news links": "news_1", "②news links": "news_2", "③news links": "news_3",
}

STATE_NAMES = {  # nombre de hoja -> nombre oficial
    "Mexico": "Estado de México", "Michoacan": "Michoacán", "Queretaro": "Querétaro",
    "San Luis Potosi": "San Luis Potosí", "Yucatan": "Yucatán", "CDMX": "Ciudad de México",
}

# --- 2. Sectores: 60+ variantes -> 14 categorías ---
SECTOR_MAP = {
    "automotive": "Automotriz", "manufacture": "Manufactura", "electronic": "Electrónica",
    "chemicals": "Química", "textile": "Textil", "mining": "Minería y acero",
    "energy": "Energía", "construction": "Construcción e inmobiliario", "real estate": "Construcción e inmobiliario",
    "transports, mailing and storage": "Logística y transporte", "logistic": "Logística y transporte",
    "sales": "Comercio", "agriculture": "Agroalimentos", "food": "Agroalimentos",
    "financial": "Finanzas y seguros", "insurance": "Finanzas y seguros",
    "legal service": "Servicios profesionales", "administrative": "Servicios profesionales",
    "services": "Servicios", "tourism": "Servicios", "media": "Servicios",
    "technology": "Tecnología", "healthcare": "Salud y farmacéutica", "pharmaceutical": "Salud y farmacéutica",
    "educational services": "Educación, asociaciones y gobierno", "association": "Educación, asociaciones y gobierno",
    "official government": "Educación, asociaciones y gobierno",
}

# Errores de dedo conocidos en el Excel original (nombre de filial tal cual -> corrección)
BRANCH_FIXES = {
    "Nissan CIVAV": "Nissan CIVAC",
}

NA_TOKENS = {"", "n.a", "n.a.", "na", "nan", "none", "not available", "no available", "not found",
             "no applied", "x", "ｘ", "?", "-", "do not load hp"}
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]")


def clean_text(v):
    if pd.isna(v):
        return None
    s = unicodedata.normalize("NFKC", str(v)).replace("\t", " ").strip()
    s = re.sub(r"\s+", " ", s)
    return None if s.lower() in NA_TOKENS else s


def parse_year(v):
    s = clean_text(v)
    if not s:
        return pd.NA
    m = re.search(r"(18|19|20)\d{2}", s)
    y = int(m.group()) if m else None
    return y if y and 1850 <= y <= 2026 else pd.NA


def norm_key(s):
    s = (s or "").upper()
    s = re.sub(r"\b(S\.?\s?A\.?|DE|C\.?\s?V\.?|S\.?\s?DE\s?R\.?\s?L\.?|S\.?A\.?P\.?I\.?)\b", " ", s)
    return re.sub(r"[^A-Z0-9]", "", s)


def read_sheet(xl, sheet):
    df = pd.read_excel(xl, sheet, header=0, dtype=object)
    cols = {}
    for c in df.columns:
        key = unicodedata.normalize("NFKC", str(c)).strip().lower()
        tgt = HEADER_MAP.get(key)
        if tgt and tgt not in cols.values():
            cols[c] = tgt
    df = df.rename(columns=cols)[list(cols.values())]
    # Si la columna "Company" trae nombre en inglés (sin kanji) y no hay parent_en, se mueve
    if "parent_en" not in df:
        df["parent_en"] = None
    for c in ["parent_jp", "ceo", "products", "address", "subsector", "history",
              "website_parent", "website_mx", "news_1", "news_2", "news_3"]:
        if c not in df:
            df[c] = None
    df = df.map(clean_text) if hasattr(df, "map") else df.applymap(clean_text)
    # filas reales: tienen filial; se descartan tablas resumen ("TOTAL", "Sector / #")
    df = df[df["branch"].notna() & ~df["branch"].str.upper().isin(["TOTAL", "SECTOR", "#"])]
    latin_parent = df["parent_jp"].notna() & ~df["parent_jp"].fillna("").str.contains(CJK)
    df.loc[latin_parent & df["parent_en"].isna(), "parent_en"] = df.loc[latin_parent, "parent_jp"]
    df.loc[latin_parent, "parent_jp"] = None
    df["state"] = STATE_NAMES.get(sheet, sheet)
    df["source_sheet"] = sheet
    return df


def main():
    xl = pd.ExcelFile(RAW)
    raw = pd.concat([read_sheet(xl, s) for s in xl.sheet_names], ignore_index=True)
    if ALTAS.exists():   # al final, para que los id de las empresas del Excel no cambien
        altas = pd.read_csv(ALTAS, dtype=object).map(clean_text)
        altas["source_sheet"] = "Altas manuales: " + altas.pop("fuente").fillna("sin fuente")
        raw = pd.concat([raw, altas], ignore_index=True)
    n_raw = len(raw)

    df = raw.copy()
    df["branch"] = df["branch"].replace(BRANCH_FIXES)
    df["year"] = df["year_raw"].map(parse_year).astype("Int64")
    df["sector_raw"] = df["sector_raw"].where(~df["sector_raw"].fillna("").str.fullmatch(r"\d+"))
    df["sector"] = df["sector_raw"].str.lower().map(SECTOR_MAP).fillna("Sin clasificar")
    df["has_japanese_parent"] = df["parent_jp"].notna()
    df["decade"] = (df["year"] // 10 * 10).astype("Int64")
    df["period"] = pd.cut(df["year"].astype("float"), [1800, 1989, 1999, 2009, 2014, 2019, 2026],
                          labels=["≤1989", "1990-99", "2000-09", "2010-14", "2015-19", "2020-24"])
    df["key"] = df["branch"].map(norm_key) + "|" + df["state"]
    dups = df.duplicated("key", keep="first")
    df = df[~dups].drop(columns="key").reset_index(drop=True)
    df.insert(0, "id", range(1, len(df) + 1))

    order = ["id", "branch", "parent_jp", "parent_en", "has_japanese_parent", "state", "year", "decade",
             "period", "sector", "sector_raw", "subsector", "products", "address", "history",
             "website_parent", "website_mx", "news_1", "news_2", "news_3", "ceo", "year_raw", "source_sheet"]
    df = df[order]
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT / "japanese_companies_mx.csv", index=False, encoding="utf-8-sig")
    public = df.drop(columns=["ceo", "history", "news_1", "news_2", "news_3", "year_raw", "address"])
    public.to_csv(OUT / "japanese_companies_mx_public.csv", index=False, encoding="utf-8-sig")

    # --- reporte de calidad ---
    q = []
    q.append("# Reporte de calidad de datos — 日系企業調査\n")
    q.append(f"- Hojas (estados): {len(xl.sheet_names)}")
    q.append(f"- Filas leídas: {n_raw} · duplicados eliminados (misma filial y estado): {int(dups.sum())} · **empresas finales: {len(df)}**")
    q.append(f"- Con año válido: {df['year'].notna().sum()} ({df['year'].notna().mean():.0%}) · rango {df['year'].min()}–{df['year'].max()}")
    q.append(f"- Con matriz identificada en japonés: {df['has_japanese_parent'].sum()} ({df['has_japanese_parent'].mean():.0%})")
    q.append(f"- Sector 'Sin clasificar': {(df['sector']=='Sin clasificar').sum()}")
    q.append("\n## % de valores faltantes por columna\n")
    miss = df.drop(columns=["id"]).isna().mean().sort_values(ascending=False)
    q.append("| Columna | % faltante |\n|---|---|")
    q += [f"| {c} | {v:.0%} |" for c, v in miss.items()]
    q.append("\n## Valores de año no válidos (muestra)\n")
    bad = df[df["year"].isna() & df["year_raw"].notna()]["year_raw"].value_counts().head(10)
    q += [f"- `{k}` × {v}" for k, v in bad.items()] or ["- ninguno"]
    q.append("\n## Variantes de sector homologadas\n")
    q.append("| Original | Categoría |\n|---|---|")
    for o, c in df.groupby("sector_raw")["sector"].first().items():
        q.append(f"| {o} | {c} |")
    (OUT / "data_quality_report.md").write_text("\n".join(q), encoding="utf-8")
    print(f"OK: {len(df)} empresas · {OUT}")


if __name__ == "__main__":
    main()
