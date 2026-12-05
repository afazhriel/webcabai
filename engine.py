"""Mesin forward chaining untuk demonstrasi pembelajaran Sistem Pakar Cabai.

Keluaran memakai putaran serentak berdasarkan fakta di AWAL putaran. Karena
itu, pada kasus U02, R02 -> F01 terjadi dahulu; R03 dan R04 baru dapat
terpicu pada putaran berikutnya. Semua aturan yang cocok tercatat, bahkan
jika dua aturan menghasilkan kesimpulan P02 yang sama.
"""


def forward_chain(active_facts, knowledge):
    """Return jejak aturan dan fakta akhir tanpa mengubah basis pengetahuan.

    active_facts: iterable kode gejala berjawaban yes (sudah tervalidasi).
    knowledge: dictionary hasil baca data/knowledge.json.
    """
    rules = knowledge["rules"]
    facts = set(active_facts)
    fired = set()
    fired_rules = []
    trace = []
    round_number = 0

    while True:
        round_number += 1
        # Snapshot memungkinkan jejak putaran yang terdefinisi dan dapat diuji.
        beginning_facts = set(facts)
        eligible = [
            rule for rule in rules
            if rule["id"] not in fired
            and all(premise in beginning_facts for premise in rule["if_all"])
        ]
        if not eligible:
            trace.append({
                "round": round_number,
                "rules": [],
                "new_facts": [],
                "note": "Tidak ada aturan baru yang cocok; inferensi berhenti.",
            })
            break

        step_rules = []
        new_facts = []
        for rule in eligible:
            fired.add(rule["id"])
            fired_rules.append(rule["id"])
            result_code = rule["then"]
            is_new = result_code not in facts
            step_rules.append({
                "id": rule["id"],
                "premises": list(rule["if_all"]),
                "conclusion": result_code,
                "new_fact": is_new,
                "reason": rule.get("reason", ""),
            })
            if is_new:
                facts.add(result_code)
                new_facts.append(result_code)
        trace.append({
            "round": round_number,
            "rules": step_rules,
            "new_facts": new_facts,
            "note": "Semua aturan yang terpenuhi pada awal putaran telah diperiksa.",
        })
        # Bahkan ketika aturan hanya menyimpulkan fakta yang sudah ada,
        # lanjutkan sekali untuk mencatat kondisi berhenti secara eksplisit.

    intermediate_ids = {item["id"] for item in knowledge["intermediates"]}
    intermediate_facts = [
        {"id": item["id"], "label": item["label"]}
        for item in knowledge["intermediates"] if item["id"] in facts
    ]
    identified_disorders = [
        {"id": item["id"], "name": item["name"],
         "caution": item.get("caution", ""), "advice": item.get("advice", [])}
        for item in knowledge["disorders"] if item["id"] in facts
    ]

    return {
        "inference_performed": True,
        "active_facts": sorted(set(active_facts)),
        "intermediate_facts": intermediate_facts,
        "identified_disorders": identified_disorders,
        "fired_rules": fired_rules,
        "trace": trace,
        "final_facts": sorted(facts),
        "round_count": len(trace),
        "message": (
            "Kandidat gangguan ditemukan berdasarkan rancangan aturan."
            if identified_disorders else
            "Belum teridentifikasi: tidak ada aturan yang menghasilkan kandidat gangguan."
        ),
        "review_note": "Hasil identifikasi awal; aturan masih memerlukan validasi pakar/dosen.",
    }
