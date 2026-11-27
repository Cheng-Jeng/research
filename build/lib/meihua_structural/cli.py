"""CLI：起卦、判斷、回測。

    meihua-structural explain --ben 震為雷 --moving-line 5 --season 冬
    meihua-structural score  --record path/to/cast.json
    meihua-structural backtest --ledger path/to/taiex_index.json
    meihua-structural list-hexagrams
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from .hexagram import HEXAGRAMS, Hexagram
from .model import default_model, fit_weights
from .signals import Signals, extract_signals


def _cmd_explain(args: argparse.Namespace) -> int:
    sig = extract_signals(
        ben=args.ben,
        bian=args.bian,
        hu=args.hu,
        moving_line=args.moving_line,
        ti_element=args.ti_element,
        yong_element=args.yong_element,
        season=args.season,
        lunar_month=args.lunar_month,
    )
    pred = default_model().predict(sig)
    if args.json:
        print(json.dumps(pred.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(pred.explain())
    return 0


def _cmd_score(args: argparse.Namespace) -> int:
    """對一個 cast 記錄檔打分。"""
    rec = json.loads(Path(args.record).read_text(encoding="utf-8"))
    hexagram = rec.get("hexagram") or {}
    sig = extract_signals(
        ben=hexagram.get("ben") or hexagram.get("本卦"),
        bian=hexagram.get("bian") or hexagram.get("變卦"),
        hu=hexagram.get("hu") or hexagram.get("互卦"),
        moving_line=hexagram.get("moving_line") or hexagram.get("動爻位"),
        ti_element=hexagram.get("ti_element"),
        yong_element=hexagram.get("yong_element"),
        wang_shuai=hexagram.get("wang_shuai") or hexagram.get("卦氣旺衰"),
    )
    pred = default_model().predict(sig)
    result = rec.get("result") or {}
    actual = result.get("actual_direction")
    match = pred.direction == actual if actual else None

    if args.json:
        print(json.dumps({
            "record": str(args.record),
            "prediction": pred.to_dict(),
            "actual": actual,
            "match": match,
        }, ensure_ascii=False, indent=2))
    else:
        print(pred.explain())
        print(f"實際: {actual}　一致: {match}")
    return 0


def _cmd_backtest(args: argparse.Namespace) -> int:
    """對帳本回測。"""
    ledger = json.loads(Path(args.ledger).read_text(encoding="utf-8"))
    casts: List[Dict[str, Any]] = ledger.get("casts", []) if isinstance(ledger, dict) else ledger
    model = default_model()

    rows = []
    samples = []
    for c in casts:
        hexagram = c.get("hexagram") or {}
        sig = extract_signals(
            ben=hexagram.get("ben") or hexagram.get("本卦"),
            bian=hexagram.get("bian") or hexagram.get("變卦"),
            hu=hexagram.get("hu") or hexagram.get("互卦"),
            moving_line=hexagram.get("moving_line") or hexagram.get("動爻位"),
            ti_element=hexagram.get("ti_element"),
            yong_element=hexagram.get("yong_element"),
            wang_shuai=hexagram.get("wang_shuai") or hexagram.get("卦氣旺衰"),
        )
        if sig.ben is None:
            continue
        pred = model.predict(sig)
        result = c.get("result") or {}
        actual = result.get("actual_direction")
        human = ((c.get("prediction") or {}).get("direction"))
        rows.append({
            "cast_id": c.get("cast_id"),
            "cast_date": c.get("cast_date"),
            "target_date": c.get("target_date"),
            "model": pred.direction,
            "model_score": pred.score,
            "human": human,
            "actual": actual,
            "actual_pct": result.get("actual_pct"),
            "model_match": (pred.direction == actual) if actual else None,
            "human_match": (human == actual) if actual else None,
        })
        if actual in ("漲", "跌"):
            samples.append((sig, actual))

    if not args.json:
        print("=== 結構模型 vs 人工（爻辭字義）回測 ===")
        print(f"  {'cast_id':<24}{'模型':<6}{'人工':<6}{'實際':<6}{'實際%':>8}  模型  人工")
        for r in rows:
            mm = "✅" if r["model_match"] else ("❌" if r["model_match"] is not None else "—")
            hm = "✅" if r["human_match"] else ("❌" if r["human_match"] is not None else "—")
            pct = r["actual_pct"] if r["actual_pct"] is not None else ""
            print(f"  {str(r['cast_id']):<24}{r['model']:<6}{str(r['human']):<6}"
                  f"{str(r['actual']):<6}{str(pct):>8}   {mm}    {hm}")
        scored = [r for r in rows if r["actual"]]
        m_hit = sum(1 for r in scored if r["model_match"])
        h_hit = sum(1 for r in scored if r["human_match"])
        m_abst = sum(1 for r in scored if r["model"] == "中性")
        print()
        print(f"  結構模型 {m_hit}/{len(scored)}（中性 {m_abst} 筆）　人工 {h_hit}/{len(scored)}")
        if len(scored) < 20:
            print("  ⚠️ 樣本 < 20，任何準確率數字都不具統計意義")
    else:
        print(json.dumps({"rows": rows}, ensure_ascii=False, indent=2))

    if args.fit and samples:
        w, trace = fit_weights(samples)
        top = sorted(trace.items(), key=lambda kv: -kv[1])[:5]
        print()
        print(f"=== 權重擬合（樣本 {len(samples)}，⚠️ 小樣本易過擬合）===")
        for k, v in top:
            print(f"  {k:<34} in-sample 準確率 {v:.3f}")
        print(f"  最佳權重: {w.to_dict()}")
    return 0


def _cmd_list_hexagrams(args: argparse.Namespace) -> int:
    for n in sorted(HEXAGRAMS):
        h = HEXAGRAMS[n]
        print(f"  第{n:>2}卦  {h['name']:<10} {h['binary']}  "
              f"上{h['upper']}/下{h['lower']}  宮{h['palace']}  "
              f"先天數{h['xianian_sum']}  {h['element']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="meihua-structural",
        description="梅花易數結構式方向判斷模型（卦序／體用／旺衰，不用爻辭字義）",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("explain", help="解說一卦的結構判斷")
    e.add_argument("--ben", required=True, help="本卦名或序")
    e.add_argument("--bian", help="變卦名或序")
    e.add_argument("--hu", help="互卦名或序")
    e.add_argument("--moving-line", type=int, help="動爻位 1-6")
    e.add_argument("--ti-element", help="體卦五行（自動判定時可省略）")
    e.add_argument("--yong-element", help="用卦五行")
    e.add_argument("--season", choices=["春", "夏", "秋", "冬", "四季末"])
    e.add_argument("--lunar-month", type=int)
    e.add_argument("--json", action="store_true")
    e.set_defaults(func=_cmd_explain)

    s = sub.add_parser("score", help="對一個 cast 記錄檔打分")
    s.add_argument("--record", required=True)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_score)

    b = sub.add_parser("backtest", help="對帳本回測")
    b.add_argument("--ledger", required=True)
    b.add_argument("--fit", action="store_true", help="額外做權重擬合")
    b.add_argument("--json", action="store_true")
    b.set_defaults(func=_cmd_backtest)

    l = sub.add_parser("list-hexagrams", help="列出六十四卦")
    l.set_defaults(func=_cmd_list_hexagrams)
    return p


def main(argv: List[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
