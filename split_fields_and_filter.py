import pandas as pd
import argparse
import os
import re


def split_column(df, column):
    def splitter(value: str):
        if pd.isna(value):
            return []
        for sep in ["、", "，", ",", ";", " "]:
            if sep in value:
                return [name.strip() for name in value.split(sep) if name.strip()]
        return [value.strip()]
    
    split_lists = df[column].apply(splitter)
    max_len = split_lists.map(len).max()

    for i in range(max_len):
        df[f"{column}{str(i+1).zfill(2)}"] = split_lists.apply(lambda x: x[i] if i < len(x) else "")
    
    df.drop(columns=[column], inplace=True)
    return df

def filter_keywords(df, keywords, search_column):
    # 建立關鍵詞條件：任一 keyword 出現即可
    pattern = "|".join(map(str, keywords))  # regex OR
    return df[df[search_column].fillna("").str.contains(pattern)]

def load_name_area_map(path):
    """讀 Excel / CSV，回傳 {name: area_num} dict"""
    ext = os.path.splitext(path)[1].lower()
    if ext in [".xlsx", ".xls"]:
        mapping_df = pd.read_excel(path)
    else:
        mapping_df = pd.read_csv(path, encoding="utf-8-sig")

    if not {"name", "area"}.issubset(mapping_df.columns):
        raise ValueError("對應表至少需要 'name' 與 'area' 兩欄")
    # 去空白、轉成字典
    return dict(zip(mapping_df["name"].str.strip(), mapping_df["area"]))

def area_nums_for_cols(row, cols, name2area):
    """
    row  : df 的一列
    cols : 該列中屬於同一群組 (provider01, provider02, …) 的姓名欄位名稱 list
    name2area : {姓名: 選區} 對照 dict
    回傳：去重、排序後用「、」連接的選區號碼字串
    """
    areas = {
        str(name2area.get(name.strip()))
        for name in row[cols]
        if isinstance(name, str) and name.strip() and name.strip() in name2area
    }
    areas.discard("None")
    return "、".join(sorted(areas))

def main():
    parser = argparse.ArgumentParser(description="Split multiple name columns and filter by keywords.")
    parser.add_argument("--input", required=True, help="Input CSV file")
    parser.add_argument("--output", required=True, help="Output CSV file")
    parser.add_argument("--columns", nargs="+", required=True, help="Columns to split (e.g. provider supporter)")
    parser.add_argument("--keywords", nargs="*", help="Keywords to filter (e.g. 低碳 永續)")
    parser.add_argument("--search-column", default="reason", help="Column to search keywords in (default: reason)")
    parser.add_argument( "--area-map", help="姓名→選區號碼 對應表 (xlsx / csv)，需含 name, area 兩欄")
    parser.add_argument("--split-by-area", action="store_true", help="Split output into separate CSV files by area number" )

    args = parser.parse_args()

    df = pd.read_csv(args.input, encoding="utf-8-sig")

    # 1. 關鍵字篩選
    if args.keywords:
        df = filter_keywords(df, args.keywords, args.search_column)

    # 2. 拆欄位
    for col in args.columns:
        if col in df.columns:
            df = split_column(df, col)
        else:
            print(f"⚠️ 欄位不存在：{col}，略過。")

    # 3. 加入選區號碼（provider_area_nums / supporter_area_nums …）
    if args.area_map:
        name2area = load_name_area_map(args.area_map)

        for base in args.columns:                                 # e.g. provider, supporter
            name_cols = [c for c in df.columns if re.fullmatch(fr"{base}\d+", c)]
            if not name_cols:
                continue
            df[f"{base}_area_nums"] = df.apply(
                lambda r, cols=name_cols: area_nums_for_cols(r, cols, name2area), axis=1
            )
    else:
        print("⚠️ 未指定 --area-map，將不加入選區號碼欄位。")

    # 4. 輸出：單一檔或分區檔案
    if args.split_by_area:
        # 用 --output 當作資料夾名稱
        output_dir = args.output
        os.makedirs(output_dir, exist_ok=True)

        # 防止已存在同名「檔案」
        if os.path.isfile(output_dir):
            print(f"❌ 錯誤：'{output_dir}' 已經是檔案，不能當資料夾用。請改 --output 名稱或先刪除該檔。")
            return

        # 根據輸入欄位判斷要分哪些 area_num 欄位
        area_columns = [f"{base}_area_nums" for base in args.columns if f"{base}_area_nums" in df.columns]

        if not area_columns:
            print("⚠️ 沒有可用的 area_num 欄位可分區，略過分檔。")
            return

        # 統整所有選區號碼
        all_areas = set()
        for col in area_columns:
            if col in df.columns:
                df[col].dropna().str.split("、").apply(all_areas.update)

        all_areas = {a for a in all_areas if a and a != "None"}

        # 根據選區號碼分檔
        for area in sorted(all_areas):
            area_df = df[
                df[area_columns].apply(
                    lambda row: any(
                        area in (row[col] or "").split("、")
                        for col in area_columns if col in row   
                    ), axis=1
                )
            ]
            output_file = os.path.join(output_dir, f"area_{area}.csv")
            area_df.to_csv(output_file, index=False, encoding="utf-8-sig")
            print(f"Output for area {area}: {output_file}")   
    else:
        # 不分區，直接輸出單一檔
        df.to_csv(args.output, index=False, encoding="utf-8-sig")
        print(f"✅ 已輸出：{args.output}")

if __name__ == "__main__":
    main()