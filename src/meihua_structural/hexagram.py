"""六十四卦與八卦的靜態結構資料。

資料由 ``scripts/gen_hexagram_data.py`` 從 ``meihua-yishu`` skill 的
``scripts/meihua_calc.py`` 自動產生（_hexagram_data.json），並做雙向
round-trip 驗證，確保與 skill 完全一致 —— 不手寫卦表。

結構重點：
  - 八卦 binary 為**由下往上**三爻（底爻在左），與起卦計算一致
  - 六十四卦序為 King Wen 序（1..64），與二進位大小**無單調關係**
    （實測單調性 50.2%，即隨機水準）→ 卦序編碼的是八宮八卦進程，
    本身仍是可計算的結構量
  - 每卦由「上卦 + 下卦」唯一決定，六爻二進位亦唯一（0 重複）
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional, Tuple

_DATA_PATH = Path(__file__).with_name("_hexagram_data.json")
with _DATA_PATH.open(encoding="utf-8") as _f:
    _RAW = json.load(_f)

# --- 八卦 ------------------------------------------------------------------
TRIGRAMS: Dict[str, Dict[str, object]] = _RAW["trigrams"]

# binary（由上往下三爻）→ 卦名，供互卦等切片查表
TRIGRAM_BY_BINARY: Dict[str, str] = {
    str(v["binary"]): name for name, v in TRIGRAMS.items()
}

# 自然象 → 八卦（卦名中的天/澤/火/雷/風/水/山/地）
_NATURAL_TO_TRIGRAM = {str(v["natural"]): k for k, v in TRIGRAMS.items()}


@dataclass(frozen=True)
class Hexagram:
    """一卦的結構描述（唯讀）。"""

    number: int
    name: str
    upper: str
    lower: str
    binary: str
    element: str
    palace: int
    xianian_sum: int

    @property
    def upper_element(self) -> str:
        return str(TRIGRAMS[self.upper]["element"])

    @property
    def lower_element(self) -> str:
        return str(TRIGRAMS[self.lower]["element"])

    @property
    def is_pure(self) -> bool:
        """純卦（上下同卦）。"""
        return self.upper == self.lower

    @property
    def yao_count(self) -> int:
        """陽爻數（1=陽, 0=陰）。"""
        return sum(1 for b in self.binary if b == "1")


def _rows() -> Dict[int, Dict[str, object]]:
    return {int(r["number"]): r for r in _RAW["hexagrams"]}


HEXAGRAMS: Dict[int, Dict[str, object]] = _rows()
_BY_NAME = {str(v["name"]): v for v in HEXAGRAMS.values()}


def hexagram_by_number(number: int) -> Optional[Hexagram]:
    h = HEXAGRAMS.get(int(number))
    return Hexagram(**h) if h else None  # type: ignore[arg-type]


def hexagram_by_name(name: str) -> Optional[Hexagram]:
    h = _BY_NAME.get(str(name))
    return Hexagram(**h) if h else None  # type: ignore[arg-type]


@lru_cache(maxsize=128)
def parse_hexagram_name(name: str) -> Optional[Hexagram]:
    """從各種寫法解析出卦物件。

    支援：
      '震為雷' / '水山蹇' / '第51卦' / '震為雷（第51卦）' / '震為雷(51)'
      '艮為山' / '水火既濟（63）'
    """
    if not name:
        return None
    name = str(name).strip()

    m = re.search(r"第\s*(\d+)\s*卦", name)
    if m:
        return hexagram_by_number(int(m.group(1)))

    if name in _BY_NAME:
        return hexagram_by_name(name)

    if "為" in name:
        head = name.split("為")[0].strip()
        if head in TRIGRAMS:
            for v in HEXAGRAMS.values():
                if str(v["name"]) == name:
                    return Hexagram(**v)  # type: ignore[arg-type]
            # 「X為Y」純卦：head 與 name 開頭一致
            for v in HEXAGRAMS.values():
                if v["upper"] == head and v["lower"] == head:
                    return Hexagram(**v)  # type: ignore[arg-type]

    m = re.search(r"[（(]\s*(\d+)\s*[)）]", name)
    if m:
        return hexagram_by_number(int(m.group(1)))

    # 純卦名（如「震為雷」）即使不在表也可由上/下推
    sp = split_name(name)
    if sp:
        up, low = sp
        for v in HEXAGRAMS.values():
            if v["upper"] == up and v["lower"] == low:
                return Hexagram(**v)  # type: ignore[arg-type]
    return None


def split_name(name: str) -> Optional[Tuple[str, str]]:
    """由卦名推出 (上卦, 下卦)。"""
    if not name:
        return None
    core = str(name).strip()
    core = core.replace("（", "").replace("）", "").replace("(", "").replace(")", "")
    core = re.sub(r"第\d+卦", "", core).strip()
    if "為" in core:
        head = core.split("為")[0].strip()
        if head in TRIGRAMS:
            return head, head
    for L in (2, 1):
        a = core[:L]
        rest = core[L:]
        up = a if a in TRIGRAMS else _NATURAL_TO_TRIGRAM.get(a)
        if not up:
            continue
        for L2 in (2, 1):
            b = rest[:L2]
            low = b if b in TRIGRAMS else _NATURAL_TO_TRIGRAM.get(b)
            if low:
                return up, low
    return None
