#!/usr/bin/env python3
"""Generate the authoritative 64-hexagram table from the skill's meihua_calc.py.

CRITICAL CONVENTIONS (must match meihua_calc.py exactly):
  - hexagram binary = UPPER binary + LOWER binary  (string index 0 = top yao)
  - apply_change: index = 6 - yao_position          (yao_position counted 1..6 bottom-up)
  - ti/yong: moving yao > 3 -> ti = lower, yong = upper
             moving yao <= 3 -> ti = upper, yong = lower
  - hu (互卦): yaos 2,3,4 -> lower trigram, yaos 3,4,5 -> upper trigram
  - hu for 乾/坤 comes from the CHANGED binary, not the original

This script round-trips against the skill to guarantee no drift.
"""
import json
import sys
from pathlib import Path

SKILL = Path("/home/cjtai/.hermes/skills/meihua-yishu/scripts")
sys.path.insert(0, str(SKILL))
import meihua_calc as m  # noqa: E402

XIANIAN = {"乾": 1, "兌": 2, "離": 3, "震": 4, "巽": 5, "坎": 6, "艮": 7, "坤": 8}
NATURAL = {"乾": "天", "兌": "澤", "離": "火", "震": "雷",
           "巽": "風", "坎": "水", "艮": "山", "坤": "地"}

trig = {}
for k, v in m.BAGUA.items():
    trig[v["name"]] = {
        "binary": v["binary"],          # top-to-bottom within the trigram
        "element": v["element"],
        "symbol": v["symbol"],
        "xianian": XIANIAN[v["name"]],
        "natural": NATURAL[v["name"]],
    }

rows = []
for (up_n, low_n), (seq, name) in sorted(m.HEXAGRAMS.items()):
    up = m.BAGUA[up_n]["name"]
    low = m.BAGUA[low_n]["name"]
    # skill convention: UPPER first, then LOWER
    binary = trig[up]["binary"] + trig[low]["binary"]
    # verify against the skill's own builder
    assert binary == m.get_hexagram_binary(up_n, low_n), (up, low, binary)
    rows.append({
        "number": seq,
        "name": name,
        "upper": up,
        "lower": low,
        "binary": binary,
        "element": trig[low]["element"],
        "palace": (seq - 1) // 8 + 1,
        "xianian_sum": trig[up]["xianian"] + trig[low]["xianian"],
    })
rows.sort(key=lambda r: r["number"])

assert len(rows) == 64
assert [r["number"] for r in rows] == list(range(1, 65))
assert len({r["binary"] for r in rows}) == 64, "binary not unique"

# round-trip: every skill hexagram must be reproduced
skill_map = {}
for (un, ln), (seq, nm) in m.HEXAGRAMS.items():
    skill_map[seq] = (m.BAGUA[un]["name"], m.BAGUA[ln]["name"], nm)
for r in rows:
    assert skill_map[r["number"]] == (r["upper"], r["lower"], r["name"]), r

# round-trip: apply_change for every hexagram × every yao must land on a real gua
for r in rows:
    for pos in range(1, 7):
        changed = m.apply_change(r["binary"], pos)
        assert any(x["binary"] == changed for x in rows), (r["number"], pos, changed)

# round-trip: hu gua
for r in rows:
    hu_up, hu_lo = m.get_hu_gua(r["binary"])
    hu = m.HEXAGRAMS.get((hu_up, hu_lo))
    assert hu is not None
    hu_binary = m.get_hexagram_binary(hu_up, hu_lo)
    assert any(x["binary"] == hu_binary for x in rows)

out = Path("/home/cjtai/projects/meihua-structural/src/meihua_structural/_hexagram_data.json")
out.write_text(json.dumps({"trigrams": trig, "hexagrams": rows},
                           ensure_ascii=False, indent=1), encoding="utf-8")
print(f"OK  64 hexagrams + {len(trig)} trigrams -> {out}")
print(f"    bytes={out.stat().st_size}")
print(f"    震為雷 = {rows[50]}")
print(f"    水山蹇 = {rows[38]}")
print(f"    艮為山 = {rows[51]}")
