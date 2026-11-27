"""從卦象抽取**可計算的結構訊號**。

所有欄位皆為數值或生剋關係，**不含任何爻辭字義**。

抽取流程（與 meihua_calc.py 的起卦結果對接）：
  1. 由卦名解析出六十四卦（number / upper / lower / binary）
  2. 動爻 → 體卦（動爻所在之卦）、用卦（另一卦）
  3. 體用五行 → 生剋關係
  4. 時令 → 體卦旺相休囚死
  5. 變卦（動爻陰陽翻轉）→ 卦序差
  6. 互卦（2,3,4 爻 / 3,4,5 爻）→ 過程序
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from .hexagram import (
    HEXAGRAMS,
    TRIGRAM_BY_BINARY,
    TRIGRAMS,
    Hexagram,
    parse_hexagram_name,
)
from .wuxing import (
    relation,
    relation_score,
    season_from_lunar_month,
    wangshuai,
    wangshuai_score,
)


@dataclass
class Signals:
    """一卦的全部結構訊號。"""

    ben: Optional[Hexagram] = None
    bian: Optional[Hexagram] = None
    hu: Optional[Hexagram] = None
    cuo: Optional[Hexagram] = None
    zong: Optional[Hexagram] = None

    moving_line: Optional[int] = None
    ti_element: Optional[str] = None
    yong_element: Optional[str] = None
    relation: Optional[str] = None
    ti_state: Optional[str] = None
    yong_state: Optional[str] = None
    season: Optional[str] = None

    extra: Dict[str, Any] = field(default_factory=dict)

    # --- 衍生結構量 ---
    @property
    def seq_delta(self) -> Optional[int]:
        """變卦序 − 本卦序。None 表示缺少變卦。"""
        if self.ben and self.bian:
            return self.bian.number - self.ben.number
        return None

    @property
    def hu_seq_delta(self) -> Optional[int]:
        """互卦序 − 本卦序（過程相對起點的位移）。"""
        if self.ben and self.hu:
            return self.hu.number - self.ben.number
        return None

    @property
    def xianian_sum(self) -> Optional[int]:
        return self.ben.xianian_sum if self.ben else None

    @property
    def relation_score(self) -> int:
        return relation_score(self.relation or "未知")

    @property
    def wang_score(self) -> int:
        return wangshuai_score(self.ti_state or "未知")

    @property
    def seq_score(self) -> int:
        """卦序升降 → 分數。升 +1、降 −1、同序 0。"""
        d = self.seq_delta
        if d is None:
            return 0
        return 1 if d > 0 else (-1 if d < 0 else 0)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ben": self.ben.name if self.ben else None,
            "ben_num": self.ben.number if self.ben else None,
            "bian": self.bian.name if self.bian else None,
            "bian_num": self.bian.number if self.bian else None,
            "hu": self.hu.name if self.hu else None,
            "hu_num": self.hu.number if self.hu else None,
            "moving_line": self.moving_line,
            "ti_element": self.ti_element,
            "yong_element": self.yong_element,
            "relation": self.relation,
            "ti_state": self.ti_state,
            "yong_state": self.yong_state,
            "season": self.season,
            "seq_delta": self.seq_delta,
            "hu_seq_delta": self.hu_seq_delta,
            "xianian_sum": self.xianian_sum,
            "scores": {
                "seq": self.seq_score,
                "relation": self.relation_score,
                "wang": self.wang_score,
            },
        }


# --- 卦名 → 卦 的容錯解析 -----------------------------------------------
def _resolve(name: Any) -> Optional[Hexagram]:
    if name is None:
        return None
    if isinstance(name, Hexagram):
        return name
    if isinstance(name, int):
        h = HEXAGRAMS.get(name)
        return Hexagram(**h) if h else None  # type: ignore[arg-type]
    return parse_hexagram_name(str(name))


def _apply_change(ben: Hexagram, moving_line: int) -> Optional[Hexagram]:
    """動爻陰陽翻轉 → 變卦。

    與 meihua_calc.apply_change 同慣例：binary 字串 index 0 = 上爻，
    而動爻位由下往上數（1..6），故 index = 6 - yao_position。
    """
    bits = list(ben.binary)
    index = 6 - moving_line
    if not (0 <= index < 6):
        return None
    bits[index] = "0" if bits[index] == "1" else "1"
    flipped = "".join(bits)
    for v in HEXAGRAMS.values():
        if v["binary"] == flipped:
            return Hexagram(**v)  # type: ignore[arg-type]
    return None


def _hu_from_binary(ben: Hexagram) -> Optional[Hexagram]:
    """互卦：上互 = 爻3,4,5；下互 = 爻2,3,4。

    與 meihua_calc.get_hu_gua 同切片慣例：binary 字串 index 0 = 上爻，
    故 binary[1:4] = 爻5,4,3 = 上互，binary[2:5] = 爻4,3,2 = 下互；
    互卦 binary = 上互三爻 + 下互三爻。
    """
    b = ben.binary  # index 0 = 上爻
    upper_trig = TRIGRAM_BY_BINARY[b[1:4]]   # 上互（爻3,4,5）
    lower_trig = TRIGRAM_BY_BINARY[b[2:5]]   # 下互（爻2,3,4）
    target = TRIGRAMS[upper_trig]["binary"] + TRIGRAMS[lower_trig]["binary"]
    for v in HEXAGRAMS.values():
        if v["binary"] == target:
            return Hexagram(**v)  # type: ignore[arg-type]
    return None


def _flip_all(ben: Hexagram) -> Optional[Hexagram]:
    """錯卦：六爻全反。"""
    target = "".join("0" if c == "1" else "1" for c in ben.binary)
    for v in HEXAGRAMS.values():
        if v["binary"] == target:
            return Hexagram(**v)  # type: ignore[arg-type]
    return None


def _reverse(ben: Hexagram) -> Optional[Hexagram]:
    """綜卦：整卦上下翻轉。"""
    target = ben.binary[::-1]
    for v in HEXAGRAMS.values():
        if v["binary"] == target:
            return Hexagram(**v)  # type: ignore[arg-type]
    return None


def extract_signals(
    *,
    ben: Any = None,
    bian: Any = None,
    hu: Any = None,
    moving_line: Optional[int] = None,
    ti_element: Optional[str] = None,
    yong_element: Optional[str] = None,
    season: Optional[str] = None,
    lunar_month: Optional[int] = None,
    wang_shuai: Optional[str] = None,
    **extra: Any,
) -> Signals:
    """從卦象資料抽出結構訊號。

    參數接受多樣輸入形式（卦名 / 卦序 / Hexagram），盡量容忍不同來源。

    體用判定：動爻位於下卦 → 體卦 = 下卦、用卦 = 上卦；反之亦然
    （梅花易數通則：動爻所在之卦為「用」，不動者為「體」。
    本實作採用此通則，並允許由呼叫端直接指定 ti/yong 以覆寫。）
    """
    ben_h = _resolve(ben)
    bian_h = _resolve(bian)
    hu_h = _resolve(hu)

    sig = Signals(ben=ben_h, bian=bian_h, hu=hu_h, extra=dict(extra))

    if moving_line is None:
        ml = extra.get("moving_line")
        if ml is not None:
            try:
                moving_line = int(ml)
            except (TypeError, ValueError):
                moving_line = None
    sig.moving_line = moving_line

    if ben_h and moving_line:
        if bian_h is None:
            sig.bian = _apply_change(ben_h, moving_line)
        # 互卦：乾/坤 六爻皆同，互卦得自身無所取象 → 改從變卦取互
        hu_source = ben_h
        if ben_h.binary in ("111111", "000000") and sig.bian is not None:
            hu_source = sig.bian
        if hu_h is None:
            sig.hu = _hu_from_binary(hu_source)
        sig.cuo = _flip_all(ben_h)
        sig.zong = _reverse(ben_h)

    # --- 體用 ---
    if ti_element is None or yong_element is None:
        if ben_h and moving_line:
            # 與 meihua_calc 同慣例：動爻在上卦(>3)則下卦為體，
            # 動爻在下卦(<=3)則上卦為體
            if moving_line > 3:
                ti_default = ben_h.lower_element
                yong_default = ben_h.upper_element
            else:
                ti_default = ben_h.upper_element
                yong_default = ben_h.lower_element
            ti_element = ti_element or ti_default
            yong_element = yong_element or yong_default

    sig.ti_element = ti_element
    sig.yong_element = yong_element
    if ti_element and yong_element:
        sig.relation = relation(ti_element, yong_element)

    # --- 時令與旺衰 ---
    if season is None and lunar_month is not None:
        season = season_from_lunar_month(lunar_month)
    sig.season = season
    if season and ti_element:
        sig.ti_state = wangshuai(ti_element, season)
    if season and yong_element:
        sig.yong_state = wangshuai(yong_element, season)

    # 允許直接傳入既有的旺衰字串（例如 skill 產出的「體卦旺衰」欄位）
    if wang_shuai and ti_element:
        st = _parse_wangshuai(wang_shuai)
        if st:
            sig.ti_state = st

    return sig


def _parse_wangshuai(text: str) -> Optional[str]:
    """從「時令冬（水旺）／體：坎水・旺／用：艮土・囚／體卦得令」中取出體卦狀態。"""
    for part in str(text).split("／"):
        p = part.strip()
        if p.startswith("體") and "：" in p:
            for st in ("旺", "相", "休", "囚", "死"):
                if p.endswith(st) or f"・{st}" in p:
                    return st
    return None
