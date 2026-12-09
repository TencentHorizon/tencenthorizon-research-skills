#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
调研统计工作簿预处理
适用于含「封面」「原始数据」等多个工作表、表头有合并单元格或两行表头的统计 Excel。

步骤：
  1. 删除「封面」「原始数据」等非统计 sheet，只保留「数据统计」sheet
  2. 拆分第 1 行表头的合并单元格，把原值填充到拆分后的每一格
  3. 若存在第 2 行表头：两行表头用 " - " 拼成一行（第 2 行为空则保留第 1 行），然后删除第 2 行。
     第 1 行以「生成时间」开头的格子只是表格说明，不拼进列名，直接用第 2 行（如「问题内容」「问题选项」）
  4. 拆分 A 列（题目列）的合并单元格，把题目填充到每一行

原文件不修改，结果另存为 <源文件名>_预处理.xlsx（同目录）。

用法（在技能文件夹根目录执行）：
  python3 scripts/preprocess.py <统计表.xlsx> [-o <输出.xlsx>] [--sheet <统计工作表名或序号>]
"""

import argparse
import os
import sys

import openpyxl

DROP_SHEETS = ("封面", "原始数据")
STAT_SHEET_HINTS = ("数据统计", "统计数据", "统计")


def pick_stat_sheet(wb, prefer=None):
    """选出要保留的统计 sheet。prefer 可以是工作表名，也可以是从 0 开始的序号"""
    if prefer is not None and str(prefer) != "":
        prefer = str(prefer)
        if prefer in wb.sheetnames:
            return wb[prefer]
        if prefer.isdigit():
            idx = int(prefer)
            if idx < len(wb.sheetnames):
                return wb.worksheets[idx]
            sys.exit(f"工作表序号 {idx} 超出范围（共 {len(wb.sheetnames)} 个，序号从 0 开始），可用: {wb.sheetnames}")
        sys.exit(f"找不到工作表 '{prefer}'，可用: {wb.sheetnames}")
    for hint in STAT_SHEET_HINTS:
        for name in wb.sheetnames:
            if hint in name:
                return wb[name]
    rest = [n for n in wb.sheetnames if n not in DROP_SHEETS]
    if len(rest) == 1:
        return wb[rest[0]]
    sys.exit(f"无法确定统计 sheet，请用 --sheet 指定。可用: {wb.sheetnames}")


def needs_preprocess(path) -> bool:
    """判断是否需要预处理（含封面/原始数据 sheet，或表头有合并单元格）"""
    if not path.lower().endswith(".xlsx"):
        return False
    try:
        wb = openpyxl.load_workbook(path, read_only=False)
    except Exception:
        return False  # 打不开的文件交给后续读取步骤报错
    if any(n in wb.sheetnames for n in DROP_SHEETS):
        return True
    ws = wb.worksheets[0]
    return any(r.min_row <= 2 for r in ws.merged_cells.ranges)


def preprocess(src, out=None, sheet=None, verbose=True):
    log = (lambda m: print(m, file=sys.stderr)) if verbose else (lambda m: None)
    wb = openpyxl.load_workbook(src)
    ws = pick_stat_sheet(wb, sheet)

    # ---- 1. 删除其他 sheet
    removed = [n for n in wb.sheetnames if n != ws.title]
    for n in removed:
        del wb[n]
    wb.active = 0

    last_col = ws.max_column
    while last_col > 1 and ws.cell(1, last_col).value in (None, "") and not any(
        r.min_row == 1 and r.min_col <= last_col <= r.max_col for r in ws.merged_cells.ranges
    ):
        last_col -= 1

    # ---- 2. 拆分第 1 行表头合并单元格并填充
    header_merges = [r for r in list(ws.merged_cells.ranges) if r.min_row == 1]
    for r in header_merges:
        val = ws.cell(r.min_row, r.min_col).value
        ws.unmerge_cells(str(r))
        for row in range(r.min_row, r.max_row + 1):
            for col in range(r.min_col, r.max_col + 1):
                ws.cell(row, col).value = val

    # ---- 4（先做）. 拆分 A 列合并单元格（在删行之前做，避免合并区域错位）
    a_merges = [r for r in list(ws.merged_cells.ranges) if r.min_col == 1 and r.min_row >= 2]
    for r in a_merges:
        val = ws.cell(r.min_row, r.min_col).value
        ws.unmerge_cells(str(r))
        for row in range(r.min_row, r.max_row + 1):
            for col in range(r.min_col, r.max_col + 1):
                ws.cell(row, col).value = val

    # ---- 3. 合并双表头
    row2_vals = [ws.cell(2, c).value for c in range(1, last_col + 1)]
    has_second = any(v not in (None, "") for v in row2_vals)
    if has_second:
        for r in [r for r in list(ws.merged_cells.ranges) if r.min_row <= 2 <= r.max_row]:
            ws.unmerge_cells(str(r))
        for c in range(1, last_col + 1):
            h1 = ws.cell(1, c).value
            h2 = ws.cell(2, c).value
            if h2 not in (None, ""):
                if h1 in (None, "") or str(h1).strip().startswith("生成时间"):
                    ws.cell(1, c).value = h2
                else:
                    ws.cell(1, c).value = f"{h1} - {h2}"
        ws.delete_rows(2)

    if out is None:
        stem, _ = os.path.splitext(src)
        out = f"{stem}_预处理.xlsx"
    wb.save(out)

    log(f"[预处理] 保留 sheet「{ws.title}」，删除 {removed}")
    log(f"[预处理] 拆分表头合并 {len(header_merges)} 个；"
        f"{'合并双表头并删除第 2 行；' if has_second else '无第 2 行表头；'}"
        f"拆分 A 列合并 {len(a_merges)} 个")
    log(f"[预处理] 已保存: {out}")
    return out


def main():
    ap = argparse.ArgumentParser(description="调研统计工作簿预处理（拆合并单元格、合并双表头）")
    ap.add_argument("excel")
    ap.add_argument("-o", "--output")
    ap.add_argument("--sheet", help="要保留的统计工作表名或序号（从 0 开始，默认自动识别「数据统计」）")
    a = ap.parse_args()
    if not os.path.isfile(a.excel):
        sys.exit(f"文件不存在: {a.excel}")
    if not a.excel.lower().endswith(".xlsx"):
        sys.exit("预处理只支持 .xlsx 文件")
    print(preprocess(a.excel, a.output, a.sheet))


if __name__ == "__main__":
    main()
