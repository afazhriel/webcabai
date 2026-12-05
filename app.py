"""Demo edukasi tahap final: validasi, inferensi, dan ekspor PDF konsultasi.

Materi belajar berbantuan AI. Aturan gejala belum divalidasi dosen/pakar.
"""
import json
import os
from pathlib import Path
from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo
from html import escape
from flask import Flask, jsonify, request, send_file
from engine import forward_chain

BASE_DIR = Path(__file__).resolve().parent
KNOWLEDGE_PATH = BASE_DIR / "data" / "knowledge.json"
with KNOWLEDGE_PATH.open("r", encoding="utf-8") as source:
    KNOWLEDGE = json.load(source)
VALID_SYMPTOM_IDS = {item["id"] for item in KNOWLEDGE["symptoms"]}
VALID_ANSWERS = {"yes", "no", "unknown"}
app = Flask(__name__)


def validation_error(message):
    return jsonify({"status": "error", "message": message}), 400


def normalize_input(payload):
    """Kembalikan (jawaban_ternormalisasi, pesan_error).

    Empty dict harus ditolak; 'semua no' diterima sebagai konsultasi valid
    tanpa gangguan teridentifikasi. Jawaban yang tidak dikirim = unknown.
    """
    if not isinstance(payload, dict):
        return None, "Kirim JSON berbentuk objek."
    answers = payload.get("answers")
    if not isinstance(answers, dict) or not answers:
        return None, "Masukan jawaban tidak boleh kosong."
    normalized = {code: "unknown" for code in sorted(VALID_SYMPTOM_IDS)}
    for code, value in answers.items():
        if code not in VALID_SYMPTOM_IDS:
            return None, f"Kode gejala '{code}' tidak dikenal."
        if not isinstance(value, str):
            return None, f"Jawaban {code} harus berupa string."
        choice = value.strip().lower()
        if choice not in VALID_ANSWERS:
            return None, f"Jawaban {code} tidak valid. Gunakan yes, no, atau unknown."
        normalized[code] = choice
    return normalized, None


@app.get("/")
def index():
    return send_file(BASE_DIR / "index.html")


@app.get("/api/knowledge")
def get_knowledge():
    return jsonify({
        "title": KNOWLEDGE["title"],
        "review_status": KNOWLEDGE["review_status"],
        "symptoms": [{"id": s["id"], "label": s["label"]} for s in KNOWLEDGE["symptoms"]],
        "disorders": [{"id": d["id"], "name": d["name"]} for d in KNOWLEDGE["disorders"]],
        "intermediates": KNOWLEDGE["intermediates"],
        "sources": [{"id": s["id"], "title": s["title"], "section": s.get("section", "")}
                    for s in KNOWLEDGE["sources"]],
        "rules": [{"id": r["id"], "if_all": r["if_all"], "then": r["then"]}
                  for r in KNOWLEDGE["rules"]],
        "scope": "Demo final: validasi, forward chaining, jejak aturan, hasil ganda, ekspor PDF.",
    })


@app.get("/api/test_cases")
def get_test_cases():
    """Skenario referensi untuk transparansi pengujian antarmuka."""
    with (BASE_DIR / "data" / "final_test_cases.json").open(encoding="utf-8") as f:
        return jsonify(json.load(f))


@app.post("/api/validate_input")
def validate_input():
    """Kompatibel dengan empat tes validasi Progres 1."""
    normalized, error = normalize_input(request.get_json(silent=True))
    if error:
        return validation_error(error)
    active_facts = [code for code, value in normalized.items() if value == "yes"]
    return jsonify({
        "status": "success",
        "message": "Input berhasil divalidasi. Ini belum hasil identifikasi penyakit.",
        "active_facts": active_facts,
        "answers": normalized,
        "inference_performed": False,
        "identified_disorders": [],
    }), 200


@app.post("/api/consult")
def consult():
    """Validasi dan jalankan inferensi; status HTTP mencerminkan hasil sebenarnya."""
    normalized, error = normalize_input(request.get_json(silent=True))
    if error:
        return validation_error(error)
    facts = [code for code, value in normalized.items() if value == "yes"]
    outcome = forward_chain(facts, KNOWLEDGE)
    return jsonify({"status": "success", "answers": normalized, **outcome}), 200




def render_consultation_pdf(answers, outcome):
    """Buat dokumen ringkasan dari hasil inferensi yang dihitung ulang.

    Tidak menyimpan data pengguna di server. Halaman 1 dapat berlanjut
    otomatis jika saran/jejak aturan terlalu panjang.
    """
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=1.8*cm, leftMargin=1.8*cm,
        topMargin=1.65*cm, bottomMargin=1.65*cm,
        title="Ringkasan Konsultasi Cabai", author="Demo Sistem Pakar Cabai"
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="CabaiTitle", parent=styles["Heading1"],
        fontName="Helvetica-Bold", fontSize=14, leading=17,
        alignment=TA_CENTER, textColor=colors.HexColor("#143d44"), spaceAfter=6
    ))
    styles.add(ParagraphStyle(
        name="CabaiBody", parent=styles["BodyText"],
        fontName="Helvetica", fontSize=9, leading=11.5, spaceAfter=3
    ))
    styles.add(ParagraphStyle(
        name="CabaiSection", parent=styles["Heading2"],
        fontName="Helvetica-Bold", fontSize=10.5, leading=12.5,
        textColor=colors.HexColor("#126f77"), spaceBefore=6, spaceAfter=4
    ))
    style=styles["CabaiBody"]
    pieces=[Paragraph("RINGKASAN KONSULTASI TANAMAN CABAI", styles["CabaiTitle"])]
    time=datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%d-%m-%Y %H:%M WIB")
    pieces.append(Paragraph("Waktu dibuat: " + escape(time), style))
    pieces.append(Paragraph(
        "<b>Catatan:</b> Identifikasi awal dari rancangan aturan. "
        "Bukan diagnosis pasti; validasi dosen/pakar dan pemeriksaan tanaman diperlukan.", style
    ))

    pieces.append(Paragraph("Jawaban Gejala", styles["CabaiSection"]))
    symptom_lookup={item["id"]:item["label"] for item in KNOWLEDGE["symptoms"]}
    rows=[["Kode", "Gejala", "Jawaban"]]
    for code in sorted(answers):
        rows.append([code, Paragraph(escape(symptom_lookup.get(code,code)),style),
                     {"yes":"Ya","no":"Tidak","unknown":"Belum tahu"}[answers[code]]])
    table=Table(rows,colWidths=[1.55*cm,12.9*cm,2.95*cm],repeatRows=1,hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#e1f4f1")),
        ("TEXTCOLOR",(0,0),(-1,0),colors.HexColor("#173744")),
        ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#c6d9dc")),
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),6),
        ("RIGHTPADDING",(0,0),(-1,-1),6),
        ("TOPPADDING",(0,0),(-1,-1),2.5),
        ("BOTTOMPADDING",(0,0),(-1,-1),2.5)
    ]))
    pieces.append(table)

    pieces.append(Paragraph("Hasil Identifikasi",styles["CabaiSection"]))
    disorders=outcome["identified_disorders"]
    if not disorders:
        pieces.append(Paragraph(
            "Tidak ada kandidat gangguan yang cocok dengan aturan. "
            "Hal ini <b>bukan</b> bukti tanaman sehat.",style))
    else:
        for d in disorders:
            pieces.append(Paragraph(
                "<b>"+escape(d["id"]+" - "+d["name"])+"</b>",style))
            if d.get("caution"):
                pieces.append(Paragraph(escape(d["caution"]),style))
            for advice in d.get("advice",[]):
                pieces.append(Paragraph("- "+escape(advice),style))

    pieces.append(Paragraph("Penelusuran Aturan",styles["CabaiSection"]))
    for step in outcome["trace"]:
        if not step["rules"]:
            pieces.append(Paragraph(
                "Putaran "+str(step["round"])+": tidak ada aturan baru yang cocok; berhenti.",style))
        else:
            for rule in step["rules"]:
                line=("Putaran "+str(step["round"])+" | "+rule["id"]+": "+
                      " AND ".join(rule["premises"])+" menghasilkan "+rule["conclusion"])
                if not rule["new_fact"]:
                    line+=" (fakta sudah ada)"
                pieces.append(Paragraph(escape(line),style))
    pieces.append(Spacer(1,3))
    pieces.append(Paragraph("Basis pengetahuan: data/knowledge.json (rancangan belum divalidasi dosen/pakar).",style))
    document.build(pieces)
    buffer.seek(0)
    return buffer


@app.post("/api/consult/pdf")
def download_consultation_pdf():
    """Validasi ulang masukan agar PDF dan hasil web selalu konsisten."""
    normalized, error = normalize_input(request.get_json(silent=True))
    if error:
        return validation_error(error)
    facts=[code for code,value in normalized.items() if value=="yes"]
    outcome=forward_chain(facts,KNOWLEDGE)
    pdf=render_consultation_pdf(normalized,outcome)
    return send_file(
        pdf, mimetype="application/pdf", as_attachment=True,
        download_name="Ringkasan_Konsultasi_Cabai.pdf"
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
