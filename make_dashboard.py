"""สร้าง Dashboard หน้าเดียว (HTML ไฟล์เดียว) สำหรับนำเสนอผู้บริหาร

ประกอบด้วย ตัวเลขหลัก ตัวกรองคณะ ตัวเลือกระดับจังหวัด/อำเภอ กราฟแท่ง และแผนที่สี 3 ระดับ

ใช้งาน:
    python make_dashboard.py
    python make_dashboard.py --csv "path\\ไฟล์.csv" --geojson provinces.geojson --districts districts.geojson

- ฝังเฉพาะจำนวนรวมต่อพื้นที่ ไม่มีชื่อ เลขบัตร หรือเบอร์โทรของผู้สมัคร
- ขอบเขตอำเภอฝังเฉพาะอำเภอในจังหวัดที่มีผู้สมัคร เพื่อไม่ให้ไฟล์ใหญ่เกินไป
- ใช้ Leaflet จาก unpkg และฟอนต์ Sarabun จาก Google Fonts ต้องมีอินเทอร์เน็ตตอนเปิด
"""

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

DEFAULT_CSV = Path(__file__).with_name("applicants.csv")
DEFAULT_PROV_GEO = Path(__file__).with_name("provinces.geojson")
DEFAULT_DIST_GEO = Path(__file__).with_name("districts.geojson")
DEFAULT_OUT = Path(__file__).with_name("dashboard_applicants.html")
ALL_LABEL = "ทั้งหมด"
FACULTY_COL = "คณะ/หลักสูตร"

TEMPLATE = r"""<!doctype html>
<html lang="th">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ผู้สมัครมหาวิทยาลัยการกีฬาแห่งชาติ วิทยาเขตสุโขทัย</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Sarabun:wght@400;600;700&display=swap">
<style>
  :root { --bg:#f3f5f8; --card:#ffffff; --ink:#1f2937; --muted:#6b7280; --accent:#1d4ed8; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--ink); font-family:"Sarabun","Tahoma",sans-serif; }
  header { padding:20px 24px 4px; }
  h1 { font-size:24px; margin:0; }
  .sub { color:var(--muted); margin:4px 0 0; font-size:15px; }
  .filters { display:flex; gap:8px; flex-wrap:wrap; padding:14px 24px 6px; }
  .filters button { border:1px solid #cbd5e1; background:#fff; color:var(--ink); padding:7px 16px;
    border-radius:999px; cursor:pointer; font:inherit; font-size:15px; }
  .filters button.active { background:var(--accent); border-color:var(--accent); color:#fff; font-weight:600; }
  .levels { padding-top:2px; }
  .kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; padding:10px 24px; }
  .kpi { background:var(--card); border-radius:10px; padding:14px 16px; box-shadow:0 1px 3px rgba(0,0,0,.08); }
  .kpi .label { color:var(--muted); font-size:14px; }
  .kpi .value { font-size:30px; font-weight:700; margin-top:2px; }
  .kpi .value.small { font-size:20px; }
  .kpi .note { color:var(--muted); font-size:13px; }
  .grid { display:grid; grid-template-columns:1.6fr 1fr; gap:16px; padding:8px 24px 16px; }
  .card { background:var(--card); border-radius:10px; padding:14px 16px; box-shadow:0 1px 3px rgba(0,0,0,.08); }
  .card h2 { font-size:17px; margin:0 0 10px; }
  #map { height:560px; border-radius:8px; background:#e6ecf2; }
  .legend { display:flex; gap:16px; flex-wrap:wrap; font-size:14px; color:var(--muted); margin-top:10px; }
  .swatch { display:inline-block; width:14px; height:14px; border-radius:3px; margin-right:6px;
    vertical-align:middle; border:1px solid #94a3b8; }
  .bars { max-height:480px; overflow-y:auto; padding-right:4px; }
  .bar-row { display:grid; grid-template-columns:var(--label-w, 120px) 1fr 44px; align-items:center; gap:8px;
    margin:6px 0; font-size:15px; }
  .bar-row > span:first-child { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .bar-track { background:#eef2f6; border-radius:4px; height:18px; overflow:hidden; }
  .bar-fill { height:100%; border-radius:4px; }
  .bar-val { text-align:right; font-weight:700; }
  .empty { color:var(--muted); }
  .prov-label { font-family:"Sarabun",sans-serif; font-size:13px; font-weight:700; color:#111827; white-space:nowrap;
    text-align:center; text-shadow:1px 1px 0 #fff,-1px -1px 0 #fff,1px -1px 0 #fff,-1px 1px 0 #fff; transform:translate(-50%,-50%); }
  .prov-label.amp { font-size:11px; font-weight:600; }
  footer { padding:6px 24px 24px; color:var(--muted); font-size:13px; }
  @media (max-width:860px) { .grid { grid-template-columns:1fr; } #map { height:400px; } }
</style>
</head>
<body>
<header>
  <h1>ผู้สมัครมหาวิทยาลัยการกีฬาแห่งชาติ วิทยาเขตสุโขทัย</h1>
  <p class="sub">รายชื่อผู้สมัครโควตา ปี 2570 แยกตามคณะ และตามพื้นที่ภูมิลำเนา</p>
</header>

<nav class="filters" id="filters"></nav>
<nav class="filters levels" id="levels"></nav>

<section class="kpis">
  <div class="kpi"><div class="label">ผู้สมัครทั้งหมด</div><div class="value" id="kpi-total">-</div></div>
  <div class="kpi"><div class="label">จังหวัดที่มีผู้สมัคร</div><div class="value" id="kpi-prov">-</div></div>
  <div class="kpi"><div class="label">อำเภอที่มีผู้สมัคร</div><div class="value" id="kpi-amp">-</div></div>
  <div class="kpi"><div class="label">ตำบลที่มีผู้สมัคร</div><div class="value" id="kpi-tambon">-</div></div>
  <div class="kpi"><div class="label" id="kpi-top-label">จังหวัดที่มากที่สุด</div><div class="value small" id="kpi-top">-</div><div class="note" id="kpi-top-note"></div></div>
</section>

<section class="grid">
  <div class="card">
    <h2 id="map-title">แผนที่ผู้สมัครตามจังหวัด</h2>
    <div id="map"></div>
    <div class="legend">
      <span><span class="swatch" style="background:#f1f5f9"></span>ไม่มีผู้สมัคร</span>
      <span><span class="swatch" style="background:#fde68a"></span>1 คน</span>
      <span><span class="swatch" style="background:#f59e0b"></span>2–4 คน</span>
      <span><span class="swatch" style="background:#b91c1c"></span>5 คนขึ้นไป</span>
    </div>
  </div>
  <div class="card">
    <h2 id="bars-title">จำนวนผู้สมัครแต่ละจังหวัด (เรียงจากมากไปน้อย)</h2>
    <div class="bars" id="bars"></div>
  </div>
</section>

<footer>
  ข้อมูลแสดงเป็นจำนวนรวมต่อพื้นที่ ไม่มีรายชื่อหรือข้อมูลส่วนบุคคล
</footer>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const DATA = __DATA__;

const LEVELS = [
  { min: 1, max: 1, color: "#fde68a" },
  { min: 2, max: 4, color: "#f59e0b" },
  { min: 5, max: Infinity, color: "#b91c1c" },
];
const NONE_COLOR = "#f1f5f9";

const LEVEL_INFO = {
  province: {
    label: "ระดับจังหวัด",
    mapTitle: "แผนที่ผู้สมัครตามจังหวัด",
    barsTitle: "จำนวนผู้สมัครแต่ละจังหวัด (เรียงจากมากไปน้อย)",
    topLabel: "จังหวัดที่มากที่สุด",
    labelWidth: "120px",
  },
  amphoe: {
    label: "ระดับอำเภอ",
    mapTitle: "แผนที่ผู้สมัครตามอำเภอ",
    barsTitle: "จำนวนผู้สมัครแต่ละอำเภอ (เรียงจากมากไปน้อย)",
    topLabel: "อำเภอที่มากที่สุด",
    labelWidth: "200px",
  },
};

let scope = DATA.scopes[0];
let level = "province";

function colorFor(n) {
  if (!n) return NONE_COLOR;
  return LEVELS.find(l => n >= l.min && n <= l.max).color;
}

function countOf(lvl, key) {
  return DATA.counts[lvl][scope][key] || 0;
}

// ชื่อเต็มใช้ในกราฟและ tooltip, ชื่อสั้นใช้บนแผนที่
function displayName(lvl, key) {
  if (lvl === "province") return key;
  const [pro, amp] = key.split("|");
  return "อ." + amp + " จ." + pro;
}

function shortName(lvl, key) {
  return lvl === "province" ? key : key.split("|")[1];
}

function styleFor(lvl, key) {
  const n = countOf(lvl, key);
  const base = { fillColor: colorFor(n), fillOpacity: n ? 0.9 : 0.55 };
  // เส้นแบ่งอำเภอมีเฉพาะในจังหวัดที่มีผู้สมัคร (ชั้นนี้มีเฉพาะจังหวัดเหล่านั้น)
  const borderWidth = lvl === "amphoe" ? 0.5 : 0.6;
  return { ...base, color: "#64748b", weight: borderWidth };
}

const map = L.map("map", { attributionControl: false, zoomControl: true });
map.setView([13.5, 100.8], 6);

function makeLayer(lvl) {
  return L.geoJSON({ type: "FeatureCollection", features: DATA.geo[lvl] }, {
    style: f => styleFor(lvl, f.properties.key),
    onEachFeature: (f, layer) => {
      layer.bindTooltip(() => {
        const key = f.properties.key;
        return displayName(lvl, key) + ": " + countOf(lvl, key) + " คน";
      });
    },
  });
}

const layers = { province: makeLayer("province"), amphoe: makeLayer("amphoe") };
layers.province.addTo(map);

// เส้นขอบจังหวัดทั้ง 77 จังหวัด ไม่มีสีพื้น ใช้แสดงในระดับอำเภอ (กดทะลุไปยังอำเภอได้)
const provinceOutline = L.geoJSON({ type: "FeatureCollection", features: DATA.geo.province }, {
  style: { fill: false, color: "#334155", weight: 1.3 },
  interactive: false,
});

window.addEventListener("load", () => {
  map.invalidateSize();
  map.fitBounds(layers.province.getBounds(), { padding: [8, 8] });
});

const labelLayer = L.layerGroup().addTo(map);

function setText(id, text) {
  document.getElementById(id).textContent = text;
}

function renderMap() {
  const other = level === "province" ? "amphoe" : "province";
  map.removeLayer(layers[other]);
  if (!map.hasLayer(layers[level])) map.addLayer(layers[level]);

  // เส้นจังหวัดต้องอยู่บนสุด จึงเอาออกแล้วเพิ่มใหม่หลังชั้นอำเภอ
  map.removeLayer(provinceOutline);
  if (level === "amphoe") map.addLayer(provinceOutline);

  layers[level].eachLayer(l => l.setStyle(styleFor(level, l.feature.properties.key)));

  labelLayer.clearLayers();
  DATA.geo[level].forEach(f => {
    const key = f.properties.key;
    const n = countOf(level, key);
    if (!n) return;
    const icon = L.divIcon({
      className: "",
      html: '<div class="prov-label' + (level === "amphoe" ? " amp" : "") + '">' +
        shortName(level, key) + "</div>",
      iconSize: [0, 0],
    });
    L.marker([f.properties.lat, f.properties.lon], { icon, interactive: false }).addTo(labelLayer);
  });
}

function renderBars(keys, counts) {
  const box = document.getElementById("bars");
  box.textContent = "";
  box.style.setProperty("--label-w", LEVEL_INFO[level].labelWidth);
  if (!keys.length) {
    const p = document.createElement("p");
    p.className = "empty";
    p.textContent = "ไม่มีผู้สมัครในคณะนี้";
    box.appendChild(p);
    return;
  }
  const max = counts[keys[0]];
  keys.forEach(key => {
    const n = counts[key];
    const row = document.createElement("div");
    row.className = "bar-row";

    const label = document.createElement("span");
    label.textContent = displayName(level, key);
    label.title = displayName(level, key);

    const track = document.createElement("div");
    track.className = "bar-track";
    const fill = document.createElement("div");
    fill.className = "bar-fill";
    fill.style.width = (n / max * 100) + "%";
    fill.style.background = colorFor(n);
    track.appendChild(fill);

    const val = document.createElement("span");
    val.className = "bar-val";
    val.textContent = n;

    row.append(label, track, val);
    box.appendChild(row);
  });
}

function render() {
  document.querySelectorAll("#filters button").forEach(b => {
    b.classList.toggle("active", b.dataset.scope === scope);
  });
  document.querySelectorAll("#levels button").forEach(b => {
    b.classList.toggle("active", b.dataset.level === level);
  });

  const info = LEVEL_INFO[level];
  const counts = DATA.counts[level][scope];
  const keys = Object.keys(counts).sort((a, b) =>
    counts[b] - counts[a] || displayName(level, a).localeCompare(displayName(level, b), "th"));

  setText("kpi-total", DATA.totals[scope]);
  setText("kpi-prov", Object.keys(DATA.counts.province[scope]).length);
  setText("kpi-amp", Object.keys(DATA.counts.amphoe[scope]).length);
  setText("kpi-tambon", DATA.tambons[scope]);
  setText("kpi-top-label", info.topLabel);
  setText("map-title", info.mapTitle);
  setText("bars-title", info.barsTitle);

  if (keys.length) {
    const top = keys[0];
    const prov = level === "amphoe" ? "จ." + top.split("|")[0] + " · " : "";
    setText("kpi-top", shortName(level, top));
    setText("kpi-top-note", prov + counts[top] + " คน");
  } else {
    setText("kpi-top", "-");
    setText("kpi-top-note", "");
  }

  renderMap();
  renderBars(keys, counts);
}

function buildButtons(navId, items, attr, onClick) {
  const nav = document.getElementById(navId);
  items.forEach(item => {
    const btn = document.createElement("button");
    btn.dataset[attr] = item.value;
    btn.textContent = item.label;
    btn.addEventListener("click", () => onClick(item.value));
    nav.appendChild(btn);
  });
}

buildButtons("filters", DATA.scopes.map(s => ({ value: s, label: s })), "scope", v => {
  scope = v;
  render();
});
buildButtons("levels", Object.keys(LEVEL_INFO).map(k => ({ value: k, label: LEVEL_INFO[k].label })), "level", v => {
  level = v;
  render();
});

render();
</script>
</body>
</html>
"""


def parse_args():
    parser = argparse.ArgumentParser(description="Dashboard ผู้สมัครหน้าเดียว")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="ไฟล์ CSV รายชื่อผู้สมัคร")
    parser.add_argument("--geojson", type=Path, default=DEFAULT_PROV_GEO, help="GeoJSON ขอบเขตจังหวัด")
    parser.add_argument("--districts", type=Path, default=DEFAULT_DIST_GEO, help="GeoJSON ขอบเขตอำเภอ")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="ไฟล์ HTML ที่จะสร้าง")
    return parser.parse_args()


def load_applicants(csv_path):
    df = pd.read_csv(csv_path, encoding="utf-8-sig", dtype=str)
    df.columns = [c.strip() for c in df.columns]
    df["จังหวัด"] = df["จังหวัด"].str.strip()
    df["อำเภอ"] = df["อำเภอ"].str.strip()
    df["ตำบล"] = df["ตำบล"].fillna("").str.strip()
    df["คณะ"] = df[FACULTY_COL].str.split(" หลักสูตร").str[0].str.strip()
    df["amp_key"] = df["จังหวัด"] + "|" + df["อำเภอ"]
    return df


def build_data(df, prov_geo, dist_geo):
    scopes = [ALL_LABEL] + sorted(df["คณะ"].unique())
    counts = {"province": {}, "amphoe": {}}
    totals, tambons = {}, {}
    for scope in scopes:
        sub = df if scope == ALL_LABEL else df[df["คณะ"] == scope]
        counts["province"][scope] = {k: int(v) for k, v in sub.groupby("จังหวัด").size().items()}
        counts["amphoe"][scope] = {k: int(v) for k, v in sub.groupby("amp_key").size().items()}
        totals[scope] = int(len(sub))
        tambons[scope] = int(sub[["จังหวัด", "อำเภอ", "ตำบล"]].drop_duplicates().shape[0])

    province_features = []
    for feat in prov_geo["features"]:
        p = feat["properties"]
        province_features.append({
            "type": "Feature",
            "properties": {"key": p["pro_th"], "lat": p["lat"], "lon": p["lon"]},
            "geometry": feat["geometry"],
        })

    # ฝังอำเภอทั้งหมดในจังหวัดที่มีผู้สมัคร (อำเภอที่ไม่มีผู้สมัครเป็นสีเทาเพื่อให้เห็นบริบท)
    applicant_provinces = set(df["จังหวัด"])
    amphoe_features = []
    for feat in dist_geo["features"]:
        p = feat["properties"]
        if p["pro_th"] not in applicant_provinces:
            continue
        amphoe_features.append({
            "type": "Feature",
            "properties": {"key": p["pro_th"] + "|" + p["amp_th"], "lat": p["lat"], "lon": p["lon"]},
            "geometry": feat["geometry"],
        })

    return {
        "scopes": scopes,
        "counts": counts,
        "totals": totals,
        "tambons": tambons,
        "geo": {"province": province_features, "amphoe": amphoe_features},
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    df = load_applicants(args.csv)
    with open(args.geojson, encoding="utf-8") as f:
        prov_geo = json.load(f)
    with open(args.districts, encoding="utf-8") as f:
        dist_geo = json.load(f)

    data = build_data(df, prov_geo, dist_geo)
    page = TEMPLATE.replace("__DATA__", json.dumps(data, ensure_ascii=False))
    args.out.write_text(page, encoding="utf-8")

    unmatched = set(df["amp_key"]) - {f["properties"]["key"] for f in data["geo"]["amphoe"]}
    print(f"บันทึก dashboard แล้ว: {args.out}")
    print(f"  ขอบเขตอำเภอที่ฝังในหน้า: {len(data['geo']['amphoe'])} อำเภอ (ในจังหวัดที่มีผู้สมัคร)")
    print(f"  อำเภอที่มีผู้สมัคร {df['amp_key'].nunique()} แห่ง ไม่พบในไฟล์ขอบเขต: {len(unmatched)}")
    for scope in data["scopes"]:
        print(f"  {scope}: {data['totals'][scope]} คน, {len(data['counts']['province'][scope])} จังหวัด, "
              f"{len(data['counts']['amphoe'][scope])} อำเภอ, {data['tambons'][scope]} ตำบล")


if __name__ == "__main__":
    main()
