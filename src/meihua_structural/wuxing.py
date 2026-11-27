"""五行生剋與卦氣旺衰。

規則與 ``meihua-yishu`` skill 的 ``scripts/meihua_calc.py`` **完全一致**
（正典字典，非另創）：

    生：木→火→土→金→水→木
    剋：木→土→水→火→金→木

    旺相休囚死（純推導，不查表）：
      當令者旺、令生者相、生令者休、剋令者囚、令剋者死
"""

from __future__ import annotations

from typing import Dict, Literal

# 正典生剋字典（與 meihua_calc.py 相同）
SHENG: Dict[str, str] = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE: Dict[str, str] = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

WUXING = ("木", "火", "土", "金", "水")

SEASON_ELEMENT: Dict[str, str] = {
    "春": "木", "夏": "火", "秋": "金", "冬": "水", "四季末": "土",
}

# 農曆月份 → 時令（四季末另由日數判定，見 skill meihua_calc.get_season）
_MONTH_SEASON: Dict[int, str] = {
    1: "春", 2: "春", 3: "春", 4: "夏", 5: "夏", 6: "夏",
    7: "秋", 8: "秋", 9: "秋", 10: "冬", 11: "冬", 12: "冬",
}

Relation = Literal["比和", "用生體", "體生用", "體克用", "用克體", "未知"]
Wangshuai = Literal["旺", "相", "休", "囚", "死", "未知"]


def relation(ti_element: str, yong_element: str) -> Relation:
    """體用五行生克關係。

    比和     —— 體用同五行
    用生體   —— 外部生助我方
    體生用   —— 我方耗洩於外部
    體克用   —— 我方制約外部
    用克體   —— 外部制約我方
    """
    if ti_element == yong_element:
        return "比和"
    if SHENG.get(yong_element) == ti_element:
        return "用生體"
    if SHENG.get(ti_element) == yong_element:
        return "體生用"
    if KE.get(ti_element) == yong_element:
        return "體克用"
    if KE.get(yong_element) == ti_element:
        return "用克體"
    return "未知"


def wangshuai(element: str, season: str) -> Wangshuai:
    """某五行在該時令的旺相休囚死。"""
    se = SEASON_ELEMENT.get(season)
    if not se or element not in WUXING:
        return "未知"
    if element == se:
        return "旺"
    if SHENG[se] == element:
        return "相"
    if SHENG[element] == se:
        return "休"
    if KE[element] == se:
        return "囚"
    if KE[se] == element:
        return "死"
    return "未知"


def season_from_lunar_month(month: int) -> str:
    """由農曆月份推時令（不含四季末的日數判定）。"""
    return _MONTH_SEASON.get(int(month), "四季末")


def wangshuai_score(state: str) -> int:
    """旺衰 → 分數：旺/相 = +1，休 = 0，囚/死 = −1。"""
    if state in ("旺", "相"):
        return 1
    if state in ("囚", "死"):
        return -1
    return 0


def relation_score(rel: str) -> int:
    """體用生克 → 分數。

    用生體 +1（外力相助，事易成）
    體克用 +1（我制約外部，可成事）
    用克體 −1（受制於人，事難成）
    體生用 −1（耗洩付出）
    比和   0（和諧順利，但無方向性）
    """
    return {
        "用生體": 1,
        "體克用": 1,
        "用克體": -1,
        "體生用": -1,
        "比和": 0,
        "未知": 0,
    }.get(rel, 0)
