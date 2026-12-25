"""Mapa interactivo de empresas japonesas en México (folium / Leaflet).

Uso:  python src/mapa.py            (versión de trabajo, en español, con enlaces a sitios web)
      python src/mapa.py --public   (versión para portafolio: en inglés y sin enlaces)
Entrada: Processed/japanese_companies_mx_public_geo.csv  (versión pública, sin directivos)
Salida:  Dashboards/mapa_empresas_japonesas.html  (ábrelo con doble clic en el navegador)
"""
from pathlib import Path
import sys
import html
import pandas as pd
import folium
from folium.plugins import MarkerCluster, HeatMap, Fullscreen

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Processed" / "japanese_companies_mx_public_geo.csv"
PUBLIC = "--public" in sys.argv
OUT = ROOT / "Dashboards" / ("japanese_companies_map_public.html" if PUBLIC else "mapa_empresas_japonesas.html")
EN = {"Automotriz": "Automotive", "Manufactura": "Manufacturing", "Electrónica y tecnología": "Electronics & technology",
      "Logística y comercio": "Logistics & trade", "Agroalimentos": "Agrifood", "Servicios y otros": "Services & other",
      "Electrónica": "Electronics", "Tecnología": "Technology", "Logística y transporte": "Logistics & transport",
      "Comercio": "Trade", "Ciudad de México": "Mexico City", "Estado de México": "State of Mexico",
      "Construcción": "Construction", "Servicios financieros": "Financial services", "Servicios profesionales": "Professional services",
      "Turismo y hotelería": "Tourism & hospitality", "Energía": "Energy", "Química y farmacéutica": "Chemicals & pharma",
      "Medios y educación": "Media & education", "Gobierno y asociaciones": "Government & associations",
      "Salud": "Health", "Sin clasificar": "Unclassified", "Otros": "Other", "Servicios": "Services",
      "Finanzas y seguros": "Finance & insurance", "Salud y farmacéutica": "Health & pharma",
      "Construcción e inmobiliario": "Construction & real estate", "Química": "Chemicals", "Minería y acero": "Mining & steel",
      "Educación, asociaciones y gobierno": "Education, associations & government", "Textil": "Textiles"}
t = (lambda x: EN.get(x, x)) if PUBLIC else (lambda x: x)

GROUPS = {  # sector -> (grupo en el mapa, color)
    "Automotriz": ("Automotriz", "#c8102e"),
    "Manufactura": ("Manufactura", "#1f4e79"),
    "Electrónica": ("Electrónica y tecnología", "#7b3fa0"),
    "Tecnología": ("Electrónica y tecnología", "#7b3fa0"),
    "Logística y transporte": ("Logística y comercio", "#e07b00"),
    "Comercio": ("Logística y comercio", "#e07b00"),
    "Agroalimentos": ("Agroalimentos", "#2e8b57"),
}
OTHER = ("Servicios y otros", "#6c757d")
PREC_LABEL = {"cp": "código postal", "cp_aprox": "código postal aproximado", "municipio": "municipio"}


def popup(r):
    e = lambda v: html.escape(str(v)) if pd.notna(v) else "—"
    parent = " · ".join(x for x in [r.parent_jp, r.parent_en] if pd.notna(x)) or "—"
    web = getattr(r, "website_mx", None) if pd.notna(getattr(r, "website_mx", None)) else getattr(r, "website_parent", None)
    link = "" if PUBLIC else (f'<br><a href="{html.escape(web)}" target="_blank">Sitio web</a>'
                              if pd.notna(web) and str(web).startswith("http") else "")
    year = int(r.year) if pd.notna(r.year) else "—"
    if PUBLIC:
        prec = {"cp": "postal code", "cp_aprox": "approximate postal code", "municipio": "municipality"}[r.geo_precision]
        return folium.Popup(
            f"<b>{e(r.branch)}</b><br><span style='color:#555'>Parent: {e(parent)}</span><br>"
            f"{e(t(r.sector))}{' · ' + e(r.subsector) if pd.notna(r.subsector) else ''}<br>"
            f"Arrival: {year} · {e(t(r.state))}<br>"
            f"<span style='font-size:11px;color:#888'>Located by {prec}</span>", max_width=320)
    return folium.Popup(
        f"<b>{e(r.branch)}</b><br><span style='color:#555'>Matriz: {e(parent)}</span><br>"
        f"{e(r.sector)}{' · ' + e(r.subsector) if pd.notna(r.subsector) else ''}<br>"
        f"Llegada: {year} · {e(r.state)}<br>"
        f"<span style='font-size:11px;color:#888'>Ubicación por {PREC_LABEL[r.geo_precision]}</span>{link}",
        max_width=320)


def main():
    df = pd.read_csv(SRC, dtype={"postal_code": str})
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    pts = df[df["geo_precision"] != "estado"].copy()
    pts[["group", "color"]] = pts["sector"].map(lambda s: GROUPS.get(s, OTHER)).apply(pd.Series)

    # Fondo: Esri (funciona al abrir el HTML como archivo local; OpenStreetMap lo bloquea por su política de uso)
    m = folium.Map(location=[22.5, -101.5], zoom_start=5, tiles=None, control_scale=True)
    esri = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
    folium.TileLayer(esri.format("Canvas/World_Light_Gray_Base"), name=("Light gray (Esri)" if PUBLIC else "Gris claro (Esri)"),
                     attr="Tiles &copy; Esri &mdash; Esri, HERE, Garmin, OpenStreetMap contributors", max_zoom=16).add_to(m)
    folium.TileLayer(esri.format("World_Street_Map"), name=("Streets (Esri)" if PUBLIC else "Calles (Esri)"),
                     attr="Tiles &copy; Esri &mdash; Esri, HERE, Garmin, OpenStreetMap contributors").add_to(m)
    folium.TileLayer(esri.format("World_Imagery"), name=("Satellite (Esri)" if PUBLIC else "Satélite (Esri)"),
                     attr="Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics").add_to(m)
    Fullscreen().add_to(m)
    order = ["Automotriz", "Manufactura", "Electrónica y tecnología", "Logística y comercio", "Agroalimentos", "Servicios y otros"]
    for g in order:
        sub = pts[pts["group"] == g]
        if sub.empty:
            continue
        fg = folium.FeatureGroup(name=f"{t(g)} ({len(sub)})", show=True)
        color = sub["color"].iloc[0]
        icon_fn = f"""function(c){{var n=c.getChildCount(), s=n<10?28:(n<50?36:46);
          return L.divIcon({{html:'<div style="background:{color};opacity:.88;color:white;border:2px solid white;'+
          'border-radius:50%;width:'+s+'px;height:'+s+'px;line-height:'+(s-4)+'px;text-align:center;'+
          'font:600 12px sans-serif;box-shadow:0 1px 4px rgba(0,0,0,.35)">'+n+'</div>',
          className:'', iconSize:L.point(s,s)}});}}"""
        mc = MarkerCluster(options={"maxClusterRadius": 40, "spiderfyOnMaxZoom": True},
                           icon_create_function=icon_fn).add_to(fg)
        for r in sub.itertuples():
            folium.CircleMarker([r.lat, r.lon], radius=6, color="white", weight=1, fill=True,
                                fill_color=r.color, fill_opacity=0.9,
                                tooltip=html.escape(str(r.branch)), popup=popup(r)).add_to(mc)
        fg.add_to(m)
    HeatMap(pts[["lat", "lon"]].values.tolist(), name=("Heat map (density)" if PUBLIC else "Mapa de calor (densidad)"), show=False,
            radius=18, blur=22, min_opacity=0.3).add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)

    n_state = int((df["geo_precision"] == "estado").sum())
    legend = "".join(f'<div><span style="display:inline-block;width:10px;height:10px;border-radius:50%;'
                     f'background:{c};margin-right:6px"></span>{t(g)}</div>'
                     for g, c in dict(list(GROUPS.values()) + [OTHER]).items())
    box = f"""
    <div style="position:fixed;top:12px;left:56px;z-index:9999;background:white;padding:10px 14px;
         border-radius:8px;box-shadow:0 1px 6px rgba(0,0,0,.25);font-family:sans-serif;font-size:12px;max-width:290px">
      <div style="font-size:15px;font-weight:600">Empresas japonesas en México</div>
      <div style="color:#555;margin:2px 0 6px">{len(pts):,} de {len(df):,} ubicadas · clic en un punto para ver detalles</div>
      {legend}
      <div style="color:#888;font-size:10px;margin-top:6px">Fuente: investigación propia (日系企業調査).
      Coordenadas por código postal/municipio con GeoNames (CC BY 4.0); precisión aproximada a nivel colonia.
      {n_state} empresas sin dirección suficiente no aparecen en el mapa.</div>
    </div>"""
    if PUBLIC:
        box = f"""
    <div style="position:fixed;top:12px;left:56px;z-index:9999;background:white;padding:10px 14px;
         border-radius:8px;box-shadow:0 1px 6px rgba(0,0,0,.25);font-family:sans-serif;font-size:12px;max-width:290px">
      <div style="font-size:15px;font-weight:600">Japanese companies in Mexico</div>
      <div style="color:#555;margin:2px 0 6px">{len(pts):,} of {len(df):,} located · click a point for details</div>
      {legend}
      <div style="color:#888;font-size:10px;margin-top:6px">Source: author's own research (日系企業調査) plus companies listed in
      Cluster Industrial B2B's Guanajuato Puerto Interior mapping (2026). Coordinates from postal code/municipality via
      GeoNames (CC BY 4.0); approximate, neighborhood-level precision. {n_state} companies without enough address detail are not shown.</div>
    </div>"""
    m.get_root().html.add_child(folium.Element(box))
    OUT.parent.mkdir(exist_ok=True)
    m.save(OUT)
    print(f"OK: {OUT} · {len(pts)} puntos")


if __name__ == "__main__":
    main()
