"""สร้างแผนที่ HTML แสดงจำนวนผู้สมัครตามจังหวัดและตำบล พร้อมตัวกรองตามคณะ

ใช้งาน:
    python make_applicant_map.py
    python make_applicant_map.py --geojson provinces.geojson --geo-key pro_th

- ถ้าระบุ --geojson (ขอบเขตจังหวัดไทย) จะมีชั้นระบายสีพื้นที่ตามจังหวัด
- ชั้นวงกลมตามตำบลใช้พิกัดในไฟล์ CSV ได้เลย ไม่ต้องใช้ GeoJSON
- ตัวเลือกคณะที่มุมขวาบนสลับแผนที่ระหว่าง "ทั้งหมด" และแต่ละคณะ
- สีใช้สเกลเดียวกันทุกคณะ จึงเทียบความเข้มระหว่างคณะได้
- HTML ที่ได้มีเฉพาะจำนวนและชื่อพื้นที่ ไม่มีชื่อ เลขบัตร หรือเบอร์โทรของผู้สมัคร
"""

import argparse
import html
import json
import sys
from pathlib import Path

import branca.colormap as cm
import folium
import pandas as pd

DEFAULT_CSV = Path(__file__).with_name("applicants.csv")
DEFAULT_OUT = Path(__file__).with_name("applicant_map.html")
THAILAND_CENTER = [13.5, 100.8]
ALL_LABEL = "ทั้งหมด"
FACULTY_COL = "คณะ/หลักสูตร"


def parse_args():
    parser = argparse.ArgumentParser(description="แผนที่ผู้สมัครตามพื้นที่")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="ไฟล์ CSV รายชื่อผู้สมัคร")
    parser.add_argument("--geojson", type=Path, default=None, help="GeoJSON ขอบเขตจังหวัดไทย (ไม่บังคับ)")
    parser.add_argument("--geo-key", default="pro_th", help="ชื่อ property ที่เก็บชื่อจังหวัดใน GeoJSON")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="ไฟล์ HTML ที่จะสร้าง")
    parser.add_argument("--tiles", choices=["none", "osm"], default="none",
                        help="พื้นหลังแผนที่: none = สีพื้นเรียบ (ไม่ต้องโหลดจากเซิร์ฟเวอร์ภายนอก), osm = OpenStreetMap")
    return parser.parse_args()


def load_applicants(csv_path):
    df = pd.read_csv(csv_path, encoding="utf-8-sig", dtype=str)
    df.columns = [c.strip() for c in df.columns]
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df["ตำบล"] = df["ตำบล"].fillna("").str.strip()
    df["คณะ"] = df[FACULTY_COL].str.split(" หลักสูตร").str[0].str.strip()
    return df


def scope_names(df):
    return [ALL_LABEL] + sorted(df["คณะ"].unique())


def subset(df, scope):
    return df if scope == ALL_LABEL else df[df["คณะ"] == scope]


def province_counts(df):
    return {name: int(n) for name, n in df.groupby("จังหวัด").size().items()}


def tambon_counts(df):
    located = df.dropna(subset=["latitude", "longitude"])
    counts = (
        located.groupby(["จังหวัด", "อำเภอ", "ตำบล", "latitude", "longitude"])
        .size()
        .rename("count")
        .reset_index()
    )
    return counts.rename(columns={"จังหวัด": "province", "อำเภอ": "amphoe", "ตำบล": "tambon",
                                  "latitude": "lat", "longitude": "lon"})


def build_colormap(df):
    # ใช้สเกลเดียวกันทุกคณะ โดยอิงค่าสูงสุดของทั้งหมด
    top_province = max(province_counts(df).values())
    top_tambon = int(tambon_counts(df)["count"].max())
    return cm.LinearColormap(
        ["#ffffb2", "#fecc5c", "#fd8d3c", "#f03b20", "#bd0026"],
        vmin=1,
        vmax=max(top_province, top_tambon, 2),
        caption="จำนวนผู้สมัคร (คน)",
    )


def build_province_layer(geo, counts, colormap):
    features = []
    for feat in geo["features"]:
        props = feat["properties"]
        features.append({
            "type": "Feature",
            "properties": {
                "pro_th": props["pro_th"],
                "count": counts.get(props["pro_th"], 0),
                "lat": props["lat"],
                "lon": props["lon"],
            },
            "geometry": feat["geometry"],
        })

    def style(feature):
        n = feature["properties"]["count"]
        return {
            "fillColor": colormap(n) if n else "#f2f2f2",
            "color": "#666666",
            "weight": 0.5,
            "fillOpacity": 0.75 if n else 0.2,
        }

    layer = folium.FeatureGroup()
    folium.GeoJson(
        {"type": "FeatureCollection", "features": features},
        style_function=style,
        tooltip=folium.GeoJsonTooltip(
            fields=["pro_th", "count"],
            aliases=["จังหวัด", "ผู้สมัคร (คน)"],
        ),
    ).add_to(layer)

    for feat in features:
        props = feat["properties"]
        if not props["count"]:
            continue
        label = (
            '<div style="font-family:sans-serif;font-size:12px;font-weight:bold;color:#222;'
            "text-align:center;white-space:nowrap;text-shadow:1px 1px 0 #fff,-1px -1px 0 #fff,"
            '1px -1px 0 #fff,-1px 1px 0 #fff">'
            f"{html.escape(props['pro_th'])}</div>"
        )
        folium.Marker(
            location=[props["lat"], props["lon"]],
            icon=folium.DivIcon(icon_size=(160, 20), icon_anchor=(80, 10), html=label),
            interactive=False,
        ).add_to(layer)
    return layer


def build_tambon_layer(counts, colormap):
    layer = folium.FeatureGroup()
    for row in counts.itertuples(index=False):
        count = int(row.count)
        popup = (
            f"<b>ตำบล{html.escape(row.tambon)}</b><br>"
            f"อำเภอ{html.escape(row.amphoe)} จังหวัด{html.escape(row.province)}<br>"
            f"<b>จำนวนผู้สมัคร: {count} คน</b>"
        )
        folium.CircleMarker(
            location=[row.lat, row.lon],
            radius=4 + count * 2.5,
            color="#333333",
            weight=0.8,
            fill=True,
            fill_color=colormap(count),
            fill_opacity=0.9,
            popup=folium.Popup(popup, max_width=260),
            tooltip=f"{html.escape(row.tambon)} ({count} คน)",
        ).add_to(layer)
    return layer


def add_filter(fmap, df, geo, colormap):
    """สร้างกลุ่มแผนที่แยกตามคณะ และตัวเลือกคณะที่สลับกลุ่มที่แสดง"""
    scopes = scope_names(df)
    groups = {}
    summary = {}

    for scope in scopes:
        sub = subset(df, scope)
        group = folium.FeatureGroup(name=scope, show=False)
        if geo is not None:
            build_province_layer(geo, province_counts(sub), colormap).add_to(group)
            # ชั้นชื่อจังหวัดอยู่ในกลุ่มเดียวกัน จึงสลับตามคณะไปด้วย
        build_tambon_layer(tambon_counts(sub), colormap).add_to(group)
        group.add_to(fmap)
        groups[scope] = group.get_name()
        summary[scope] = {"total": len(sub), "provinces": int(sub["จังหวัด"].nunique())}

    options = "".join(
        f'<option value="{html.escape(s)}">{html.escape(s)}</option>' for s in scopes
    )
    panel = (
        '<div style="position:fixed;top:12px;right:12px;z-index:9999;'
        'background:rgba(255,255,255,0.92);padding:8px 12px;border-radius:6px;'
        'font-family:sans-serif;box-shadow:0 1px 4px rgba(0,0,0,0.3)">'
        '<label for="scope-select"><b>คณะ:</b></label> '
        f'<select id="scope-select" style="font-size:14px;padding:2px">{options}</select>'
        "</div>"
        '<div style="position:fixed;top:12px;left:56px;z-index:9999;'
        'background:rgba(255,255,255,0.92);padding:8px 14px;border-radius:6px;'
        'font-family:sans-serif;box-shadow:0 1px 4px rgba(0,0,0,0.3)">'
        "<b>แผนที่ผู้สมัครมหาวิทยาลัยการกีฬาแห่งชาติ วิทยาเขตสุโขทัย</b><br>"
        '<span id="scope-summary"></span>'
        "</div>"
    )
    fmap.get_root().html.add_child(folium.Element(panel))

    script = f"""
window.addEventListener("load", function () {{
    var map = {fmap.get_name()};
    var groups = {json.dumps(groups, ensure_ascii=False)};
    var summary = {json.dumps(summary, ensure_ascii=False)};
    var select = document.getElementById("scope-select");
    var label = document.getElementById("scope-summary");

    function show(scope) {{
        Object.keys(groups).forEach(function (k) {{
            map.removeLayer(window[groups[k]]);
        }});
        map.addLayer(window[groups[scope]]);
        var s = summary[scope];
        label.textContent = scope + ": ผู้สมัคร " + s.total + " คน จาก " + s.provinces + " จังหวัด";
    }}

    select.addEventListener("change", function () {{ show(this.value); }});
    show(select.value);
}});
"""
    fmap.get_root().script.add_child(folium.Element(script))
    colormap.add_to(fmap)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    df = load_applicants(args.csv)

    geo = None
    if args.geojson:
        with open(args.geojson, encoding="utf-8") as f:
            geo = json.load(f)
    else:
        print("ไม่ได้ระบุ --geojson จึงข้ามชั้นระบายสีจังหวัด")

    fmap = folium.Map(
        location=THAILAND_CENTER,
        zoom_start=6,
        tiles="OpenStreetMap" if args.tiles == "osm" else None,
        # สีพื้นเรียบ: แผนที่ไม่ต้องโหลดภาพจากเซิร์ฟเวอร์ภายนอก จึงไม่มีข้อความ access blocked
        control_scale=True,
    )
    if args.tiles == "none":
        fmap.get_root().header.add_child(folium.Element(
            "<style>.leaflet-container{background:#f4f6f8}</style>"))
    colormap = build_colormap(df)
    add_filter(fmap, df, geo, colormap)
    fmap.save(str(args.out))

    missing = int(df["latitude"].isna().sum())
    print(f"บันทึกแผนที่แล้ว: {args.out}")
    print(f"ผู้สมัคร {len(df)} คน, จังหวัด {df['จังหวัด'].nunique()} แห่ง, พิกัดไม่ครบ {missing} คน")
    for scope in scope_names(df):
        sub = subset(df, scope)
        print(f"  {scope}: {len(sub)} คน, {sub['จังหวัด'].nunique()} จังหวัด")


if __name__ == "__main__":
    main()
