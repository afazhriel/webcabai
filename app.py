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


# --- Template PDF (Hallmark / Bloom) ---------------------------------------
# Satu template yang dipakai ulang untuk setiap ringkasan konsultasi.
# Warna diambil dari token Bloom (dikonversi oklch -> hex); font dibaca dari
# folder fonts/ di sebelah app.py. Kalau folder font tidak ada, PDF tetap
# jadi dengan Helvetica/Courier sebagai pengganti.
PDF_FONTS_DIR = Path(os.environ.get("CABAI_PDF_FONTS_DIR", str(BASE_DIR / "fonts"))).expanduser()
PDF_FONTS = {
    "Ranade": "Ranade-400.ttf",
    "Ranade-Medium": "Ranade-500.ttf",
    "Ranade-Bold": "Ranade-700.ttf",
    "Gambarino": "Gambarino-400.ttf",
    "GeistMono": "GeistMono.ttf",
}
PDF_FALLBACK = {
    "Ranade": "Helvetica",
    "Ranade-Medium": "Helvetica-Bold",
    "Ranade-Bold": "Helvetica-Bold",
    "Gambarino": "Helvetica",
    "GeistMono": "Courier",
}


def _pdf_fonts():
    """Daftarkan font Bloom; kembalikan nama font yang dipakai."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    used = {}
    for name, filename in PDF_FONTS.items():
        path = PDF_FONTS_DIR / filename
        try:
            if name not in pdfmetrics.getRegisteredFontNames() and path.is_file():
                pdfmetrics.registerFont(TTFont(name, str(path)))
            used[name] = name if name in pdfmetrics.getRegisteredFontNames() else PDF_FALLBACK[name]
        except Exception:
            used[name] = PDF_FALLBACK[name]
    return used



def pdf_font_diagnostics():
    """Show fonts registered for PDF without exposing local paths."""
    used = _pdf_fonts()
    details = {
        name: {
            "filename": PDF_FONTS[name],
            "active_font": used[name],
            "embedded": used[name] == name,
        }
        for name in PDF_FONTS
    }
    ready = all(item["embedded"] for item in details.values())
    return {
        "mode": "embedded" if ready else "fallback",
        "all_fonts_ready": ready,
        "fonts": details,
        "message": (
            "Semua font Hallmark siap ditanam dalam PDF."
            if ready else
            "Ada font yang belum tersedia atau gagal didaftarkan; PDF memakai pengganti untuk font tersebut."
        ),
    }


@app.get("/api/pdf-fonts")
def pdf_font_status():
    """Diagnostic for UAT; compare this with the header on a PDF download."""
    return jsonify(pdf_font_diagnostics())

def _pdf_lede(answers, outcome):
    """Satu kalimat hasil: nama gangguan + jumlah gejala yang dijawab ya."""
    yes_count = sum(1 for value in answers.values() if value == "yes")
    disorders = outcome.get("identified_disorders") or []
    if not disorders:
        return "Tidak ada gangguan yang cocok dengan aturan dari %d gejala yang dijawab ya." % yes_count
    names = ["%s %s" % (d["id"], d["name"]) for d in disorders]
    if len(names) == 1:
        who = names[0]
    elif len(names) == 2:
        who = " dan ".join(names)
    else:
        who = ", ".join(names[:-1]) + " dan " + names[-1]
    return "%s teridentifikasi dari %d gejala yang dijawab ya." % (who, yes_count)


def render_consultation_pdf(answers, outcome):
    """Buat dokumen ringkasan dari hasil inferensi yang dihitung ulang.

    Kertas hangat, garis terakota, Ranade + satu momen serif Gambarino,
    tabel garis rambut, jejak aturan di sumur gelap. Tidak menyimpan data
    pengguna di server. Halaman 1 dapat berlanjut otomatis jika saran/jejak
    aturan terlalu panjang.
    """
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    fonts = _pdf_fonts()
    C = {
        "paper": HexColor("#F9F4EE"),
        "sheet": HexColor("#FDFAF6"),
        "ink": HexColor("#221510"),
        "ink2": HexColor("#3A2D27"),
        "muted": HexColor("#6A5E56"),
        "rule": HexColor("#DED6CE"),
        "paper2": HexColor("#F3ECE4"),
        "accent": HexColor("#AF4529"),
        "umber": HexColor("#3B2921"),
    }
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=2*cm, leftMargin=2*cm,
        topMargin=1.8*cm, bottomMargin=2*cm,
        title="Ringkasan konsultasi cabai", author="Demo Sistem Pakar Cabai"
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="BloomTitle", parent=styles["Title"],
        fontName=fonts["Ranade-Bold"], fontSize=20, leading=23,
        textColor=C["ink"], alignment=TA_LEFT, spaceAfter=4
    ))
    styles.add(ParagraphStyle(
        name="BloomLede", parent=styles["BodyText"],
        fontName=fonts["Gambarino"], fontSize=13, leading=17,
        textColor=C["ink"], spaceAfter=2
    ))
    styles.add(ParagraphStyle(
        name="BloomMeta", parent=styles["BodyText"],
        fontName=fonts["Ranade"], fontSize=8.5, leading=11,
        textColor=C["muted"], spaceAfter=0
    ))
    styles.add(ParagraphStyle(
        name="BloomBody", parent=styles["BodyText"],
        fontName=fonts["Ranade"], fontSize=9, leading=12.5,
        textColor=C["ink"], spaceAfter=3
    ))
    styles.add(ParagraphStyle(
        name="BloomSection", parent=styles["Heading2"],
        fontName=fonts["Ranade-Bold"], fontSize=12, leading=14,
        textColor=C["ink"], spaceBefore=10, spaceAfter=4
    ))
    styles.add(ParagraphStyle(
        name="BloomDisorder", parent=styles["BodyText"],
        fontName=fonts["Ranade-Bold"], fontSize=11, leading=13,
        textColor=C["ink"], spaceBefore=6, spaceAfter=2
    ))
    styles.add(ParagraphStyle(
        name="BloomAdvice", parent=styles["BloomBody"],
        leftIndent=12, firstLineIndent=-12, spaceAfter=2
    ))
    styles.add(ParagraphStyle(
        name="BloomTrace", parent=styles["BodyText"],
        fontName=fonts["GeistMono"], fontSize=8, leading=11,
        textColor=C["paper"], spaceAfter=2
    ))
    styles.add(ParagraphStyle(
        name="BloomCell", parent=styles["BodyText"],
        fontName=fonts["Ranade"], fontSize=9, leading=12,
        textColor=C["ink"], spaceAfter=0
    ))
    styles.add(ParagraphStyle(
        name="BloomCellHead", parent=styles["BodyText"],
        fontName=fonts["Ranade-Medium"], fontSize=8.5, leading=11,
        textColor=C["muted"], spaceAfter=0
    ))
    styles.add(ParagraphStyle(
        name="BloomCode", parent=styles["BodyText"],
        fontName=fonts["Ranade-Medium"], fontSize=9, leading=12,
        textColor=C["accent"], spaceAfter=0
    ))
    styles.add(ParagraphStyle(
        name="BloomAnswerYes", parent=styles["BloomCell"],
        fontName=fonts["Ranade-Medium"], textColor=C["accent"]
    ))
    styles.add(ParagraphStyle(
        name="BloomAnswerUnknown", parent=styles["BloomCell"],
        textColor=C["muted"]
    ))

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(C["paper"])
        canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
        canvas.setStrokeColor(C["accent"])
        canvas.setLineWidth(1.5)
        canvas.line(2*cm, A4[1] - 1.1*cm, A4[0] - 2*cm, A4[1] - 1.1*cm)
        canvas.setStrokeColor(C["rule"])
        canvas.setLineWidth(0.75)
        canvas.line(2*cm, 1.35*cm, A4[0] - 2*cm, 1.35*cm)
        canvas.setFont(fonts["Ranade"], 7.5)
        canvas.setFillColor(C["muted"])
        canvas.drawString(2*cm, 0.95*cm,
                          "Aturan dari basis pengetahuan demo. Rancangan literatur, belum divalidasi dosen/pakar.")
        canvas.drawRightString(A4[0] - 2*cm, 0.95*cm, "Halaman %d" % doc.page)
        canvas.restoreState()

    pieces = []
    pieces.append(Paragraph("Ringkasan konsultasi cabai", styles["BloomTitle"]))
    pieces.append(Paragraph(escape(_pdf_lede(answers, outcome)), styles["BloomLede"]))
    time = datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%d-%m-%Y %H:%M WIB")
    pieces.append(Paragraph(
        "Dibuat %s · Demo Sistem Pakar Cabai · %d gejala ditanyakan." % (escape(time), len(answers)),
        styles["BloomMeta"]))
    pieces.append(Spacer(1, 8))
    note = Table([[Paragraph(
        "Identifikasi awal, bukan diagnosis pasti. Aturan bersifat rancangan "
        "literatur dan tetap memerlukan tinjauan dosen/pakar. Tidak ada hasil "
        "bukan berarti tanaman sehat.", styles["BloomBody"])]],
        colWidths=[A4[0] - 4*cm])
    note.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C["paper2"]),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("ROUNDEDCORNERS", [6, 6, 6, 6]),
    ]))
    pieces.append(note)

    pieces.append(Paragraph("Jawaban gejala", styles["BloomSection"]))
    symptom_lookup = {item["id"]: item["label"] for item in KNOWLEDGE["symptoms"]}
    rows = [[Paragraph("Kode", styles["BloomCellHead"]),
             Paragraph("Gejala", styles["BloomCellHead"]),
             Paragraph("Jawaban", styles["BloomCellHead"])]]
    for code in sorted(answers):
        answer = answers[code]
        label = {"yes": "Ya", "no": "Tidak", "unknown": "Belum tahu"}[answer]
        answer_style = (styles["BloomAnswerYes"] if answer == "yes"
                        else styles["BloomAnswerUnknown"] if answer == "unknown"
                        else styles["BloomCell"])
        rows.append([Paragraph(escape(code), styles["BloomCode"]),
                     Paragraph(escape(symptom_lookup.get(code, code)), styles["BloomCell"]),
                     Paragraph(label, answer_style)])
    table = Table(rows, colWidths=[1.6*cm, 12.4*cm, 3.0*cm], repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, 0), 0.75, C["rule"]),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, C["rule"]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    pieces.append(table)

    pieces.append(Paragraph("Hasil identifikasi", styles["BloomSection"]))
    disorders = outcome["identified_disorders"]
    if not disorders:
        pieces.append(Paragraph(
            "Tidak ada kandidat gangguan yang cocok dengan aturan. "
            "Hal ini bukan bukti tanaman sehat.", styles["BloomBody"]))
    else:
        for d in disorders:
            pieces.append(Paragraph(
                escape(d["id"] + ": " + d["name"]), styles["BloomDisorder"]))
            if d.get("caution"):
                pieces.append(Paragraph(escape(d["caution"]), styles["BloomBody"]))
            for advice in d.get("advice", []):
                pieces.append(Paragraph("• " + escape(advice), styles["BloomAdvice"]))

    pieces.append(Paragraph("Penelusuran aturan", styles["BloomSection"]))
    trace_lines = []
    for step in outcome["trace"]:
        if not step["rules"]:
            trace_lines.append(
                "Putaran %d: tidak ada aturan baru yang cocok; berhenti." % step["round"])
        else:
            for rule in step["rules"]:
                line = ("Putaran %d: %s (%s) menghasilkan %s" % (
                    step["round"], rule["id"], " + ".join(rule["premises"]), rule["conclusion"]))
                if not rule["new_fact"]:
                    line += " (fakta sudah ada)"
                trace_lines.append(line)
    if not trace_lines:
        trace_lines = ["Tidak ada jejak aturan."]
    trace_data = [[Paragraph(escape(line), styles["BloomTrace"])] for line in trace_lines]
    trace_table = Table(trace_data, colWidths=[A4[0] - 4*cm - 20], hAlign="LEFT")
    trace_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C["umber"]),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 8),
        ("ROUNDEDCORNERS", [6, 6, 6, 6]),
    ]))
    pieces.append(trace_table)
    document.build(pieces, onFirstPage=on_page, onLaterPages=on_page)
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
    response = send_file(
        pdf, mimetype="application/pdf", as_attachment=True,
        download_name="Ringkasan_Konsultasi_Cabai.pdf"
    )
    response.headers["X-Cabai-PDF-Font-Mode"] = pdf_font_diagnostics()["mode"]
    return response


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)