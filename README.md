# TNSU Map — แผนที่และสถิติผู้สมัคร/นักศึกษา (มกช. สุโขทัย)

รวมหน้าเว็บแดชบอร์ดและสคริปต์ Python สำหรับสร้างแผนที่แสดงการกระจายตัวของผู้สมัครและนักศึกษา มหาวิทยาลัยการกีฬาแห่งชาติ วิทยาเขตสุโขทัย ตามพื้นที่ภูมิลำเนา

## ดูออนไลน์ (GitHub Pages)
เมื่อเปิดใช้งาน GitHub Pages (`Settings → Pages → Branch: main`) สามารถเข้าชมได้ที่:
- หน้าหลักรวมทุกรายงาน: `https://patifiat.github.io/tnsu-map/`
- แดชบอร์ดผู้สมัครโควตา 2570: `https://patifiat.github.io/tnsu-map/dashboard_applicants.html`
- แดชบอร์ดสถิตินักศึกษา: `https://patifiat.github.io/tnsu-map/dashboard_students.html`
- แผนที่ผู้สมัครระดับจังหวัดและตำบล: `https://patifiat.github.io/tnsu-map/applicant_map.html`

## โครงสร้างไฟล์
- `index.html`, `styles.css` — หน้าหลักและสไตล์ชีตสำหรับเลือกเปิดแดชบอร์ดและแผนที่
- `dashboard_applicants.html` — แดชบอร์ดผู้สมัครโควตา ปี 2570 (จังหวัด/อำเภอ + กราฟแท่ง + ตัวกรองคณะ)
- `dashboard_students.html` — แดชบอร์ดสถิตินักศึกษาแยกตามคณะและรหัสนักศึกษา
- `applicant_map.html` — แผนที่ Folium แสดงระดับจังหวัดและพิกัดรายตำบล
- `make_dashboard.py` — สคริปต์สร้าง `dashboard_applicants.html` จากไฟล์ CSV และ GeoJSON
- `make_applicant_map.py` — สคริปต์สร้าง `applicant_map.html` ด้วย Folium
- `provinces.geojson`, `districts.geojson` — ขอบเขตจังหวัดและอำเภอของประเทศไทย
- `tnsu_amphoe_alias.json`, `registry_code_table.json` — ไฟล์อ้างอิงชื่ออำเภอและรหัสสำนักทะเบียน

## วิธีรันสคริปต์สร้างแผนที่ใหม่
ต้องเตรียมไฟล์ CSV ข้อมูลต้นทางไว้ในเครื่อง (ไม่รวมอยู่ใน Repository เพื่อความเป็นส่วนตัว):

```bash
python make_dashboard.py --csv "path/to/applicants.csv" --geojson provinces.geojson --districts districts.geojson
python make_applicant_map.py --csv "path/to/applicants.csv" --geojson provinces.geojson
```

## ความเป็นส่วนตัวของข้อมูล (PDPA)
ไฟล์ HTML และไฟล์ใน Repository นี้เก็บเฉพาะ **ยอดรวมรายพื้นที่** ไม่มีชื่อ-นามสกุล เลขประจำตัวประชาชน ที่อยู่ หรือเบอร์โทรศัพท์ของบุคคลใดๆ และมีการกันไฟล์ `.csv` ออกไว้ใน `.gitignore`
