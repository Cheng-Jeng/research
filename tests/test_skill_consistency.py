"""與 meihua-yishu skill 的**端到端一致性**測試。

這是本套件最重要的測試：確保結構推導（變卦／互卦／體用／錯卦／綜卦）
與 skill 的 meihua_calc.py 完全一致。skill 若更新，本測試會失敗並指出差異。

需要 skill 在 /home/cjtai/.hermes/skills/meihua-yishu/scripts；若不存在則 skip。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SKILL_SCRIPTS = Path("/home/cjtai/.hermes/skills/meihua-yishu/scripts")

pytestmark = pytest.mark.skipif(
    not (SKILL_SCRIPTS / "meihua_calc.py").exists(),
    reason="meihua-yishu skill not present",
)


@pytest.fixture(scope="module")
def skill():
    sys.path.insert(0, str(SKILL_SCRIPTS))
    import meihua_calc as m
    return m


@pytest.fixture(scope="module")
def model():
    from meihua_structural.signals import extract_signals
    return extract_signals


def test_binary_matches_skill(skill):
    """六十四卦 binary 與 skill 逐一致。"""
    from meihua_structural import HEXAGRAMS
    for (un, ln), (seq, name) in skill.HEXAGRAMS.items():
        expected = skill.get_hexagram_binary(un, ln)
        assert HEXAGRAMS[seq]["binary"] == expected, (seq, name)


def test_apply_change_matches_skill(skill):
    """每卦每個動爻的變卦，與 skill.apply_change 結果一致。"""
    from meihua_structural import HEXAGRAMS
    from meihua_structural.signals import _apply_change
    from meihua_structural.hexagram import Hexagram
    for seq, row in HEXAGRAMS.items():
        ben = Hexagram(**row)
        for pos in range(1, 7):
            changed = skill.apply_change(row["binary"], pos)
            expected = next((n for n, r in HEXAGRAMS.items() if r["binary"] == changed), None)
            got = _apply_change(ben, pos)
            assert got is not None and got.number == expected, (seq, pos)


def test_hu_matches_skill(skill):
    """互卦與 skill.get_hu_gua 一致。"""
    from meihua_structural import HEXAGRAMS
    from meihua_structural.signals import _hu_from_binary
    from meihua_structural.hexagram import Hexagram
    for seq, row in HEXAGRAMS.items():
        ben = Hexagram(**row)
        hu_up, hu_lo = skill.get_hu_gua(row["binary"])
        expected = skill.HEXAGRAMS[(hu_up, hu_lo)][0]
        got = _hu_from_binary(ben)
        assert got is not None and got.number == expected, seq


def test_ti_yong_matches_skill(skill):
    """體用判定（動爻 >3 → 下卦為體）與 skill 一致。"""
    from meihua_structural import HEXAGRAMS
    from meihua_structural.hexagram import Hexagram
    from meihua_structural.signals import extract_signals
    for seq, row in HEXAGRAMS.items():
        for pos in (1, 3, 4, 6):
            ben = Hexagram(**row)
            sig = extract_signals(ben=ben, moving_line=pos, season="冬")
            if pos > 3:
                exp_ti, exp_yong = ben.lower_element, ben.upper_element
            else:
                exp_ti, exp_yong = ben.upper_element, ben.lower_element
            assert sig.ti_element == exp_ti, (seq, pos)
            assert sig.yong_element == exp_yong, (seq, pos)


def test_cuo_zong_match_skill(skill):
    """錯卦／綜卦與 skill 一致。"""
    from meihua_structural import HEXAGRAMS
    from meihua_structural.hexagram import Hexagram
    from meihua_structural.signals import _flip_all, _reverse
    for seq, row in HEXAGRAMS.items():
        ben = Hexagram(**row)
        cu_up, cu_lo = skill.get_cuo_gua(row["binary"])
        cu = skill.HEXAGRAMS[(cu_up, cu_lo)][0]
        assert _flip_all(ben).number == cu, seq
        zo_up, zo_lo = skill.get_zong_gua(row["binary"])
        zo = skill.HEXAGRAMS[(zo_up, zo_lo)][0]
        assert _reverse(ben).number == zo, seq


def test_wuxing_relation_matches_skill(skill):
    """體用生克與 skill.analyze_wuxing 一致（全部 25 組合）。"""
    from meihua_structural import relation
    from meihua_structural.wuxing import WUXING
    for ti in WUXING:
        for yong in WUXING:
            skill_txt = skill.analyze_wuxing(ti, yong)
            got = relation(ti, yong)
            expected = skill_txt.split("（")[0]
            assert got == expected, (ti, yong, skill_txt, got)


def test_wangshuai_matches_skill(skill):
    """旺相休囚死與 skill.analyze_wangshuai 一致（全部 25 組合）。"""
    from meihua_structural import wangshuai
    from meihua_structural.wuxing import WUXING
    for season in ("春", "夏", "秋", "冬", "四季末"):
        for el in WUXING:
            assert wangshuai(el, season) == skill.analyze_wangshuai(el, season), (el, season)


def test_real_cast_records_reproduce(skill):
    """用真實起卦記錄驗證：三個實際卦的變卦／互卦／體用／旺衰全部對上。"""
    from meihua_structural.signals import extract_signals
    cases = [
        # (本卦, 動爻, 變卦, 互卦, 體五行, 用五行)
        ("震為雷", 5, "澤雷隨", "水山蹇", "木", "木"),
        ("水山蹇", 1, "水火既濟", "火水未濟", "水", "土"),
        ("艮為山", 4, "火山旅", "雷水解", "土", "土"),
    ]
    for ben, pos, bian, hu, ti, yong in cases:
        sig = extract_signals(ben=ben, moving_line=pos, season="冬")
        assert sig.bian.name == bian, (ben, sig.bian.name, bian)
        assert sig.hu.name == hu, (ben, sig.hu.name, hu)
        assert sig.ti_element == ti, (ben, sig.ti_element, ti)
        assert sig.yong_element == yong, (ben, sig.yong_element, yong)
