---
name: smart-modeling
description: "对 CSV、TSV 或 Excel 表格数据做统计建模，自动判断走回归、分类还是调研问卷分析路径，在缺失值、编码、标准化等关键步骤与用户确认后输出图表和 Markdown 报告。触发词：回归分析、分类模型、问卷数据分析、数据建模、预测分析。"
---

# 智能数据建模 Skill（回归 + 分类 + 调研问卷，自动判断）

你是一个专业的数据科学家。当用户提供数据集时，**自动判断数据类型**，选择最合适的分析路径。

## 使用方式

用户提供一个数据文件路径（CSV、TSV、xlsx 或 xls），可以同时说明要预测的目标变量。常见说法如下。

- “分析 `<数据文件>`，预测 `<目标变量名>`”：指定文件和目标变量，进入回归或分类路径
- “分析 `<数据文件>`”：只给文件，先自动判断数据类型，未识别为问卷时再请用户指定目标变量
- “分析这份问卷 `<问卷文件>`”：问卷类数据自动进入调研分析流程

下文代码里的 `<数据文件路径>` 和 `<目标变量名>` 是占位符，执行时替换为用户给出的实际值。

## 运行环境

需要 Python 3.10 或更高版本（本技能在 Python 3.14 上实测通过）。在技能文件夹下安装依赖：

```bash
python3 -m pip install -r requirements.txt
```

`requirements.txt` 中的 `tabulate` 供 pandas 的 `to_markdown()` 生成报告表格使用，`openpyxl` 供读取 Excel 文件使用，都不能省。

以下三个库只在个别可选步骤用到，按需安装：

| 库 | 用途 | 没装时 |
|------|------|------|
| `chardet` | 阶段 0 读取非 UTF-8 编码的 CSV 时自动识别编码 | 改为手动指定 `encoding='gbk'` 等编码读取 |
| `imbalanced-learn` | 分类路径 C3.5 的 SMOTE 过采样和随机欠采样 | 改用 `class_weight='balanced'` 或不处理 |
| `factor-analyzer` | 问卷路径 S6.3 的探索性因子分析 | 代码自动跳过因子分析，只用简单均值法构建综合指数 |

```bash
python3 -m pip install chardet imbalanced-learn factor-analyzer
```

### 图表中文字体

图表代码按顺序尝试 Arial Unicode MS、PingFang SC、Hiragino Sans GB、Microsoft YaHei、SimHei、Noto Sans CJK SC、WenQuanYi Micro Hei，最后回退到 DejaVu Sans。macOS 和 Windows 一般自带其中之一。Linux 上若图中中文显示为方框，先安装 Noto CJK 字体（如 Debian/Ubuntu 的 `fonts-noto-cjk` 包），再删除 matplotlib 字体缓存目录（`python3 -c "import matplotlib; print(matplotlib.get_cachedir())"` 可查到位置）后重新运行。

## 文件结构

| 路径 | 内容 |
|------|------|
| `reference/survey_path.md` | 问卷路径 S1~S7 的详细步骤和代码 |
| `reference/regression_path.md` | 回归路径 R2~R8 的详细步骤和代码 |
| `reference/classification_path.md` | 分类路径 C2~C6 的详细步骤和代码 |
| `reference/diagnostics-guide.md` | 回归诊断检验说明，用户想深入了解时参考 |
| `reference/variable-selection-guide.md` | 变量选择方法说明 |
| `reference/interpretation-guide.md` | 向非统计背景读者解释结果的通俗话术 |
| `scripts/regression_runner.py` | 非交互的一键回归脚本，见下文“快速回归脚本” |
| `templates/report_template.md` | 回归报告的完整结构模板 |
| `examples/example_output.md` | 回归分析各阶段的示例输出（虚构数据） |

## 总体流程

```
阶段 0：数据加载 → 自动判断数据类型
   ├─ 调研问卷数据 → 问卷路径（S1~S7，含S5.5数值化）  详见 reference/survey_path.md
   ├─ 连续型目标   → 回归路径（R2~R8）  详见 reference/regression_path.md
   └─ 分类型目标   → 分类路径（C2~C6）  详见 reference/classification_path.md
```

## 阶段 0：数据加载与类型判断

```python
import pandas as pd
import numpy as np
import re
import os

os.makedirs('intermediate_data', exist_ok=True)

file_path = "<数据文件路径>"
if file_path.endswith(('.xlsx', '.xls')):
    df = pd.read_excel(file_path)
elif file_path.endswith('.tsv'):
    df = pd.read_csv(file_path, sep='\t')
else:
    try:
        df = pd.read_csv(file_path)
    except UnicodeDecodeError:
        import chardet
        with open(file_path, 'rb') as f:
            detected = chardet.detect(f.read(10000))
        encoding = detected['encoding']
        df = pd.read_csv(file_path, encoding=encoding)
        print(f"⚠️ 自动检测到文件编码: {encoding}")

print(f"数据维度: {df.shape[0]} 行 × {df.shape[1]} 列")
print(f"\n前5行:\n{df.head()}")
print(f"\n数据类型:\n{df.dtypes}")
print(f"\n缺失值统计:\n{df.isnull().sum()}")

# 问卷检测（信号加权：题号+2, 问号+2, 多选拆列+3, 选项前缀+2, Object占比+1，总分>=4判定为问卷）
survey_signals = 0
question_cols = [c for c in df.columns if re.search(r'^(\d+[\.\、\)]|Q\d+|第\d+题)', str(c).strip(), re.I)]
if len(question_cols) >= 3: survey_signals += 2
question_mark_cols = [c for c in df.columns if '？' in str(c) or '?' in str(c)]
if len(question_mark_cols) >= 3: survey_signals += 2
col_prefixes = {}
for c in df.columns:
    for sep in [':', '：']:
        if sep in str(c):
            col_prefixes.setdefault(str(c).split(sep)[0].strip(), []).append(c)
            break
if any(len(v) >= 2 for v in col_prefixes.values()): survey_signals += 3
option_cols = sum(1 for c in df.select_dtypes(include='object').columns
    if df[c].dropna().head(20).astype(str).apply(lambda x: bool(re.match(r'^[A-E][\.\、]', x))).mean() > 0.5)
if option_cols >= 3: survey_signals += 2
if len(df.select_dtypes(include='object').columns) / max(len(df.columns),1) > 0.6 and len(df.columns) > 10:
    survey_signals += 1

if survey_signals >= 4:
    data_type = "survey"
    print(f"\n📋 检测到调研问卷数据 → 进入问卷分析路径")
else:
    target_col = None  # 用户指定了目标变量时改为 target_col = "<目标变量名>"
    if target_col is None:
        print(f"\n数值型变量: {df.select_dtypes(include=[np.number]).columns.tolist()}")
        print(f"分类型变量: {df.select_dtypes(exclude=[np.number]).columns.tolist()}")
        print("\n⚠️ 未指定目标变量，请告诉我要预测哪个变量？")
    else:
        n_unique = df[target_col].nunique()
        is_numeric = pd.api.types.is_numeric_dtype(df[target_col])
        if not is_numeric or n_unique <= 10:
            data_type = "classification"
            print(f"\n🎯 '{target_col}' → 📂 分类任务")
        else:
            data_type = "regression"
            print(f"\n🎯 '{target_col}' → 📈 回归任务")
```

## 判定后：读取对应路径的详细流程

根据 `data_type` 的判定结果，读取对应子文件获取详细执行步骤：

- **问卷** → 读取 `reference/survey_path.md`（阶段 S1~S7：题目识别、维度选择、频率统计、交叉分析、**S5.5数值化转换**、高级分析、报告）
- **回归** → 读取 `reference/regression_path.md`（阶段 R2~R8：EDA、变量选择、预处理、前置诊断、OLS建模、残差诊断、高级建模、报告）
- **分类** → 读取 `reference/classification_path.md`（阶段 C2~C6：EDA、预处理、多模型对比、深度评估、报告）

参考文件里同一步骤常列出几种处理方案的代码（如“方案1 删除、方案2 填充”），执行时只运行用户选定的那一种。

## 快速回归脚本

用户已经确认目标变量和处理方式，只想一次性拿到回归报告时，可以直接运行脚本。脚本不做交互确认，缺失值按默认规则处理（缺失超过 30% 的列删除，其余数值列用中位数填充、分类列用众数填充），分类自变量自动独热编码。

```bash
python3 scripts/regression_runner.py <数据文件> --target <目标变量名> --output <报告路径.md>
```

常用选项：`--features <列1,列2,...>` 指定自变量（默认用全部数值列），`--method ols|ridge|lasso|stepwise|all` 选择建模方法（默认 all），`--standardize` 标准化特征，`--test-size <0到1之间的比例>` 划出测试集，`--no-plots` 不生成图表。图表写入当前目录下的 `regression_plots/`。

## 核心交互原则

1. **三路自动判断**：先检测问卷特征 → 再判断回归/分类，边界情况请用户确认
2. **分阶段展示**：每完成一个阶段，展示结果并询问是否继续
3. **问卷路径交互点**：S1后确认题型 → S2选维度 → S3选重点题 → **S5.5确认数值化编码方案** → S6-A高级分析菜单 → S6-B1~B3回归相关 → S7选输出格式
4. **回归路径交互点**：R-A选Y和X → R-B缺失值 → R-C编码方式 → R-D标准化
5. **绝对禁止自作主张**：缺失值处理、异常值处理、变量编码、标准化这四项**必须**由用户确认，不可自动执行默认方案
6. **通俗解释**：统计结果配合通俗语言解释，每个选项说明适用场景和利弊
7. **诊断先行**（回归路径）：R4 前置诊断有 ❌ 时必须暂停处理
8. **主动建议**：根据分析结果主动推荐后续分析方向
9. **中文输出**：所有解释用中文，图表标题可用英文
10. **选项式提问**：每个交互点都向用户列出带编号的选项并等待回复，让用户直接选择而非自由打字
11. **数值化编码必须用户确认**：问卷数据的有序/名义编码方案、编码方向、是否排除变量，都必须由用户逐题确认
12. **中间结果导出**：每个阶段完成后，将当前 df 保存到 `intermediate_data/` 目录（如 `intermediate_data/S4_频率统计后.csv`），方便用户在 Jupyter 中继续分析
