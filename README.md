# Japanese Companies in Mexico × INEGI × FDI

**Where are Japanese companies in Mexico, how deep is the supplier network behind each Japanese automaker, and is Japanese investment actually growing, or only being announced?**

An end-to-end analytics project: a Python ETL over an original 25-state company survey, offline geocoding, an interactive map, and a Power BI model that links company locations with INEGI vehicle production and official FDI statistics from Mexico's Ministry of Economy.

---

## Key findings

| # | Finding |
|---|---|
| 1 | **1,377 Japanese companies across 25 states.** Guanajuato (373) and Mexico City (342) host half of them; **33%** are automotive, and **71%** of those sit in the Bajío corridor (Guanajuato, Querétaro, Aguascalientes, San Luis Potosí, Jalisco). |
| 2 | **The 2010–2014 wave** (387 arrivals) is the largest in the dataset, driven by Mazda Salamanca, Honda Celaya and Nissan's second Aguascalientes plant. |
| 3 | **Supplier depth differs sharply by brand.** Mazda Salamanca has 82 Japanese suppliers within 50 km; Nissan, with the largest output, has 52 across four plants. |
| 4 | **Japanese-brand output is shrinking.** Jan–Nov 2026: 1.07 M vehicles (**−12.3%** YoY), 30.2% of national production. Nissan −23.6%, Honda +11.5%. |
| 5 | **Japanese FDI is falling while Germany and China accelerate.** Japan: USD 4,280 M (2024) → 2,283 M (2025) → 1,310 M in H1 2026 (**−18.9%**). Same period: Germany +65%, China +211%. Almost all Japanese FDI is reinvested earnings, not new projects. |
| 6 | **Announced ≠ realized.** Guanajuato led announced auto investment in Jan–Sep 2026 (USD 539 M) but received only **USD 12 M** of transport-equipment FDI in H1 2026, and Japanese FDI there was a **net outflow (−93 M)**. Baja California, San Luis Potosí and Aguascalientes show the opposite pattern. |

## Dashboard (Power BI)

Four pages, all in English. Screenshots are in [`Dashboards/screenshots/`](Dashboards/screenshots/).

![Investment: announced vs. realized](Dashboards/screenshots/04_investment_announced_vs_realized.png)

<details>
<summary>More pages</summary>

![What they produce](Dashboards/screenshots/02_what_they_produce.png)
![The supplier bridge](Dashboards/screenshots/03_supplier_bridge.png)

</details>

| Page | Question it answers |
|---|---|
| **Where they are** | Map and state/sector breakdown of the 1,377 companies |
| **What they produce** | INEGI monthly production by Japanese brand, YTD vs last year, share of national output |
| **The supplier bridge** | Japanese suppliers within 50 km of each of the 9 Japanese assembly plants |
| **Investment** | Official FDI (Ministry of Economy) vs announced projects, by state and country of origin |

The `.pbix` file is not included because it embeds third-party data (see *Data sources*). The model is fully reproducible from the CSVs in `Dashboards/PowerBI/`.

**Interactive map:** open [`Dashboards/japanese_companies_map_public.html`](Dashboards/japanese_companies_map_public.html) in a browser (1,235 geolocated companies, clustered by sector, with a density heat map).

## Pipeline

```mermaid
flowchart LR
    A[25-state company survey<br/>Excel, original research] --> B[etl.py<br/>clean · dedupe · 16 sectors]
    B --> C[geocode.py<br/>postal code → GeoNames, offline]
    C --> D[mapa.py<br/>folium map]
    C --> E[powerbi_tablas.py<br/>plants · 50 km supplier bridge]
    F[INEGI RAIAVL<br/>monthly production] --> G[(Power BI model)]
    H[Ministry of Economy RNIE<br/>FDI Excel files] --> I[ied_se.py<br/>cumulative → quarterly flows] --> J[powerbi_ied.py]
    E --> G
    J --> G
```

**Technical notes**
- **Offline geocoding.** Online geocoders were not available, so `geocode.py` cascades postal code → postal code in a neighboring state → 4/3-digit postal prefix → municipality → state, using the GeoNames catalog. 90% of companies located at postal-code or municipality level.
- **FDI flows.** The Ministry of Economy publishes *year-to-date cumulative* flows; `ied_se.py` converts them to quarterly flows and flags confidential cells ("C"). State and sector totals reconcile exactly with the national total.
- **DAX.** YTD measures are capped at the last month published by INEGI so partial years compare like-for-like; KPI cards default to the latest year SE has published when no year is selected.
- **Power BI modeling tricks.** Bubble-map and bar colors by category use a disconnected band table plus a measure, which avoids calculated-column circular dependencies.

## Data sources and licenses

| Source | Used for | Redistributed here? |
|---|---|---|
| **日系企業調査**: author's own 25-state survey of Japanese companies in Mexico | Company base | Only a public extract (`Processed/japanese_companies_mx_public*.csv`), **without executive names, addresses, company histories or web links** |
| **INEGI**, Registro Administrativo de la Industria Automotriz de Vehículos Ligeros (RAIAVL) | Monthly production by brand | No (pulled by a separate automated pipeline) |
| **Secretaría de Economía**, Registro Nacional de Inversiones Extranjeras (RNIE), data through 2026-Q2 | Official FDI by state, country and sector | Derived quarterly tables in `Dashboards/PowerBI/fact_ied_*.csv` |
| **GeoNames** postal codes for Mexico ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) | Coordinates | No (download from GeoNames) |
| **Cluster Industrial B2B** (2026): *Reporte de Inversión Automotriz en México 3T 2026*, *Mapeo de Guanajuato Puerto Interior 2026* | Announced investment; 10 companies added to the base | Only state-level aggregates in `Processed/cruce_anuncios_vs_ied_estado.csv`, with attribution |

Code is released under the MIT License. Data files keep the terms of their original sources.

**Privacy.** A private layer of this project crosses the company base with the author's professional network. It lives outside this repository and contains no data published here.

## Repository structure

```
src/
  etl.py                 # 25 Excel sheets → 1 clean table (+ manual additions with source)
  geocode.py             # offline postal-code geocoding cascade
  mapa.py                # folium map (--public: English, no links)
  powerbi_tablas.py      # plants, 50 km supplier bridge, state dimension
  ied_se.py              # Ministry of Economy FDI → tidy quarterly tables
  powerbi_ied.py         # FDI and announcement tables for Power BI
  cruce_ied_anuncios.py  # announced vs realized, by state
Processed/               # public company extract + announced-vs-realized table
Dashboards/
  PowerBI/               # CSVs that feed the Power BI model
  screenshots/           # dashboard pages
  japanese_companies_map_public.html
Notebooks/01_EDA_japanese_companies.ipynb
Notes/figuras/           # EDA charts
```

## Reproduce

```bash
pip install -r requirements.txt
# FDI: download the RNIE "Flujos" Excel files (EF, PO, TI) from the Ministry of Economy into Raw/SE_IED/
python src/ied_se.py
# Company map from the public extract:
python src/mapa.py --public
```
The full company ETL (`etl.py` → `geocode.py`) needs the original survey workbook and the GeoNames catalog, which are not redistributed.

## Stack
Python (pandas, folium, matplotlib, seaborn) · Power BI (Power Query M, DAX, TMDL) · Jupyter

---

**Diego Noriega García** · Business Analytics (EGADE Business School) · Japan–Mexico business and data
