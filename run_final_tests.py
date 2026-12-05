"""Jalankan semua 17 kasus via Flask test client dan simpan hasil AKTUAL.

Script menghasilkan CSV yang bisa diperiksa; ini tidak menggantikan
screenshot layar Codespaces atau uji manual di browser.
"""
import csv
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from app import app
from test_final import CASES, make_answers

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"hasil_pengujian_final"
OUT.mkdir(exist_ok=True)
FIELDS=["ID","Tujuan","Jawaban Ya","Aturan diharapkan","Hasil diharapkan",
        "HTTP aktual","Aturan aktual","Hasil aktual","Fakta antara aktual",
        "Status","Bukti screenshot","Catatan"]

def main():
    rows=[]
    with app.test_client() as client:
        for case in CASES:
            r=client.post("/api/consult",json={"answers":make_answers(case)})
            d=r.get_json()
            actual_rules=d.get("fired_rules",[])
            actual_p=[x["id"] for x in d.get("identified_disorders",[])]
            actual_f=[x["id"] for x in d.get("intermediate_facts",[])]
            expected_http=case.get("http",200)
            ok=(r.status_code==expected_http)
            if r.status_code==200:
                ok=ok and set(actual_rules)==set(case["rules"]) and set(actual_p)==set(case["p"]) and set(actual_f)==set(case["intermediate"])
            else:
                ok=ok and d.get("status")=="error"
            rows.append({
                "ID":case["id"],"Tujuan":case["title"],
                "Jawaban Ya":", ".join(case["yes"]) if "invalid" not in case else str(case["invalid"]),
                "Aturan diharapkan":", ".join(case["rules"]) or "Tidak ada",
                "Hasil diharapkan":", ".join(case["p"]) if expected_http==200 else f"HTTP {expected_http}",
                "HTTP aktual":r.status_code,
                "Aturan aktual":", ".join(actual_rules) or "Tidak ada",
                "Hasil aktual":", ".join(actual_p) or (d.get("message", "Belum teridentifikasi") if r.status_code==400 else "Belum teridentifikasi"),
                "Fakta antara aktual":", ".join(actual_f) or "Tidak ada",
                "Status":"Sesuai" if ok else "Tidak sesuai",
                "Bukti screenshot":"BELUM DIAMBIL",
                "Catatan":"Hasil endpoint otomatis; verifikasi via web dan screenshot diperlukan."
            })
            (OUT/f'{case["id"]}_respons_aktual.json').write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding="utf-8")
            print(f'{case["id"]:5s} HTTP {r.status_code}  {"Sesuai" if ok else "TIDAK SESUAI"}  {actual_p}')
    with (OUT/"rekap_final_aktual.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,delimiter=";")
        w.writeheader();w.writerows(rows)
    metadata={"executed_at":datetime.now(ZoneInfo("Asia/Jakarta")).isoformat(),
              "count":len(rows),"matched":sum(x["Status"]=="Sesuai" for x in rows),
              "source":"Flask test_client, not external/browser test"}
    (OUT/"manifest_hasil.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf-8")
    print("\nRekap:",OUT/"rekap_final_aktual.csv")
    print("Catatan: screenshot perlu diambil sendiri, jangan ditandai ada sebelum diambil.")

if __name__=="__main__": main()
