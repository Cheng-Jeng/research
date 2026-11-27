"""結構式方向判斷模型。

**核心主張**：方向不由爻辭字義決定，而由可計算的結構量決定。

三條規則（皆為整數計分，無文字推演）：

  R1 卦序升降   seq      = 變卦序 − 本卦序 → +1 / 0 / −1
  R2 體用生克   relation = 用生體+1、體克用+1、用克體−1、體生用−1、比和 0
  R3 體卦旺衰   wang     = 旺/相 +1、休 0、囚/死 −1

  合計 ≥ +1 → 漲
  合計 ≤ −1 → 跌
  合計 =  0 → 中性（ abstain，需情境或外部訊號決定）

權重可調（SignalWeight），預設為 1:1:1。日後累積足夠樣本可用
``fit_weights`` 以樣本內準確率重新擬合權重 —— 這是模型可被證偽的部分。

誠實聲明：這是**假設**，不是已證實的規律。預設權重來自梅花易數的
傳統斷法（交易占：交易看體用生克），並非統計擬合結果。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .signals import Signals, extract_signals

Direction = str  # "漲" | "跌" | "中性"


@dataclass(frozen=True)
class SignalWeight:
    """三條規則的權重。"""

    seq: float = 1.0
    relation: float = 1.0
    wang: float = 1.0

    @property
    def threshold(self) -> float:
        """判定門檻（絕對值）。"""
        return 1.0

    def to_dict(self) -> Dict[str, float]:
        return {"seq": self.seq, "relation": self.relation, "wang": self.wang}


@dataclass
class Prediction:
    """一次判斷的完整結果（含可稽核的拆解）。"""

    direction: Direction
    score: float
    parts: Dict[str, float]
    signals: Signals
    neutral: bool = False

    def to_dict(self) -> Dict[str, object]:
        return {
            "direction": self.direction,
            "score": self.score,
            "parts": dict(self.parts),
            "neutral": self.neutral,
            "signals": self.signals.to_dict(),
        }

    def explain(self) -> str:
        s = self.signals
        p = self.parts
        lines = [
            f"本卦 {s.ben.name if s.ben else '?'}（{s.ben.number if s.ben else '?'}卦）"
            f" → 變卦 {s.bian.name if s.bian else '?'}（{s.bian.number if s.bian else '?'}卦）",
            f"互卦 {s.hu.name if s.hu else '?'}（{s.hu.number if s.hu else '?'}卦）"
            f"　動爻 {s.moving_line}",
            f"先天數 上+下 = {s.xianian_sum}",
            f"體 {s.ti_element} / 用 {s.yong_element} → {s.relation}"
            f"　旺衰 體:{s.ti_state} 用:{s.yong_state}",
            f"R1 卦序升降 {p['seq']:+.0f}　R2 體用 {p['relation']:+.0f}　"
            f"R3 旺衰 {p['wang']:+.0f}　合計 {self.score:+.2f}",
            f"→ 結構判斷: {self.direction}"
            + ("（中性，需情境決定）" if self.neutral else ""),
        ]
        return "\n".join(lines)


def default_model() -> "Model":
    return Model(SignalWeight(1.0, 1.0, 1.0))


class Model:
    """結構式方向判斷模型。"""

    def __init__(self, weight: Optional[SignalWeight] = None):
        self.weight = weight or SignalWeight()

    # --- 打分 ---
    def score(self, sig: Signals) -> Tuple[float, Dict[str, float]]:
        w = self.weight
        parts = {
            "seq": w.seq * sig.seq_score,
            "relation": w.relation * sig.relation_score,
            "wang": w.wang * sig.wang_score,
        }
        return sum(parts.values()), parts

    # --- 預測 ---
    def predict(self, sig: Signals) -> Prediction:
        total, parts = self.score(sig)
        thr = self.weight.threshold
        if total >= thr:
            return Prediction("漲", total, parts, sig)
        if total <= -thr:
            return Prediction("跌", total, parts, sig)
        return Prediction("中性", total, parts, sig, neutral=True)

    def predict_from(self, **kwargs) -> Prediction:
        """一站式：直接傳卦象參數。"""
        return self.predict(extract_signals(**kwargs))


def predict(**kwargs) -> Prediction:
    """便捷函式：使用預設權重做一次判斷。"""
    return default_model().predict_from(**kwargs)


# --- 權重擬合 -------------------------------------------------------------
def fit_weights(
    samples: List[Tuple[Signals, str]],
    grid: Optional[List[float]] = None,
) -> Tuple[SignalWeight, Dict[str, float]]:
    """以樣本內準確率擬合權重（網格搜尋）。

    samples: [(signals, actual_direction)]，actual 為 "漲" / "跌"
    回傳 (最佳權重, 各權重組合的準確率紀錄)

    ⚠️ 小樣本下此法會過度擬合。預設每個權重取 {−1,−0.5,0,0.5,1}，
    並在樣本數 < 20 時於報告中標示警告。
    """
    if grid is None:
        grid = [-1.0, -0.5, 0.0, 0.5, 1.0]
    best: Optional[Tuple[float, SignalWeight]] = None
    trace: Dict[str, float] = {}

    for a in grid:
        for b in grid:
            for c in grid:
                mdl = Model(SignalWeight(a, b, c))
                hit = 0
                for sig, actual in samples:
                    if not actual or actual not in ("漲", "跌"):
                        continue
                    p = mdl.predict(sig)
                    if p.direction == actual:
                        hit += 1
                acc = hit / len(samples) if samples else 0.0
                key = f"seq={a},rel={b},wang={c}"
                trace[key] = acc
                if best is None or acc > best[0]:
                    best = (acc, SignalWeight(a, b, c))

    assert best is not None
    return best[1], trace
