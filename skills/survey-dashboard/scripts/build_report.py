#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
调研数据可视化报告生成器
--------------------------------
输入：调研统计表 Excel（.xlsx）
输出：单个自包含 HTML 文件（数据已内联，双击即开，无需联网、无需服务器）

数据格式约定：
  第 1 列 = 题目
  第 2 列 = 选项
  第 3 列 = 样本量或附加信息
  第 4 列 起 = 各分组/人群的百分比数据列（可分析列）
  表头中的「参与人数」会自动替换为「整体」
  每题可有一行「总体」（各列人数）和一行「平均分」（各列平均值），看板会分别识别

用法（在技能文件夹根目录执行）：
  python3 scripts/build_report.py <统计表.xlsx>
  python3 scripts/build_report.py <统计表.xlsx> -o <输出.html>
  python3 scripts/build_report.py <统计表.xlsx> --sheet <工作表名或序号>
  python3 scripts/build_report.py <统计表.xlsx> --title "<浏览器标题>"
  只使用 assets/vendor/ 下的离线依赖，缺失时直接报错。
"""

import argparse
import base64
import datetime as dt
import json
import html as html_lib
import os
import re
import sys

try:
    import openpyxl
except ImportError:
    sys.exit("缺少依赖 openpyxl，请先安装： pip install openpyxl")

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(SKILL_DIR, "assets", "app")
VENDOR_DIR = os.path.join(SKILL_DIR, "assets", "vendor")

# 模块拼接顺序（main.js 必须最后，它负责实例化）
BUNDLE_ORDER = [
    "fileHandler.js",
    "dataAnalyzer.js",
    "chartRenderer.js",
    "tableRenderer.js",
    "intelligentAnalyzer.js",
    "main.js",
]

# 只内联 assets/vendor/ 下的离线依赖，缺文件直接报错，不回退到网络。
CDN_MAP = [
    ('<script src="../vendor/tailwind.min.js"></script>', "tailwind.min.js", "script"),
    ('<script src="../vendor/xlsx.full.min.js"></script>', "xlsx.full.min.js", "script"),
    ('<script src="../vendor/echarts.min.js"></script>', "echarts.min.js", "script"),
    ('<link rel="stylesheet" href="../vendor/fontawesome-all.min.css">', "fontawesome-all.min.css", "style"),
]

def log(msg):
    print(msg, file=sys.stderr)


# ---------------------------------------------------------------- 读取 Excel
def percent_decimals(number_format: str) -> int:
    """从 Excel 数字格式（如 '0.0%'）推断百分比小数位"""
    m = re.search(r"0\.(\d+)%", number_format or "")
    return len(m.group(1)) if m else 2


def cell_to_text(cell) -> str:
    """把单元格转为文本，尽量还原 Excel 的显示值（对齐 SheetJS raw:false 行为）"""
    v = cell.value
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)):
        nf = cell.number_format or ""
        if "%" in nf:  # 百分比格式 -> "12.3%"
            d = percent_decimals(nf)
            return f"{round(v * 100, d)}%"
        if isinstance(v, float):
            if v != v or v in (float("inf"), float("-inf")):
                return ""
            m = re.fullmatch(r"#?,?#*0(?:\.(0+))?", nf.strip())
            if m:  # 按 Excel 数字格式（如 '0' / '0.00'）取位，加权数据不再显示长小数
                d = len(m.group(1) or "")
                return str(int(round(v))) if d == 0 else f"{v:.{d}f}"
            if v.is_integer():
                return str(int(v))
            return str(round(v, 6))
        return str(v)
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


def normalize_header(h):
    """表头清理：「参与人数」替换为「整体」，去掉双表头拼接留下的「生成时间：… - 」前缀"""
    if not isinstance(h, str):
        return h
    h = re.sub(r"^生成时间[:：].*?\s-\s", "", h)
    return h.replace("参与人数", "整体")


def open_workbook(path, **kwargs):
    """打开 xlsx，文件损坏或不是 xlsx 时给出可读的报错"""
    try:
        return openpyxl.load_workbook(path, **kwargs)
    except Exception as e:  # openpyxl 对损坏文件会抛出多种异常
        sys.exit(f"无法读取 Excel 文件 {path}：{e.__class__.__name__}。请确认它是有效的 .xlsx 文件")


def read_excel(path: str, sheet=None):
    """返回 (headers, rows-as-dicts, sheet_name)"""
    if not os.path.exists(path):
        sys.exit(f"文件不存在: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xls":
        sys.exit("不支持旧版 .xls 格式，请在 Excel 中另存为 .xlsx 后重试")
    if ext == ".csv":
        return read_csv(path)

    wb = open_workbook(path, data_only=True)
    if sheet is None:
        ws = wb.worksheets[0]
    elif str(sheet) in wb.sheetnames:
        ws = wb[str(sheet)]
    elif isinstance(sheet, int) or (isinstance(sheet, str) and sheet.isdigit()):
        idx = int(sheet)
        if idx >= len(wb.worksheets):
            sys.exit(f"工作表序号 {idx} 超出范围（共 {len(wb.worksheets)} 个，序号从 0 开始），可用工作表: {wb.sheetnames}")
        ws = wb.worksheets[idx]
    else:
        sys.exit(f"找不到工作表 '{sheet}'，可用工作表: {wb.sheetnames}")

    grid = []
    for row in ws.iter_rows():
        grid.append([cell_to_text(c) for c in row])
    grid = [r for r in grid if any(c != "" for c in r)]
    if not grid:
        sys.exit("工作表为空")

    headers = [normalize_header(h) for h in grid[0]]
    # 表头去重，避免空表头导致列丢失
    seen = {}
    fixed = []
    for i, h in enumerate(headers):
        name = h if h not in (None, "") else f"列{i + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 0
        fixed.append(name)
    headers = fixed

    records = []
    for r in grid[1:]:
        obj = {}
        for i, h in enumerate(headers):
            obj[h] = r[i] if i < len(r) else ""
        if any(str(v) != "" for v in obj.values()):
            records.append(obj)
    return headers, records, ws.title


def read_csv(path: str):
    import csv

    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        grid = [row for row in csv.reader(f)]
    grid = [r for r in grid if any(c.strip() != "" for c in r)]
    if not grid:
        sys.exit("CSV 为空")
    headers = [normalize_header(h) for h in grid[0]]
    records = [dict(zip(headers, r + [""] * (len(headers) - len(r)))) for r in grid[1:]]
    return headers, records, "CSV"


# ---------------------------------------------------------------- 资源内联
def read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def js_for_inline(src: str) -> str:
    """避免 JS 中出现 </script> 提前闭合标签"""
    return src.replace("</script>", "<\\/script>")


def build_bundle() -> str:
    """按依赖顺序拼接 ES 模块，去掉 import/export，得到可在单文件中运行的代码"""
    parts = []
    for name in BUNDLE_ORDER:
        src = read_text(os.path.join(APP_DIR, name))
        src = re.sub(r"^\s*import\s+[^;]+;\s*$", "", src, flags=re.M)
        src = re.sub(r"^export\s+", "", src, flags=re.M)
        parts.append(f"/* ===== {name} ===== */\n{src}")
    return js_for_inline("\n".join(parts))


def load_fa_css() -> str:
    """内联 FontAwesome CSS，并把 solid 字体转 base64（页面只用 fas 图标）"""
    css = read_text(os.path.join(VENDOR_DIR, "fontawesome-all.min.css"))
    font_path = os.path.join(VENDOR_DIR, "fa-solid-900.woff2")
    if os.path.exists(font_path):
        with open(font_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        data_uri = f"data:font/woff2;base64,{b64}"
        css = re.sub(
            r"\.\./webfonts/fa-solid-900\.woff2\??[^\)\"']*", data_uri, css
        )
        css = re.sub(
            r"url\(\s*['\"]?\.\./webfonts/fa-solid-900\.ttf[^)]*\)", "none", css
        )
    # 页面只用 solid 字体；禁用其余未打包字体引用，避免访问不存在的资源。
    css = re.sub(r"url\((?!\s*['\"]?data:)[^)]*\)", "none", css)
    return css


def build_html(headers, records, sheet_name, source_name, title=None):
    html = read_text(os.path.join(APP_DIR, "index.html"))

    # 1) 第三方依赖
    for tag, vendor_file, kind in CDN_MAP:
        vendor_path = os.path.join(VENDOR_DIR, vendor_file)
        if not os.path.isfile(vendor_path):
            sys.exit(f"缺少离线依赖 assets/vendor/{vendor_file}，请补齐后重试；不会联网获取")
        if kind == "script":
            content = js_for_inline(read_text(vendor_path))
            html = html.replace(tag, f"<script>{content}</script>")
        else:
            content = load_fa_css() if vendor_file.startswith("fontawesome") else read_text(vendor_path)
            html = html.replace(tag, f"<style>{content}</style>")

    # 2) 本地样式（兼容 /style.css 与 ./style.css 两种写法）
    css = read_text(os.path.join(APP_DIR, "style.css"))
    html, n_css = re.subn(
        r'<link rel="stylesheet" href="\.?/?style\.css">',
        lambda m: f"<style>{css}</style>",
        html,
    )
    if not n_css:
        log("[警告] 未找到 style.css 的引用标签，页面样式可能缺失")

    # 3) 应用脚本（拼接后内联，兼容 /main.js 与 ./main.js 两种写法）
    bundle = build_bundle()
    html, n_js = re.subn(
        r'<script type="module" src="\.?/?main\.js"></script>',
        lambda m: f'<script type="module">{bundle}</script>',
        html,
    )
    if not n_js:
        sys.exit("未找到 main.js 的引用标签，无法内联应用脚本")

    # 4) 注入数据
    payload = json.dumps(
        {
            "headers": headers,
            "data": records,
            "sheetName": sheet_name,
            "sourceFile": source_name,
            "generatedAt": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
        ensure_ascii=False,
    )
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    inject = f"<script>window.__SURVEY_DATA__ = {payload};</script>\n"
    html = html.replace('<script type="module">', inject + '<script type="module">', 1)

    # 5) 标题
    if title:
        html = re.sub(r"<title>.*?</title>", lambda m: f"<title>{html_lib.escape(title)}</title>", html, count=1)

    return html


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser(description="调研数据可视化报告生成器")
    ap.add_argument("excel", help="调研统计表 Excel 路径（.xlsx / .csv）")
    ap.add_argument("-o", "--output", help="输出 HTML 路径（默认与源文件同目录）")
    ap.add_argument("--sheet", help="工作表名或序号（默认第一个）")
    ap.add_argument("--title", help="浏览器标签页标题")
    ap.add_argument("--list-sheets", action="store_true", help="仅列出工作表名称")
    ap.add_argument("--no-preprocess", action="store_true", help="跳过自动预处理")
    args = ap.parse_args()

    if not os.path.isfile(args.excel):
        sys.exit(f"文件不存在: {args.excel}")

    if args.list_sheets:
        if args.excel.lower().endswith(".csv"):
            print("0: CSV（csv 只有一个表）")
            return
        wb = open_workbook(args.excel, read_only=True)
        for i, n in enumerate(wb.sheetnames):
            print(f"{i}: {n}")
        return

    orig_excel = args.excel
    # 自动预处理：统计工作簿含封面/原始数据 sheet、或表头有合并单元格时，先拆合并、拼双表头
    if not args.no_preprocess:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from preprocess import needs_preprocess, preprocess
        if needs_preprocess(args.excel):
            log("检测到需要预处理的统计工作簿，先执行预处理（删 sheet + 拆合并 + 合并双表头）")
            args.excel = preprocess(args.excel, sheet=args.sheet)
            args.sheet = None

    headers, records, sheet_name = read_excel(args.excel, args.sheet)
    if not records:
        sys.exit("未读取到数据行，请检查表格内容")

    log(f"工作表: {sheet_name} |  {len(records)} 行 × {len(headers)} 列")
    if len(headers) < 4:
        log("[提示] 列数少于 4 列，可分析的数据列（第 4 列起）可能为空")

    html = build_html(
        headers,
        records,
        sheet_name,
        os.path.basename(orig_excel),
        title=args.title,
    )

    if args.output:
        out = args.output
    else:
        src_dir = os.path.dirname(os.path.abspath(orig_excel))
        stem = os.path.splitext(os.path.basename(orig_excel))[0]
        ts = dt.datetime.now().strftime("%Y%m%d_%H%M")
        out = os.path.join(src_dir, f"调研数据可视化_{stem}_{ts}.html")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)

    size_mb = os.path.getsize(out) / 1024 / 1024
    log(f"已生成: {out}  ({size_mb:.2f} MB)")
    print(out)  # 供调用方捕获


if __name__ == "__main__":
    main()
