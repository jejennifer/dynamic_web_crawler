#!/usr/bin/env python3
# newtaipei_bills_scrape.py
# -----------------------------------------------------------
# 抓「新北市議會議案查詢系統」議案內容＋市府回覆，存成兩份 CSV
# -----------------------------------------------------------

import requests, bs4, pandas as pd, sys, time
from typing import Dict, List

BASE = "https://bms.ntp.gov.tw/NewTCAV/BillQuery/BillQuery_Form_Context.aspx?BillNO={}"
HEADERS = {"User-Agent": "Mozilla/5.0"}

# ----------------------------------------
# 1. 下載整頁 HTML
# ----------------------------------------
def fetch_html(bill_no: int) -> bs4.BeautifulSoup:
    url = BASE.format(bill_no)
    for retry in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=10)
            r.raise_for_status()
            return bs4.BeautifulSoup(r.text, "lxml")
        except Exception as e:
            print(f"[{bill_no}] 下載失敗（{e}），重試 {retry + 1}/3")
            time.sleep(1 + retry)
    raise RuntimeError(f"[{bill_no}] 無法下載頁面")

# ----------------------------------------
# 2. 解析議案基本欄位 + 回覆表格
# ----------------------------------------
FIELD_IDS = {
    "meeting"      : "lab_MDSL",
    "examine"      : "lab_Examine",
    "case_no"      : "lab_CaseNO",
    "bill_type"    : "lab_BillType",
    "bill_class"   : "lab_BillClass",
    "provider"     : "lab_Provider",
    "supporter"    : "lab_SupportMan",
    "come_no"      : "lab_ComeNO",
    "come_date"    : "lab_ComeDate",
    "reason"       : "lab_Reason",
    "description"  : "lab_Description",
    "method"       : "lab_Method",
    "one_result"   : "lab_OneResult",
    "exam_result"  : "lab_ExamResult",
    "result"       : "lab_Result",
    "two_result"   : "lab_TwoResult",
    "three_result" : "lab_ThreeResult",
}

def _text(soup: bs4.BeautifulSoup, id_: str) -> str:
    tag = soup.find(id=id_)
    return tag.get_text(" ", strip=True) if tag else ""

def parse_bill(soup: bs4.BeautifulSoup, bill_no: int) -> Dict:
    d = {"bill_no": bill_no}
    d.update({k: _text(soup, v) for k, v in FIELD_IDS.items()})

    # --------------- 市府回覆表格 ----------------
    replies: List[Dict] = []
    for row in soup.select("#dg_Response tr.DataGridCss"):
        cells = row.find_all("span")
        if len(cells) < 4:
            continue
        replies.append({
            "bill_no"     : bill_no,
            "reply_date"  : cells[0].get_text(strip=True),
            "reply_desc"  : cells[1].get_text(strip=True),
            "reply_state" : cells[2].get_text(strip=True),
            "reply_dept"  : cells[3].get_text(strip=True),
        })
    d["replies"] = replies
    return d

# ----------------------------------------
# 3. 主程式：迴圈抓多筆、寫 CSV
# ----------------------------------------
def main(bill_nos):
    bill_rows   = []
    reply_rows  = []

    for no in bill_nos:
        bill_str = str(no).zfill(5)
        print(f"[{bill_str}] 抓取中…", end=" ", flush=True)
        soup = fetch_html(bill_str)
        data = parse_bill(soup, int(bill_str))
        bill_rows.append({k: v for k, v in data.items() if k != "replies"})
        reply_rows.extend(data["replies"])
        print("完成")

    # --- 寫檔 ---
    pd.DataFrame(bill_rows).to_csv("bills.csv",
                                   index=False,
                                   encoding="utf-8-sig")
    pd.DataFrame(reply_rows).to_csv("replies.csv",
                                    index=False,
                                    encoding="utf-8-sig")
    print("\n✅ 已輸出 bills.csv 與 replies.csv")

if __name__ == "__main__":
    if len(sys.argv) == 2 and "-" in sys.argv[1]:    # 例如 100-200
        start, end = map(int, sys.argv[1].split("-"))
        nums = range(start, end + 1)
    elif len(sys.argv) > 1:                          # 個別列出
        nums = [int(x) for x in sys.argv[1:]]
    else:                                            # 不給參數 → 全區間
        nums = range(1, 40000)
        print("（未指定 BillNO；預設抓 1–40000）")
    main(nums)
