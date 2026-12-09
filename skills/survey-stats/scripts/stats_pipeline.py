#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
问卷统计（只做统计）：输入 = survey-weight skill 产出的「已清洗 + 已加权」数据
（如 加权后数据.xlsx，含 weight 列），输出带封面的交叉统计 Excel。

子命令：
  prepare   把输入表复制到工作目录，统一为 统计用数据.xlsx（去掉非题目元数据列）
  inspect   体检：行数、权重列、可用人口学维度及识别出的档位、年龄分段、题目清单
  check     校验交叉题号
  stats     出统计表（可选 --weight）
每个子命令最后一行打印  @@RESULT@@ {json}
"""
import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.resolve()
sys.path.insert(0, str(SCRIPT_DIR))
# 城市分级表：依据第一财经 2025 年发布的城市分级榜单整理，列为 排位 / 城市名 / 城市分级
DEFAULT_CITY_FILE = SCRIPT_DIR.parent / "assets" / "城市分级2025.xlsx"

MERGED = "统计用数据.xlsx"
DEFAULT_AGE_GROUPS = ["30岁以下", "30-39岁", "40-49岁", "50岁及以上"]
DIMENSION_OPTIONS = {
    '职业': ['职业'], '收入': ['收入'], '性别': ['性别'],
    '年龄分组': ['年龄分组'], '学历': ['学历'], '城市等级': ['城市等级'],
    '婚姻状况': ['婚姻状况'], '操作系统': ['操作系统'], '设备型号': ['设备型号'],
}
DIM_ALIASES = {"年龄分组": ["年龄分段"], "城市等级": ["城市分级"], "婚姻状况": ["婚姻"], "收入": ["月收入"]}
# 非题号列只保留这些；其余（语言/IP/UA/地理位置*/人口学是否匹配/出生年份/学历_加权…）会被统计当成题目，必须去掉
KEEP_META = ["编号", "开始答题时间", "结束答题时间", "答题时长", "openid", "性别", "年龄", "学历", "职业",
             "行业", "省份", "城市", "地区", "城乡", "婚姻状况", "月收入", "操作系统", "设备型号",
             "城市分级", "年龄分段"]
WEIGHT_RE = re.compile(r"^(weight|wt|w|权重|样本权重|加权权重)(_.*)?$", re.I)
QUESTION_PREFIX_RE = re.compile(r"^(\d+|[Qq]\d+|第\d+)[\.、题]")


def emit(obj):
    print("\n@@RESULT@@ " + json.dumps(obj, ensure_ascii=False, default=str))


def _read(path, sheet=None):
    import pandas as pd
    path = Path(path)
    if path.suffix.lower() == ".csv":
        for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
            try:
                return pd.read_csv(path, encoding=enc, low_memory=False)
            except Exception:
                continue
        raise ValueError(f"无法读取 CSV：{path}")
    if sheet is None:
        return pd.read_excel(path)
    return pd.read_excel(path, sheet_name=int(sheet) if str(sheet).isdigit() else sheet)


def weight_cols(df):
    import pandas as pd
    out = []
    for c in df.columns:
        if not WEIGHT_RE.match(str(c).strip()):
            continue
        s = pd.to_numeric(df[c], errors="coerce")
        v = s.dropna()
        if v.empty:
            continue
        out.append({"col": str(c), "non_null": int(v.size), "missing": int(s.isna().sum()),
                    "nonpositive": int((v <= 0).sum()), "min": round(float(v.min()), 4),
                    "max": round(float(v.max()), 4), "mean": round(float(v.mean()), 4),
                    "sum": round(float(v.sum()), 2),
                    "effective_n": int(round(float(v.sum() ** 2 / (v ** 2).sum())))})
    return out


def questions(cols):
    grouped = {}
    for c in cols:
        m = re.match(r"^(\d+)\.", str(c))
        if m:
            grouped.setdefault(int(m.group(1)), []).append(c)
    out = []
    for q, cs in sorted(grouped.items()):
        stem = re.split(r"[:：]", re.sub(r"^\d+\.\s*", "", cs[0]), maxsplit=1)[0]
        out.append({"q": q, "stem": stem[:60], "sub_cols": len(cs)})
    return out


def age_groups_in(df):
    """从 年龄分段 列读出已有分段（按下限排序），保证统计与清洗/加权时一致"""
    if "年龄分段" not in df.columns:
        return None
    vals = [str(v) for v in df["年龄分段"].dropna().unique()]

    def key(g):
        m = re.search(r"\d+", g)
        n = int(m.group()) if m else 999
        return (0, n) if "以下" in g else (1, n)
    return sorted(vals, key=key) or None


def parse_question_numbers(s):
    s = (s or "").replace("，", ",").replace("、", ",").replace("~", "-").replace("～", "-").replace("至", "-")
    s = re.sub(r"[.。;；]", ",", s)          # 题号都是整数，「1.2」「1。2」按 1,2 处理
    nums = []
    for part in [x for x in re.split(r"[,\s]+", s) if x]:
        m = re.fullmatch(r"(\d+)-(\d+)", part)
        if m:
            nums.extend(range(int(m.group(1)), int(m.group(2)) + 1))
        elif part.isdigit():
            nums.append(int(part))
    return list(dict.fromkeys(nums))


def setup(d):
    wd = Path(d).expanduser().resolve()
    if not wd.exists():
        emit({"ok": False, "error": f"目录不存在: {wd}"}); sys.exit(2)
    os.chdir(wd)
    return wd


def fill_city_level(df, city_file, sheet=0):
    """数据有 城市 列、没有 城市分级 列时，按城市分级表补出 城市分级（城市名带不带「市」都能匹配）"""
    import pandas as pd
    if "城市" not in df.columns or "城市分级" in df.columns:
        return None
    city_file = Path(city_file)
    if not city_file.exists():
        return {"filled": False, "reason": f"城市分级表不存在: {city_file}"}
    ref = pd.read_excel(city_file, sheet_name=sheet)
    level_map = dict(zip(ref["城市名"].astype(str).str.strip(), ref["城市分级"]))

    def level(city):
        if pd.isna(city) or str(city).strip() == "":
            return None
        c = str(city).strip()
        if c in level_map:
            return level_map[c]
        if c + "市" in level_map:
            return level_map[c + "市"]
        if c.endswith("市") and c[:-1] in level_map:
            return level_map[c[:-1]]
        return None
    df["城市分级"] = df["城市"].map(level)
    matched = int(df["城市分级"].notna().sum())
    return {"filled": True, "city_file": city_file.name, "matched": matched, "rows": len(df)}


# ---------------------------------------------------------------- prepare
def cmd_prepare(a):
    import pandas as pd
    src = Path(a.file).expanduser().resolve()
    if not src.exists():
        emit({"ok": False, "error": f"文件不存在: {src}"}); return 1
    wd = Path(a.dir).expanduser().resolve()
    wd.mkdir(parents=True, exist_ok=True)
    df = _read(src, a.sheet)
    wcols = [w["col"] for w in weight_cols(df)]
    keep = set(KEEP_META) | set(wcols)
    drop = [c for c in df.columns if not re.match(r"^\d+\.", str(c)) and c not in keep]
    df = df.drop(columns=drop)
    city = None if a.no_city_level else fill_city_level(df, Path(a.city_file).expanduser().resolve()
                                                         if a.city_file else DEFAULT_CITY_FILE)
    df.to_excel(wd / MERGED, index=False, sheet_name="data")
    emit({"ok": True, "work_dir": str(wd), "source": str(src), "rows": len(df), "cols": len(df.columns),
          "dropped_meta_cols": drop, "weight_cols": wcols, "city_level": city, "merged_file": MERGED})
    return 0


def norm_dim(name):
    """维度名统一成内部名（年龄分段 -> 年龄分组，城市分级 -> 城市等级，月收入 -> 收入，婚姻 -> 婚姻状况）"""
    name = name.strip()
    if name in DIMENSION_OPTIONS:
        return name
    return next((k for k, v in DIM_ALIASES.items() if name in v), name)


def parse_dimensions(s):
    return [norm_dim(d) for d in re.split(r"[,，、]", s or "") if d.strip()]


def parse_levels(items):
    """--levels 「维度=档位1|档位2|档位3」，可重复传，也可在一个参数里用 ; 隔开多个维度"""
    out = {}
    for item in items or []:
        for part in re.split(r"[;；\n]", item):
            part = part.strip()
            if not part:
                continue
            m = re.match(r"^([^=＝]+)[=＝](.*)$", part)
            if not m:
                raise ValueError(f"--levels 格式应为「维度=档位1|档位2」：{part}")
            levels = [x.strip() for x in re.split(r"[|｜]", m.group(2)) if x.strip()]
            if levels:
                out[norm_dim(m.group(1))] = levels
    return out


def resolve_dimensions(df, dims=None, levels=None, age_groups=None):
    """与 stats 阶段完全一致地识别维度列和档位（含带题号的人口题，如 43.您的性别）"""
    from run_merged_data_cli import MergedDataProcessor
    explicit = [x for d in (dims or []) for x in DIMENSION_OPTIONS.get(d, [d])]   # 使用者显式指定的维度
    enabled = explicit or [x for d in DIMENSION_OPTIONS for x in DIMENSION_OPTIONS[d]]
    proc = MergedDataProcessor(source_file=Path(MERGED), target_file=Path(MERGED), enabled_dimensions=enabled,
                               age_groups=age_groups or age_groups_in(df) or DEFAULT_AGE_GROUPS,
                               explicit_dimensions=explicit, level_overrides=levels or {})
    sdf, found, all_found = proc.prepare_dimensions(df)
    return proc, sdf, found, all_found


def level_summary(proc, levels=None):
    """档位识别结果，给 inspect 和 stats 的 @@RESULT@@ 用"""
    report = {k: v for k, v in proc.level_report.items()}
    ignored = [d for d in (levels or {}) if d not in report]
    return report, ignored


# ---------------------------------------------------------------- inspect
def cmd_inspect(a):
    wd = setup(a.dir)
    p = wd / MERGED
    if not p.exists():
        emit({"ok": False, "error": f"未找到 {MERGED}，请先 prepare"}); return 1
    from run_merged_data_cli import MAX_DIMENSION_LEVELS, MAX_NUMERIC_OPTION_ROWS
    df = _read(p)
    cols = list(map(str, df.columns))
    att = next((c for c in cols if "专注度" in c), None)
    try:
        levels = parse_levels(a.levels)
    except ValueError as e:
        emit({"ok": False, "error": str(e)}); return 1
    dims = parse_dimensions(a.dimensions)
    proc, sdf, found, all_found = resolve_dimensions(df, dims, levels)
    dim_present = [k for k in DIMENSION_OPTIONS if k in found]
    too_many = [k for k in DIMENSION_OPTIONS if k in proc.skipped_dimensions]
    report, ignored = level_summary(proc, levels)
    question_cols = proc.find_question_columns(sdf, all_found)
    emit({"ok": True, "rows": len(df), "cols": len(cols),
          "weight_cols": weight_cols(df),
          "dimension_cols_present": dim_present,
          "dimensions_too_many_levels": too_many,
          "has_demographics": bool(dim_present or too_many),
          "dimension_col_map": {k: str(v) for k, v in all_found.items()},
          "dimension_cols_from_questions": {k: str(v) for k, v in all_found.items()
                                            if QUESTION_PREFIX_RE.match(str(v))},
          "dimension_levels": report,
          "max_dimension_levels": MAX_DIMENSION_LEVELS,
          "levels_ignored": ignored,
          "numeric_questions": proc.numeric_question_summary(sdf, question_cols),
          "max_numeric_option_rows": MAX_NUMERIC_OPTION_ROWS,
          "age_groups": age_groups_in(df) or DEFAULT_AGE_GROUPS,
          "age_groups_from_data": age_groups_in(df) is not None,
          "has_age_numeric": "年龄" in cols,
          "attention_col_present": att is not None,
          "questions": questions(cols)})
    return 0


# ---------------------------------------------------------------- check
def cmd_check(a):
    wd = setup(a.dir)
    df = _read(wd / MERGED)
    qs = {q["q"]: q for q in questions(list(map(str, df.columns)))}
    nums = parse_question_numbers(a.cross)
    emit({"ok": bool(nums) and all(n in qs for n in nums), "cross": ",".join(map(str, nums)),
          "cross_found": [qs[n] for n in nums if n in qs],
          "cross_missing": [n for n in nums if n not in qs]})
    return 0


# ---------------------------------------------------------------- stats
def cmd_stats(a):
    import pandas as pd
    logo = str(Path(a.logo).expanduser().resolve()) if a.logo else None   # 先于 chdir 解析相对路径
    wd = setup(a.dir)
    merged = wd / MERGED
    if not merged.exists():
        emit({"ok": False, "error": f"未找到 {MERGED}，请先 prepare"}); return 1
    from run_merged_data_cli import MergedDataProcessor, group_questions_by_number
    mdf = pd.read_excel(merged)
    age_groups = [g.strip() for g in re.split(r"[,，、]", a.age_groups) if g.strip()] if a.age_groups \
        else (age_groups_in(mdf) or DEFAULT_AGE_GROUPS)
    try:
        levels = parse_levels(a.levels)
    except ValueError as e:
        emit({"ok": False, "error": str(e)}); return 1
    explicit = parse_dimensions(a.dimensions)          # 显式指定的维度：取值过多也照用
    dims = explicit or list(DIMENSION_OPTIONS)
    enabled = [x for d in dims for x in DIMENSION_OPTIONS.get(d, [d])]
    if a.output:
        out = wd / (a.output if a.output.endswith(".xlsx") else a.output + ".xlsx")
    else:
        out = wd / f"{(a.survey_name + '结果') if a.survey_name else '调研统计结果'}_{datetime.now():%Y%m%d}.xlsx"

    src, tmp, w_info = merged, None, None
    if a.weight:
        if a.weight_col not in mdf.columns:
            emit({"ok": False, "error": f"数据中没有权重列 {a.weight_col}"}); return 1
        w = pd.to_numeric(mdf[a.weight_col], errors="coerce")
        w_info = {"col": a.weight_col, "n": int(w.notna().sum()), "sum_before": round(float(w.sum()), 2),
                  "missing_or_nonpositive": int((w.isna() | (w <= 0)).sum())}
        if a.weight_rescale and w.notna().any() and abs(w.sum() - w.notna().sum()) > 1e-6:
            # 等比缩放到均值 1：占比不变，加权总数 = 有效样本数
            mdf[a.weight_col] = w * (w.notna().sum() / w.sum())
            tmp = wd / "_stats_input.xlsx"
            mdf.to_excel(tmp, index=False)
            src = tmp
            w_info["rescaled_to"] = w_info["n"]
        w2 = pd.to_numeric(mdf[a.weight_col], errors="coerce").dropna()
        w_info.update({"min": round(float(w2.min()), 4), "max": round(float(w2.max()), 4),
                       "effective_n": int(round(float(w2.sum() ** 2 / (w2 ** 2).sum())))})

    proc = MergedDataProcessor(source_file=str(src), target_file=str(out), survey_name=a.survey_name or None,
                               cross_questions=[], cross_all_questions=(a.cross or "").strip().lower() == "all",
                               age_groups=age_groups, use_parallel=not a.no_parallel,
                               use_weight=a.weight, weight_col=a.weight_col, enabled_dimensions=enabled,
                               org_name=a.org_name or None, logo_path=logo,
                               sample_desc=a.sample_desc or None, collect_date=a.collect_date or None,
                               explicit_dimensions=[x for d in explicit for x in DIMENSION_OPTIONS.get(d, [d])],
                               level_overrides=levels)
    cross = (a.cross or "").strip()
    nums = [] if cross.lower() == "all" else parse_question_numbers(cross)
    missing = []
    if nums or cross.lower() == "all":
        dcols = proc.find_dimension_columns(mdf)
        grouped = group_questions_by_number(proc.find_question_columns(mdf, dcols))
        if cross.lower() == "all":
            proc.questions_as_dimensions = [c for _, c in sorted(grouped.items())]
        else:
            qd = [grouped[q] for q in nums if q in grouped]
            missing = [q for q in nums if q not in grouped]
            if qd:
                proc.questions_as_dimensions = qd
    try:
        ok = proc.process()
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    report, ignored = level_summary(proc, levels)
    emit({"ok": bool(ok), "output_file": str(out) if ok else None, "rows": len(mdf), "dimensions": dims,
          "dimensions_used": [d for d in DIMENSION_OPTIONS if report.get(d, {}).get("used")],
          "dimensions_skipped": list(proc.skipped_dimensions),
          "dimension_levels": report, "levels_ignored": ignored,
          "numeric_summary_only": proc.collapsed_numeric_questions,
          "age_groups": age_groups, "cross": "all" if cross.lower() == "all" else nums,
          "cross_missing": missing, "weight": a.weight, "weight_info": w_info})
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="问卷统计（输入已清洗+已加权数据）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare"); p.add_argument("--dir", required=True)
    p.add_argument("--file", required=True, help="已清洗/加权的数据（xlsx/csv），如 加权后数据.xlsx")
    p.add_argument("--sheet", default=None)
    p.add_argument("--city-file", default=None, help="城市分级表（默认 assets/城市分级2025.xlsx），仅在有 城市 列、缺 城市分级 列时使用")
    p.add_argument("--no-city-level", action="store_true", help="不按城市分级表补 城市分级 列")
    p.set_defaults(fn=cmd_prepare)
    p = sub.add_parser("inspect"); p.add_argument("--dir", default=".")
    p.add_argument("--dimensions", default="", help="预览显式指定维度后的档位（取值过多的维度会合并为「其他」）")
    p.add_argument("--levels", action="append", default=[], help="预览覆盖后的档位，格式同 stats")
    p.set_defaults(fn=cmd_inspect)
    p = sub.add_parser("check"); p.add_argument("--dir", default=".")
    p.add_argument("--cross", required=True); p.set_defaults(fn=cmd_check)
    p = sub.add_parser("stats"); p.add_argument("--dir", default=".")
    p.add_argument("--survey-name", default="", help="调研名称，印在封面标题并用于输出文件名，默认「问卷调研」")
    p.add_argument("--output", default="")
    p.add_argument("--org-name", default="", help="封面副标题（机构名），不传则显示「问卷统计结果」")
    p.add_argument("--logo", default="", help="封面 logo 图片路径（可选，需要 Pillow），不传则不放图片")
    p.add_argument("--sample-desc", default="", help="封面「投放设计」一栏，默认「在线问卷调查」")
    p.add_argument("--collect-date", default="", help="封面「回收时间」一栏，默认当天日期")
    p.add_argument("--age-groups", default="", help="默认读数据里 年龄分段 的已有分段")
    p.add_argument("--dimensions", help="逗号分隔，默认全部：" + ",".join(DIMENSION_OPTIONS)
                   + "。写出的维度视为显式指定，取值过多时也会使用")
    p.add_argument("--levels", action="append", default=[],
                   help="覆盖某个维度的档位和顺序，格式「维度=档位1|档位2|档位3」，可重复传")
    p.add_argument("--cross", help="题号作交叉维度，如 1,5 / 30-33 / all")
    p.add_argument("--weight", action="store_true"); p.add_argument("--weight-col", default="weight")
    p.add_argument("--no-weight-rescale", dest="weight_rescale", action="store_false")
    p.add_argument("--no-parallel", action="store_true")
    p.set_defaults(fn=cmd_stats)
    a = ap.parse_args()
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
