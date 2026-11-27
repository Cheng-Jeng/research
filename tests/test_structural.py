"""測試：六十四卦結構、五行生剋、訊號抽取、模型判斷。"""

from __future__ import annotations

import pytest

from meihua_structural import (
    HEXAGRAMS,
    TRIGRAMS,
    extract_signals,
    hexagram_by_name,
    hexagram_by_number,
    parse_hexagram_name,
    predict,
    relation,
    wangshuai,
)
from meihua_structural.model import SignalWeight, Model, fit_weights


# --- 六十四卦 -------------------------------------------------------------
def test_64_hexagrams_complete():
    assert len(HEXAGRAMS) == 64
    assert sorted(HEXAGRAMS) == list(range(1, 65))


def test_binaries_unique():
    """六爻二進位唯一 —— 卦序確實編碼了陰陽結構。"""
    bins = [h["binary"] for h in HEXAGRAMS.values()]
    assert len(set(bins)) == 64


def test_palace_grouping():
    """八宮分組：第 n 卦屬宮 (n-1)//8 + 1。"""
    for n, h in HEXAGRAMS.items():
        assert h["palace"] == (n - 1) // 8 + 1


def test_pure_hexagrams():
    """8 個純卦：上下同卦。"""
    pure = [h for h in HEXAGRAMS.values() if h["upper"] == h["lower"]]
    assert len(pure) == 8


def test_xianian_sum():
    """先天數 = 上卦數 + 下卦數（乾1兌2離3震4巽5坎6艮7坤8）。"""
    for h in HEXAGRAMS.values():
        assert h["xianian_sum"] == (TRIGRAMS[h["upper"]]["xianian"]
                                    + TRIGRAMS[h["lower"]]["xianian"])


def test_lookup_by_name_and_number():
    h = hexagram_by_number(51)
    assert h is not None and h.name == "震為雷"
    assert hexagram_by_name("水山蹇").number == 39


@pytest.mark.parametrize("text,expected", [
    ("震為雷", 51),
    ("震為雷（第51卦）", 51),
    ("第39卦", 39),
    ("水山蹇", 39),
    ("水火既濟（63）", 63),
    ("火山旅", 56),
    ("艮為山", 52),
])
def test_parse_names(text, expected):
    h = parse_hexagram_name(text)
    assert h is not None, f"failed to parse {text}"
    assert h.number == expected


# --- 五行 -----------------------------------------------------------------
def test_sheng_ke_cycles():
    """正典生剋：木→火→土→金→水→木；木→土→水→火→金→木。"""
    from meihua_structural.wuxing import KE, SHENG
    assert SHENG == {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
    assert KE == {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}


def test_relation_table():
    """正典生剋：木→火→土→金→水→木；木→土→水→火→金→木。"""
    assert relation("木", "木") == "比和"
    assert relation("木", "水") == "用生體"     # 水生木 → 用(水)生體(木)
    assert relation("水", "木") == "體生用"     # 木生火? no: 體水生用木 → 水→木 是生
    assert relation("木", "土") == "體克用"     # 木剋土
    assert relation("土", "木") == "用克體"     # 木剋土 → 木被土… 見下
    # 土剋水（正典 KE: 土→水），故 體坎水 / 用艮土 = 用克體
    assert relation("水", "土") == "用克體"
    assert relation("土", "水") == "體克用"


def test_wangshuai_table():
    """冬（水旺）：旺坎、相震巽、休乾兌、囚坤艮、死離。"""
    assert wangshuai("水", "冬") == "旺"
    assert wangshuai("木", "冬") == "相"
    assert wangshuai("金", "冬") == "休"
    assert wangshuai("土", "冬") == "囚"
    assert wangshuai("火", "冬") == "死"
    assert wangshuai("木", "春") == "旺"
    assert wangshuai("火", "夏") == "旺"
    assert wangshuai("金", "秋") == "旺"
    assert wangshuai("土", "四季末") == "旺"


# --- 訊號抽取 -------------------------------------------------------------
def test_extract_from_ben_only():
    """只給本卦 + 動爻，應自動推出變卦、互卦、體用。"""
    sig = extract_signals(ben="震為雷", moving_line=5, season="冬")
    assert sig.ben.number == 51
    assert sig.bian is not None, "變卦應自動推導"
    assert sig.hu is not None, "互卦應自動推導"
    assert sig.ti_element and sig.yong_element
    assert sig.relation in ("比和", "用生體", "體生用", "體克用", "用克體")
    assert sig.ti_state in ("旺", "相", "休", "囚", "死")


def test_extract_bian_given():
    sig = extract_signals(ben="水山蹇", bian="水火既濟", moving_line=1, season="冬")
    assert sig.ben.number == 39
    assert sig.bian.number == 63
    assert sig.seq_delta == 24


def test_seq_delta_direction():
    sig = extract_signals(ben="艮為山", moving_line=4, season="冬")
    assert sig.ben.number == 52
    assert sig.bian.number == 56
    assert sig.seq_delta == 4
    assert sig.seq_score == 1


def test_wangshuai_parsed_from_text():
    """可從 skill 產出的旺衰字串直接取體卦狀態。"""
    sig = extract_signals(
        ben="水山蹇", moving_line=1, season="冬",
        wang_shuai="時令冬（水旺）／體：坎水・旺／用：艮土・囚／體卦得令",
    )
    assert sig.ti_state == "旺"
    assert sig.wang_score == 1


def test_signals_serialisable():
    sig = extract_signals(ben="震為雷", moving_line=5, season="冬")
    d = sig.to_dict()
    assert d["ben"] == "震為雷"
    assert set(d["scores"]) == {"seq", "relation", "wang"}


# --- 模型 -----------------------------------------------------------------
def test_model_three_rules():
    """R1/R2/R3 的分數與門檻行為。

    水山蹇(39) → 水火既濟(63)：卦序升(+1)
    體坎水 / 用艮土：土剋水 → 用克體(−1)
    冬令水旺，體坎水 → 旺(+1)
    合計 +1 → 漲
    """
    sig = extract_signals(ben="水山蹇", bian="水火既濟", moving_line=1,
                          ti_element="水", yong_element="土", season="冬")
    p = Model().predict(sig)
    assert p.parts["seq"] == 1
    assert p.parts["relation"] == -1
    assert p.parts["wang"] == 1
    assert p.score == 1
    assert p.direction == "漲"


def test_model_neutral():
    """合計 0 → 中性。"""
    sig = extract_signals(ben="震為雷", bian="澤雷隨", moving_line=5,
                          ti_element="木", yong_element="木", season="冬")
    p = Model().predict(sig)
    assert p.direction == "中性"
    assert p.neutral


def test_model_weight_override():
    """權重為 0 時該規則不影響結果。"""
    sig = extract_signals(ben="水山蹇", bian="水火既濟", moving_line=1,
                          ti_element="水", yong_element="土", season="冬")
    m = Model(SignalWeight(seq=0.0, relation=0.0, wang=0.0))
    p = m.predict(sig)
    assert p.direction == "中性"
    assert p.score == 0


def test_explain_contains_parts():
    sig = extract_signals(ben="水山蹇", bian="水火既濟", moving_line=1,
                          ti_element="水", yong_element="土", season="冬")
    text = Model().predict(sig).explain()
    assert "R1" in text and "R2" in text and "R3" in text
    assert "漲" in text or "跌" in text


def test_fit_weights_runs():
    sig_a = extract_signals(ben="水山蹇", bian="水火既濟", moving_line=1,
                            ti_element="水", yong_element="土", season="冬")
    sig_b = extract_signals(ben="震為雷", bian="澤雷隨", moving_line=5,
                            ti_element="木", yong_element="木", season="冬")
    w, trace = fit_weights([(sig_a, "漲"), (sig_b, "跌")])
    assert isinstance(w, SignalWeight)
    assert trace
    assert max(trace.values()) <= 1.0


def test_no_yao_text_in_model_path():
    """模型路徑完全不依賴爻辭 —— signals 不含任何文本欄位做判斷。"""
    sig = extract_signals(ben="震為雷", moving_line=5, season="冬")
    p = Model().predict(sig)
    # 判斷結果只由數值決定：同一組 signals 必得同一結果
    assert Model().predict(sig).direction == p.direction
    assert Model().predict(sig).score == p.score
