# meihua-structural

**梅花易數結構式（卦序／體用／旺衰）台股方向判斷模型**

> 卦象判斷不是字義。所有輸入皆為可計算的結構量；爻辭只用於撰寫解說文案與行動建議，不參與方向判定。

---

## 為什麼是「結構」而不是「字義」

LLM 讀爻辭會做**語意匹配**——把「震往來厲」聯想到「震盪」、把「震為雷」聯想到「動」。
這是修辭推演，不是梅花易數。

梅花易數本來就是**數**的學問（邵雍以數起卦），所以它恰好適合用程式做。
本套件把方向判斷還原成三條整數計分規則：

| 規則 | 內容 | 分數 |
|---|---|---|
| **R1 卦序升降** | 變卦序 − 本卦序 | 升 +1 / 同 0 / 降 −1 |
| **R2 體用生克** | 用生體 / 體克用 / 比和 / 用克體 / 體生用 | +1 / +1 / 0 / −1 / −1 |
| **R3 體卦旺衰** | 旺·相 / 休 / 囚·死 | +1 / 0 / −1 |

合計 **≥ +1 → 漲**，**≤ −1 → 跌**，**= 0 → 中性**（abstain，需情境或外部訊號決定）。

權重可調（`SignalWeight`），並提供 `fit_weights()` 以樣本內準確率重新擬合 ——
這是模型可被**證偽**的部分。

---

## 結構量的實作驗證

模型不是憑空設計的；六十四卦的結構本身可被程式驗證：

```
64/64 卦「名稱 → 六爻二進位」唯一解析，重複 0 組
八宮分組完美對稱：1-8 乾宮 / 9-16 兌宮 / 17-24 離宮 / 25-32 震宮 …
二進位值與卦序單調性：2026/4032 = 50.2%（隨機水平）
```

**50.2% 是關鍵數字**：它證明卦序**不是**二進位大小的排序（那是另一套排列法），
卦序編碼的是**八宮八卦的進程**——同樣是系統性的、可計算的結構量，而非文學修辭。

---

## 安裝

```bash
pip install -e .
```

無第三方依賴（僅標準庫）。Python ≥ 3.9。

---

## 使用

### CLI

```bash
# 解說一卦的結構判斷
meihua-structural explain --ben 艮為山 --moving-line 4 --season 冬
```

```
本卦 艮為山（52卦） → 變卦 火山旅（56卦）
互卦 雷水解（40卦）　動爻 4
先天數 上+下 = 14
體 土 / 用 土 → 比和　旺衰 體:囚 用:囚
R1 卦序升降 +1　R2 體用 +0　R3 旺衰 -1　合計 +0.00
→ 結構判斷: 中性（中性，需情境決定）
```

```bash
# 對帳本回測（比較結構模型 vs 人工爻辭判斷）
meihua-structural backtest --ledger records/taiex_index.json --fit

# 對單一 cast 記錄打分
meihua-structural score --record records/taiex_20261126.json

# 列出六十四卦
meihua-structural list-hexagrams
```

### Python API

```python
from meihua_structural import extract_signals, default_model

sig = extract_signals(ben="水山蹇", moving_line=1, season="冬")
pred = default_model().predict(sig)

print(pred.direction)        # '漲'
print(pred.parts)            # {'seq': 1.0, 'relation': -1.0, 'wang': 1.0}
print(pred.explain())
```

---

## 設計原則

1. **方向不由爻辭決定。** 模型路徑完全不觸及爻辭文本；同一組 signals 必得同一結果。
2. **中性就是中性。** 合計 0 時 abstain，不硬掰方向。
3. **規則可稽核。** 每次判斷輸出 `parts`（各規則分數）與完整 signals，可逐項覆核。
4. **與上游實作一致。** 五行生剋、旺相休囚死、變卦／互卦／錯卦／綜卦推導，
   與 `meihua-yishu` skill 的 `meihua_calc.py` **逐項一致**，並由
   `tests/test_skill_consistency.py` 自動驗證（skill 更新時測試會失敗並指出差異）。
5. **誠實統計。** 樣本 < 20 時 CLI 明確標示「任何準確率數字都不具統計意義」。

---

## 資料來源與產生方式

`src/meihua_structural/_hexagram_data.json` 由 `scripts/gen_hexagram_data.py`
從 `meihua-yishu` skill 的 `meihua_calc.py` **自動生成**，並做雙向 round-trip 驗證：

- 每卦 binary 與 skill 的 `get_hexagram_binary()` 逐一致
- 每卦 × 每個動爻的變卦與 skill 的 `apply_change()` 一致
- 每卦互卦與 skill 的 `get_hu_gua()` 一致
- 體用判定（動爻 >3 → 下卦為體）與 skill 一致
- 錯卦／綜卦與 skill 一致
- 全部 25 組五行生剋、旺相休囚死與 skill 一致

不手寫卦表，避免抄錄錯誤。

---

## 測試

```bash
pip install pytest
pytest -q          # 35 passed
```

`tests/test_skill_consistency.py` 會比對本機的 `meihua-yishu` skill；
skill 不存在時自動 skip。

---

## 目前的實證結果（誠實版）

初期樣本極少，**不足以證明模型有效**：

```
cast_id                 模型    人工(爻辭)  實際       實際%   模型  人工
2026-11-25_2026-11-25   中性    漲          跌         -4.8    ❌    ❌
2026-11-25_2026-11-26   漲      跌          漲          2.5    ✅    ❌
2026-11-26_2026-11-27   中性    跌          （待驗證）        —     —
```

結構模型 1/2，人工（爻辭字義）0/2。**樣本 < 20，任何準確率數字都不具統計意義。**

注意卦象**型態**命中率明顯高於方向命中率：
「震為雷」預測的 9.00% 振幅（開盤即最高、全天單邊下殺）完全命中。
型態可預測、方向不可預測 —— 這本身就是一個值得記錄的結論。

模型設計的目標是讓這個問題**可被檢驗**，而不是給出好看的數字。

---

## 授權

MIT
