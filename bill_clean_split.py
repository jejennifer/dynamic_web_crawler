import json
import pandas as pd

INPUT  = "word_frequency_area_south.xlsx"     # 原始檔
SHEET  = 0              # 或用名稱
OUTPUT = "word_frequency_area_south_clean.xlsx"  # 輸出檔

# ❶ 讀進來
df = pd.read_excel(INPUT, sheet_name=SHEET)

# ② 把 JSON 字串 → dict
#    如果你的欄位名不是 "raw"，請改成正確欄位
def to_dict(x: str | dict):
    if isinstance(x, dict):
        return x                    # 已經是 dict 就直接回傳
    if isinstance(x, str):
        x = x.strip()
        # 單引號 → 雙引號？用 ast.literal_eval 也行
        return json.loads(x)
    raise ValueError(f"Unsupported type: {type(x)}")

records = df["原始資料"].apply(to_dict)

# ③ 攤平成四欄
extracted = pd.json_normalize(records)   # -> bill_no / reason / description / bill_class

# 🚩 3. 去掉欄位名空白
extracted.rename(columns=lambda c: c.strip(), inplace=True)

# 🚩 4. 清掉每格裡的前導 / 全形 / 不斷行空白
def clean_text(s):
    if isinstance(s, str):
        # 把 U+3000（全形空白）和 U+00A0（NBSP）都拿掉，再做 strip
        return s.translate({0x3000: None, 0x00A0: None}).strip()
    return s

extracted = extracted.applymap(lambda x: clean_text(x))

# 5. 併回去並輸出
out = pd.concat([df.drop(columns=["原始資料"]), extracted], axis=1)

# ① 欄位改名：來源 → 原始資料
out.rename(columns={"來源": "原始資料"}, inplace=True)
# ② 清空欄位內容（這裡用空字串；若想要 NaN 改成 pd.NA）
out["原始資料"] = ""

out.to_excel(OUTPUT, index=False)
print("✅ 已輸出到", OUTPUT)