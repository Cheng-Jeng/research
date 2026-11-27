"""meihua-structural: 梅花易數結構式（卦序／體用／旺衰）台股方向判斷模型。

設計原則：**不用爻辭字義推方向**。所有輸入皆為可計算的結構量：
  - 卦序（King Wen 1..64）：變卦序 − 本卦序
  - 體用生克（五行代數）
  - 卦氣旺衰（旺相休囚死，依時令推導）
  - 先天數、互卦序、動爻位

爻辭僅用於撰寫解說文案與行動建議，不參與方向判定。

本套件為獨立實作，五行生剋與旺衰推導規則與
``meihua-yishu`` skill 的 ``scripts/meihua_calc.py`` 一致
（旺相休囚死：當令者旺、令生者相、生令者休、剋令者囚、令剋者死）。
"""

__version__ = "0.1.0"

from .hexagram import (
    HEXAGRAMS,
    TRIGRAMS,
    Hexagram,
    hexagram_by_number,
    hexagram_by_name,
    parse_hexagram_name,
)
from .wuxing import (
    SHENG,
    KE,
    SEASON_ELEMENT,
    WUXING,
    relation,
    wangshuai,
)
from .signals import Signals, extract_signals
from .model import Model, SignalWeight, default_model, predict

__all__ = [
    "HEXAGRAMS",
    "TRIGRAMS",
    "Hexagram",
    "hexagram_by_number",
    "hexagram_by_name",
    "parse_hexagram_name",
    "SHENG",
    "KE",
    "SEASON_ELEMENT",
    "WUXING",
    "relation",
    "wangshuai",
    "Signals",
    "extract_signals",
    "Model",
    "SignalWeight",
    "default_model",
    "predict",
    "__version__",
]
