# 📊 调研问卷分析路径（阶段 S1 ~ S7）

当 `data_type == "survey"` 时，按以下阶段执行。

**核心原则：自动识别 → 用户确认 → 逐步深入 → 交互输出。**

每个阶段结束后，展示结果并与用户交互，获取下一步指示。

```
S1 题目识别与分类 ──⟨交互1: 确认题型⟩──→ S2 分析维度选择 ──⟨交互2: 选维度⟩
  → S3 重点题目筛选 ──⟨交互3: 选重点题⟩──→ S4 基础频率统计
  → S5 交叉分析 → S5.5 数值化转换 ──⟨交互4: 确认编码方案⟩──→ S6 高级分析 → S7 报告 ──⟨交互5: 选输出格式⟩
```

---

### 阶段 S1：题目智能识别与分类

自动解析问卷结构，识别每道题的类型。

```python
import pandas as pd
import numpy as np
import re

# ===== S1.1 识别题目结构 =====
questions = []  # 最终的题目列表
id_cols = []    # 编号/ID列
demo_cols = []  # 人口统计变量

# 人口统计关键词
demo_keywords = ['性别', '年龄', '学历', '收入', '职业', '婚姻', '城市', '省份',
                 '地区', '行业', '规模', '城市分级', '属地', 'gender', 'age',
                 'education', 'income', 'occupation', 'city', 'province']

# 多选题识别：共享题干前缀的列组
col_prefixes = {}
for c in df.columns:
    for sep in [':', '：']:
        if sep in str(c):
            prefix = str(c).split(sep)[0].strip()
            col_prefixes.setdefault(prefix, []).append(c)
            break

multi_select_groups = {k: v for k, v in col_prefixes.items() if len(v) >= 2}
multi_select_cols = set()  # 已归入多选组的列
for prefix, cols in multi_select_groups.items():
    multi_select_cols.update(cols)
    questions.append({
        'id': prefix,
        'type': '多选题',
        'columns': cols,
        'options': [str(c).split(':', 1)[-1].split('：', 1)[-1].strip() for c in cols],
        'n_options': len(cols),
    })

# 逐列分类剩余列
for col in df.columns:
    if col in multi_select_cols:
        continue

    col_str = str(col).strip()
    nunique = df[col].nunique()
    null_ratio = df[col].isnull().mean()

    # 编号/ID列
    if nunique == len(df) and pd.api.types.is_numeric_dtype(df[col]):
        id_cols.append(col)
        continue

    # 人口统计变量
    if any(kw in col_str.lower() for kw in demo_keywords):
        demo_cols.append(col)
        continue

    # 带题号的问题列
    if re.match(r'^(\d+[\.\、\)]|Q\d+|第\d+题)', col_str, re.IGNORECASE):
        if pd.api.types.is_numeric_dtype(df[col]) and nunique > 10:
            q_type = '数值填空题'
        elif nunique <= 2:
            q_type = '判断题'
        elif nunique <= 10:
            q_type = '单选题'
        else:
            q_type = '开放题'

        questions.append({
            'id': col_str,
            'type': q_type,
            'columns': [col],
            'options': df[col].dropna().unique().tolist() if nunique <= 15 else f'{nunique} 个唯一值',
            'n_options': nunique,
        })
        continue

    # 其余列：根据特征判断
    if any(kw in col_str for kw in demo_keywords):
        demo_cols.append(col)
    elif nunique <= 10 and not pd.api.types.is_numeric_dtype(df[col]):
        questions.append({
            'id': col_str,
            'type': '单选题（推测）',
            'columns': [col],
            'options': df[col].dropna().unique().tolist(),
            'n_options': nunique,
        })
    else:
        demo_cols.append(col)  # 无法归类的放入人口统计

# ===== S1.2 输出识别结果 =====
print("=" * 70)
print("📋 题目识别结果")
print("=" * 70)

print(f"\n📌 ID / 编号列 ({len(id_cols)}): {id_cols}")

print(f"\n📊 识别到 {len(questions)} 道题目：")
print(f"{'序号':<4} {'题型':<12} {'选项数':<6} {'题目（前60字）'}")
print("-" * 70)
for i, q in enumerate(questions, 1):
    q_text = q['id'][:60] + ('...' if len(q['id']) > 60 else '')
    print(f"  {i:<3} {q['type']:<12} {q['n_options']:<6} {q_text}")

# 多选题详情
if multi_select_groups:
    print(f"\n📎 多选题详情:")
    for prefix, cols in multi_select_groups.items():
        short_prefix = prefix[:50] + ('...' if len(prefix) > 50 else '')
        print(f"  {short_prefix}")
        for c in cols:
            option = str(c).split(':', 1)[-1].split('：', 1)[-1].strip()
            non_null = df[c].notna().sum()
            print(f"    ├─ {option} (勾选 {non_null} 次, {non_null/len(df)*100:.1f}%)")

print(f"\n👤 人口统计变量 ({len(demo_cols)}):")
for col in demo_cols:
    nunique = df[col].nunique()
    print(f"  - {col} ({nunique} 个值)")
```

#### 🔄 交互点 1：请用户确认题目分类

展示以上识别结果后，**必须询问用户**：

> 📋 以上是自动识别的题目分类结果，请检查：
> 1. 题型识别是否正确？（如某题被误判为单选/多选）
> 2. 人口统计变量是否遗漏或多余？
> 3. 是否有需要排除的列（如内部编码、冗余字段）？
>
> 请确认或告诉我需要修正的地方。

**等待用户确认后再继续。**

---

### 阶段 S2：分析维度选择

#### 🔄 交互点 2：请用户选择交叉分析维度

展示所有人口统计变量，请用户选择要进行交叉分析的维度。

```python
# 展示人口统计变量详情
print("=" * 70)
print("👤 可用的交叉分析维度")
print("=" * 70)
print(f"{'序号':<4} {'变量名':<16} {'类型':<6} {'唯一值':<6} {'示例值'}")
print("-" * 70)
for i, col in enumerate(demo_cols, 1):
    dtype = '数值' if pd.api.types.is_numeric_dtype(df[col]) else '分类'
    nunique = df[col].nunique()
    samples = df[col].dropna().unique()[:5]
    sample_str = ', '.join(str(s) for s in samples)
    if len(sample_str) > 40:
        sample_str = sample_str[:40] + '...'
    print(f"  {i:<3} {str(col):<16} {dtype:<6} {nunique:<6} {sample_str}")
```

**等待用户选择后再继续。** 将用户选择的维度存入 `cross_dims` 列表。

对数值型维度（如年龄），自动分组：
```python
# 数值型维度自动分箱
for dim in cross_dims:
    if pd.api.types.is_numeric_dtype(df[dim]):
        df[f'{dim}_分组'] = pd.qcut(df[dim], q=4, duplicates='drop')
```

---

### 阶段 S3：重点题目筛选

#### 🔄 交互点 3：请用户选择重点分析的题目

当题目数量较多（>10 题）时，让用户选择重点。

**等待用户选择后再继续。** 将用户选择存入 `focus_questions`（重点题目列表）和 `other_questions`（其余题目，只做基础统计）。

---

### 阶段 S4：基础频率统计（所有题目）

对所有题目进行基础统计分析。

```python
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import os

os.makedirs('survey_plots', exist_ok=True)
plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'SimHei',
                                   'Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# ===== S4.1 单选题频率统计 =====
for q in questions:
    if q['type'] in ('单选题', '单选题（推测）', '判断题'):
        col = q['columns'][0]
        counts = df[col].value_counts()
        pcts = df[col].value_counts(normalize=True) * 100

        print(f"\n{'='*60}")
        print(f"📊 {q['id'][:60]}")
        print(f"{'='*60}")
        print(f"{'选项':<30} {'人数':>6} {'占比':>8}")
        print("-" * 50)
        for opt in counts.index:
            print(f"  {str(opt):<28} {counts[opt]:>6}   {pcts[opt]:>5.1f}%")

        # 柱状图
        fig, ax = plt.subplots(figsize=(10, 5))
        bars = ax.barh(range(len(counts)), counts.values, color='steelblue')
        ax.set_yticks(range(len(counts)))
        ax.set_yticklabels([str(s)[:30] for s in counts.index], fontsize=9)
        ax.set_xlabel('人数')
        for bar, pct in zip(bars, pcts.values):
            ax.text(bar.get_width() + 5, bar.get_y() + bar.get_height()/2,
                    f'{pct:.1f}%', va='center', fontsize=9)
        ax.set_title(q['id'][:50], fontsize=11)
        plt.tight_layout()
        safe_name = re.sub(r'[^\w]', '_', q['id'][:30])
        plt.savefig(f'survey_plots/freq_{safe_name}.png', dpi=150)
        plt.close()

# ===== S4.2 多选题频率统计 =====
for q in questions:
    if q['type'] == '多选题':
        print(f"\n{'='*60}")
        print(f"📊 {q['id'][:60]}（多选题）")
        print(f"{'='*60}")

        option_counts = {}
        for col in q['columns']:
            option = str(col).split(':', 1)[-1].split('：', 1)[-1].strip()
            count = df[col].notna().sum()
            option_counts[option] = count

        sorted_opts = sorted(option_counts.items(), key=lambda x: x[1], reverse=True)
        total = len(df)
        print(f"{'选项':<30} {'勾选数':>6} {'勾选率':>8}")
        print("-" * 50)
        for opt, cnt in sorted_opts:
            print(f"  {opt:<28} {cnt:>6}   {cnt/total*100:>5.1f}%")

        fig, ax = plt.subplots(figsize=(10, 5))
        opts = [x[0][:20] for x in sorted_opts]
        cnts = [x[1] for x in sorted_opts]
        rates = [x[1]/total*100 for x in sorted_opts]
        bars = ax.barh(range(len(opts)), cnts, color='#e67e22')
        ax.set_yticks(range(len(opts)))
        ax.set_yticklabels(opts, fontsize=9)
        ax.set_xlabel('勾选人数')
        for bar, rate in zip(bars, rates):
            ax.text(bar.get_width() + 5, bar.get_y() + bar.get_height()/2,
                    f'{rate:.1f}%', va='center', fontsize=9)
        ax.set_title(q['id'][:50] + '（多选）', fontsize=11)
        plt.tight_layout()
        safe_name = re.sub(r'[^\w]', '_', q['id'][:30])
        plt.savefig(f'survey_plots/multi_{safe_name}.png', dpi=150)
        plt.close()

print(f"\n✅ 基础频率统计完成，图表已保存到 survey_plots/ 目录")
```

向用户展示每道题的频率表，逐题解读关键发现（如集中度、倾向性）。

---

### 阶段 S5：交叉分析（重点题目 × 用户选定维度）

对用户选定的重点题目，按选定的人口统计维度进行交叉分析。

```python
from scipy.stats import chi2_contingency

# ===== S5.1 单选题 × 维度：交叉分析 =====
cross_results = []

for q in focus_questions:
    if q['type'] in ('单选题', '单选题（推测）'):
        col = q['columns'][0]

        for dim in cross_dims:
            dim_col = f'{dim}_分组' if f'{dim}_分组' in df.columns else dim

            ct = pd.crosstab(df[dim_col], df[col])
            ct_pct = pd.crosstab(df[dim_col], df[col], normalize='index') * 100

            chi2, p_value, dof, expected = chi2_contingency(ct)
            sig = '***' if p_value < 0.001 else '**' if p_value < 0.01 else '*' if p_value < 0.05 else 'n.s.'

            cross_results.append({
                'question': q['id'][:40],
                'dimension': dim,
                'chi2': chi2,
                'p_value': p_value,
                'sig': sig
            })

            print(f"\n{'─'*60}")
            print(f"📊 {q['id'][:50]} × {dim}")
            print(f"   卡方={chi2:.2f}, p={p_value:.4f} {sig}")
            print(f"{'─'*60}")
            print(ct_pct.round(1).to_string())

            fig, ax = plt.subplots(figsize=(12, 6))
            ct_pct.plot(kind='bar', stacked=True, ax=ax, colormap='Set2', edgecolor='white')
            ax.set_ylabel('占比 (%)')
            ax.set_title(f'{q["id"][:40]}\n× {dim} (p={p_value:.4f} {sig})', fontsize=11)
            ax.legend(title='选项', bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=8)
            ax.tick_params(axis='x', rotation=30)
            plt.tight_layout()
            safe_name = re.sub(r'[^\w]', '_', f'{q["id"][:20]}_{dim}')
            plt.savefig(f'survey_plots/cross_{safe_name}.png', dpi=150, bbox_inches='tight')
            plt.close()

# ===== S5.2 多选题 × 维度：分组勾选率对比 =====
for q in focus_questions:
    if q['type'] == '多选题':
        for dim in cross_dims:
            dim_col = f'{dim}_分组' if f'{dim}_分组' in df.columns else dim

            groups = df[dim_col].dropna().unique()
            rate_data = {}
            for opt_col in q['columns']:
                option = str(opt_col).split(':', 1)[-1].split('：', 1)[-1].strip()
                rates = {}
                for g in groups:
                    mask = df[dim_col] == g
                    rates[g] = df.loc[mask, opt_col].notna().mean() * 100
                rate_data[option[:20]] = rates

            rate_df = pd.DataFrame(rate_data, index=groups).T
            print(rate_df.round(1).to_string())

            fig, ax = plt.subplots(figsize=(12, 6))
            rate_df.plot(kind='barh', ax=ax, colormap='Paired')
            ax.set_xlabel('勾选率 (%)')
            ax.set_title(f'{q["id"][:40]}（多选）\n× {dim}', fontsize=11)
            ax.legend(title=dim, bbox_to_anchor=(1.02, 1), loc='upper left')
            plt.tight_layout()
            safe_name = re.sub(r'[^\w]', '_', f'multi_{q["id"][:20]}_{dim}')
            plt.savefig(f'survey_plots/cross_{safe_name}.png', dpi=150, bbox_inches='tight')
            plt.close()

# ===== S5.3 显著性汇总表 =====
if cross_results:
    print(f"\n{'='*70}")
    print("📋 交叉分析显著性汇总")
    print(f"{'='*70}")
    for r in sorted(cross_results, key=lambda x: x['p_value']):
        print(f"  {r['question']:<38} {r['dimension']:<10} {r['chi2']:>8.2f} {r['p_value']:>10.4f} {r['sig']:>6}")

    sig_count = sum(1 for r in cross_results if r['p_value'] < 0.05)
    print(f"\n📌 {sig_count}/{len(cross_results)} 组交叉分析存在显著差异 (p < 0.05)")
```

---

### 阶段 S5.5：问卷数据数值化转换 ⚠️ 必须交互

> **为什么需要这一步？** 问卷原始数据是文本选项（如 "A.非常好"、"B.比较好"），无法直接用于回归、相关性、聚类等量化模型。必须先将文本转换为数值，并由用户确认编码方案。

#### S5.5.1 自动识别变量类型与推荐编码方案

```python
import re

# ===== S5.5.1 扫描所有题目，自动判定编码类型 =====
encoding_plan = []  # 最终编码方案

# 有序量表关键词（正向：A最好→E最差；反向：A最差→E最好）
positive_keywords = ['好', '乐观', '满意', '信心', '友好', '重要', '稳定', '清晰', '积极', '希望']
negative_keywords = ['差', '悲观', '不满', '担忧', '不友好']

for q in questions:
    if q['type'] == '多选题':
        # 多选题：每个子列已是"有值/NaN"，转为 0/1 二值
        encoding_plan.append({
            'id': q['id'][:50],
            'type': q['type'],
            'encoding': '勾选=1, 未勾选=0',
            'method': 'binary',
            'columns': q['columns'],
            'mapping': '未勾选→0, 已勾选→1',
            'auto': True,  # 可自动执行
        })

    elif q['type'] in ('单选题', '单选题（推测）', '判断题'):
        col = q['columns'][0]
        options = df[col].dropna().unique().tolist()
        options_str = [str(o) for o in options]

        # 检测是否为有序量表（选项以 A./B./C. 等开头，且题干含有序关键词）
        has_letter_prefix = all(re.match(r'^[A-Za-z][\.\、]', s) for s in options_str if s)
        is_ordinal = False
        direction = 'positive'  # 默认正向：A=高分

        if has_letter_prefix and 2 <= len(options) <= 7:
            # 根据题干和选项内容判断方向
            q_text = q['id']
            first_opt = options_str[0] if options_str else ''
            if any(kw in first_opt for kw in positive_keywords) or any(kw in q_text for kw in positive_keywords):
                is_ordinal = True
                direction = 'positive'  # A=最高分
            elif any(kw in first_opt for kw in negative_keywords):
                is_ordinal = True
                direction = 'negative'  # A=最低分
            else:
                is_ordinal = True  # 有字母前缀视为有序，但方向不确定
                direction = 'unknown'  # ⚠️ 无法自动判断方向，必须用户确认

        if is_ordinal:
            n = len(options)
            sorted_opts = sorted(options_str)
            if direction == 'positive':
                mapping = {opt: n - i for i, opt in enumerate(sorted_opts)}
                mapping_str = ', '.join(f'{opt[:15]}→{n-i}' for i, opt in enumerate(sorted_opts))
            elif direction == 'negative':
                mapping = {opt: i + 1 for i, opt in enumerate(sorted_opts)}
                mapping_str = ', '.join(f'{opt[:15]}→{i+1}' for i, opt in enumerate(sorted_opts))
            else:
                # direction == 'unknown'：暂按正向生成映射，但标记需用户确认
                mapping = {opt: n - i for i, opt in enumerate(sorted_opts)}
                mapping_str = ', '.join(f'{opt[:15]}→{n-i}' for i, opt in enumerate(sorted_opts))
                mapping_str += ' ❓方向待确认'

            encoding_plan.append({
                'id': q['id'][:50],
                'type': '有序量表',
                'encoding': f'按顺序打分 ({direction}: {n}分制)' if direction != 'unknown' else f'按顺序打分 ({n}分制, ❓方向待确认)',
                'method': 'ordinal',
                'columns': q['columns'],
                'mapping': mapping_str,
                'mapping_dict': mapping,
                'direction': direction,
                'auto': False,  # 所有有序量表都需要用户确认
            })
        else:
            # 名义分类题（无序）→ 拆成多列0/1
            encoding_plan.append({
                'id': q['id'][:50],
                'type': '名义分类',
                'encoding': '拆成多列（每个选项一列，选=1，不选=0）',
                'method': 'onehot',
                'columns': q['columns'],
                'mapping': f'{len(options)} 个选项 → 拆为 {len(options)-1} 列',
                'auto': False,
            })

    elif q['type'] == '数值填空题':
        encoding_plan.append({
            'id': q['id'][:50],
            'type': q['type'],
            'encoding': '保持原样（已是数值）',
            'method': 'keep',
            'columns': q['columns'],
            'mapping': '无需转换',
            'auto': True,
        })

    elif q['type'] == '开放题':
        encoding_plan.append({
            'id': q['id'][:50],
            'type': q['type'],
            'encoding': '⚠️ 建议排除（文本无法直接数值化）',
            'method': 'exclude',
            'columns': q['columns'],
            'mapping': '排除或另做文本分析',
            'auto': True,
        })

# 人口统计变量的编码
for col in demo_cols:
    nunique = df[col].nunique()
    if pd.api.types.is_numeric_dtype(df[col]):
        encoding_plan.append({
            'id': str(col)[:50],
            'type': '人口统计(数值)',
            'encoding': '保持原样',
            'method': 'keep',
            'columns': [col],
            'mapping': '无需转换',
            'auto': True,
        })
    elif nunique <= 6:
        encoding_plan.append({
            'id': str(col)[:50],
            'type': '人口统计(分类)',
            'encoding': '拆成多列（每个选项一列，选=1，不选=0）',
            'method': 'onehot',
            'columns': [col],
            'mapping': f'{nunique} 个选项 → 拆为 {nunique-1} 列',
            'auto': False,
        })
    else:
        encoding_plan.append({
            'id': str(col)[:50],
            'type': '人口统计(高基数)',
            'encoding': '⚠️ 建议排除或手动分组',
            'method': 'exclude',
            'columns': [col],
            'mapping': f'{nunique} 个类别，维度过高',
            'auto': True,
        })

# ===== 输出编码方案汇总表 =====
print("=" * 80)
print("🔢 S5.5 数值化编码方案（自动推荐）")
print("=" * 80)
print(f"{'序号':<4} {'变量':<35} {'类型':<12} {'推荐编码':<25} {'映射示例'}")
print("-" * 80)
for i, ep in enumerate(encoding_plan, 1):
    needs_confirm = '⚠️' if not ep['auto'] else '  '
    print(f"{needs_confirm}{i:<3} {ep['id']:<35} {ep['type']:<12} {ep['encoding']:<25} {ep['mapping'][:40]}")

need_confirm_count = sum(1 for ep in encoding_plan if not ep['auto'])
unknown_dir_count = sum(1 for ep in encoding_plan if ep.get('direction') == 'unknown')
print(f"\n📌 共 {len(encoding_plan)} 个变量，其中 {need_confirm_count} 个需要您确认转换方式（标 ⚠️）")
if unknown_dir_count > 0:
    print(f"   ❓ 其中 {unknown_dir_count} 个有序量表题无法自动判断打分方向，请特别关注！")
print("\n💡 通俗解释：")
print("   • 【按顺序打分】适用于有高低好坏之分的题（如\"非常好→非常差\"），按顺序赋分5,4,3,2,1")
print("   • 【拆成多列】适用于选项之间没有大小之分的题（如\"找领导/法律途径/找熟人\"），")
print("     每个选项变成单独一列，选了=1，没选=0")
print("   • 【勾选=1】适用于多选题，勾了就是1，没勾就是0")
print("\n⚠️ 注意：按顺序打分假设\"每个等级之间差距相同\"（如\"非常好\"到\"比较好\"")
print("   和\"比较好\"到\"一般\"差距一样大）。如果您觉得不合理，可以改用拆成多列的方式。")
```

#### 🔄 交互点 4：请用户确认编码方案

展示以上编码方案后，**必须向用户提问**：

> 📋 以上是自动推荐的数值转换方案，请确认：
> 1. **有顺序的题**（如"非常好→非常差"）的打分方向对不对？（A=最高分 还是 A=最低分）
> 2. 按顺序打分时，假设每个等级差距相同，您是否接受？（不接受可改用"拆成多列"）
> 3. **没有顺序的题**（如"找领导/法律途径"）拆成多列是否OK？
> 4. 有没有不需要纳入分析的变量？
>
> 可选方案：
> - A. 确认，按推荐方案执行
> - B. 调整个别题目的转换方式（请指出哪些）
> - C. 所有题都用"拆成多列"（最保守，不做任何排序假设）

**等待用户确认后再继续。**

#### S5.5.3 执行数值化转换

```python
# ===== S5.5.3 按确认方案执行转换 =====
df_numeric = pd.DataFrame(index=df.index)

encoding_log = []  # 记录转换日志

for ep in encoding_plan:
    if ep['method'] == 'binary':
        # 多选题：NaN→0, 非空→1
        for col in ep['columns']:
            new_col = str(col).split(':', 1)[-1].split('：', 1)[-1].strip()
            new_col = f"{ep['id'][:20]}_{new_col[:15]}"
            df_numeric[new_col] = df[col].notna().astype(int)
        encoding_log.append(f"✅ {ep['id'][:30]} → 勾选=1, 未勾选=0 ({len(ep['columns'])} 列)")

    elif ep['method'] == 'ordinal':
        col = ep['columns'][0]
        mapping = ep['mapping_dict']
        df_numeric[ep['id'][:40]] = df[col].map(mapping)
        unmapped = df[col].dropna()[~df[col].dropna().isin(mapping.keys())]
        if len(unmapped) > 0:
            print(f"  ⚠️ {ep['id'][:30]}: {len(unmapped)} 个值未匹配")
        encoding_log.append(f"✅ {ep['id'][:30]} → 按顺序打分 ({ep['direction']})")

    elif ep['method'] == 'onehot':
        col = ep['columns'][0]
        dummies = pd.get_dummies(df[col], prefix=ep['id'][:20], drop_first=True, dtype=int)
        df_numeric = pd.concat([df_numeric, dummies], axis=1)
        encoding_log.append(f"✅ {ep['id'][:30]} → 拆成多列 ({dummies.shape[1]} 列)")

    elif ep['method'] == 'keep':
        for col in ep['columns']:
            df_numeric[str(col)[:40]] = df[col]
        encoding_log.append(f"✅ {ep['id'][:30]} → 保持原样")

    elif ep['method'] == 'exclude':
        encoding_log.append(f"⏭️ {ep['id'][:30]} → 已排除")

# ===== 输出转换结果 =====
print("\n" + "=" * 70)
print("🔢 数值化转换完成")
print("=" * 70)
for log in encoding_log:
    print(f"  {log}")

print(f"\n📊 转换后数据维度: {df_numeric.shape[0]} 行 × {df_numeric.shape[1]} 列")
print(f"\n前5行预览:")
print(df_numeric.head().to_string())
```

#### S5.5.4 转换质量检查与数据清洗 ⚠️ 必须交互

```python
# ===== S5.5.4 质量检查 =====
print("\n" + "=" * 70)
print("🔍 转换质量检查")
print("=" * 70)

# 数据类型确认
non_numeric = df_numeric.select_dtypes(exclude=[np.number]).columns.tolist()
if non_numeric:
    print(f"\n⚠️ 以下列仍为非数值类型: {non_numeric}")
else:
    print("✅ 所有列均为数值类型")

# 描述统计
print(f"\n📈 描述统计摘要:")
print(df_numeric.describe().round(2).to_string())
```

##### 🔄 交互点 S5.5-A：缺失值处理

```python
# ===== 缺失值检查 =====
null_counts = df_numeric.isnull().sum()
null_cols = null_counts[null_counts > 0]
if len(null_cols) > 0:
    print(f"\n⚠️ 以下 {len(null_cols)} 列存在缺失值：")
    for col, cnt in null_cols.items():
        print(f"  - {col}: {cnt} 个缺失 ({cnt/len(df_numeric)*100:.1f}%)")
else:
    print("\n✅ 无缺失值")
```

如果存在缺失值，向用户提问：

> 📊 数值化后的数据存在缺失值（可能来自原始数据的缺失或编码映射失败）。请选择处理方式：

选项包括：
1. **删除缺失行** — 只保留完整数据行。适合缺失较少时（<5%）
2. **中位数填充** — 用每列的中位数填充。适合数据近似对称时
3. **众数填充** — 用每列最常见的值填充。适合有序量表数据（因为是离散的打分值）
4. **不处理** — 保留缺失值，后续分析时自动跳过。适合只做频率统计和交叉分析时

**必须等用户选择后再执行。**

```python
# 根据用户选择执行缺失值处理
if len(null_cols) > 0:
    n_before = len(df_numeric)

    # 方案1: 删除缺失行
    df_numeric = df_numeric.dropna()
    print(f"  删除缺失行: {n_before} → {len(df_numeric)} 行")

    # 方案2: 中位数填充
    for col in null_cols.index:
        df_numeric[col] = df_numeric[col].fillna(df_numeric[col].median())
    print(f"  中位数填充完成")

    # 方案3: 众数填充
    for col in null_cols.index:
        mode_val = df_numeric[col].mode()[0]
        df_numeric[col] = df_numeric[col].fillna(mode_val)
    print(f"  众数填充完成")

    # 方案4: 不处理
    # pass
```

##### 🔄 交互点 S5.5-B：异常值处理

```python
# ===== 异常值检查 =====
print(f"\n{'='*70}")
print("🔍 异常值检查")
print(f"{'='*70}")

outlier_info = {}
for col in df_numeric.select_dtypes(include=[np.number]).columns:
    Q1 = df_numeric[col].quantile(0.25)
    Q3 = df_numeric[col].quantile(0.75)
    IQR = Q3 - Q1
    if IQR == 0:
        continue  # 跳过常量列或量表列（IQR=0 说明分布过于集中）
    lower = Q1 - 1.5 * IQR
    upper = Q3 + 1.5 * IQR
    outlier_mask = (df_numeric[col] < lower) | (df_numeric[col] > upper)
    n_outliers = outlier_mask.sum()
    if n_outliers > 0:
        outlier_info[col] = {
            'count': n_outliers,
            'pct': n_outliers / len(df_numeric) * 100,
            'lower': lower,
            'upper': upper,
            'mask': outlier_mask,
        }
        print(f"  {col[:35]}: {n_outliers} 个异常值 ({n_outliers/len(df_numeric)*100:.1f}%)  正常范围 [{lower:.1f}, {upper:.1f}]")

if not outlier_info:
    print("  ✅ 未检测到异常值（注：有序量表列通常不会有 IQR 异常值）")
```

如果存在异常值，向用户提问：

> 📊 数值化后的数据存在异常值。注意：对于有序量表题（如1-5分），异常值通常意味着选择了极端选项，未必需要处理。请选择：

选项包括：
1. **保留所有异常值** — 问卷数据的"异常值"往往是真实的极端态度，建议保留
2. **删除异常值所在行** — 移除这些受访者的数据
3. **缩尾处理（Winsorize）** — 将极端值替换为边界值
4. **仅处理人口统计/数值型变量的异常值** — 保留量表题异常值，只处理年龄/收入等连续变量

**必须等用户选择后再执行。**

```python
# 根据用户选择执行异常值处理
if outlier_info:
    n_before = len(df_numeric)

    # 方案1: 保留（推荐）
    # pass

    # 方案2: 删除
    all_outlier_mask = pd.Series(False, index=df_numeric.index)
    for col, info in outlier_info.items():
        all_outlier_mask |= info['mask']
    df_numeric = df_numeric[~all_outlier_mask]
    print(f"  删除 {all_outlier_mask.sum()} 行异常值")

    # 方案3: 缩尾
    for col, info in outlier_info.items():
        df_numeric[col] = df_numeric[col].clip(lower=info['lower'], upper=info['upper'])

    # 方案4: 仅处理非量表列
    ordinal_col_set = set(ep['id'][:40] for ep in encoding_plan if ep['method'] == 'ordinal')
    for col, info in outlier_info.items():
        if col not in ordinal_col_set:
            df_numeric[col] = df_numeric[col].clip(lower=info['lower'], upper=info['upper'])
            print(f"  {col}: 缩尾处理")
        else:
            print(f"  {col}: 量表题，保留原值")

    print(f"\n✅ 异常值处理完成: {n_before} 行 → {len(df_numeric)} 行")

df_numeric.to_csv('intermediate_data/S5.5_数值化完成.csv', index=False)
print(f"\n✅ df_numeric 已就绪，可用于后续高级分析（相关、回归、聚类等）")
```

---

### 阶段 S6：高级分析（可选）

> **前置条件**：S5.5 已完成数值化转换，`df_numeric` 已就绪。S6 的所有量化分析均基于 `df_numeric`。

#### 🔄 交互点 S6-A：高级分析菜单

向用户提问（多选）：
1. **相关性分析** — 量表题之间的 Spearman 相关矩阵 + 热力图
2. **回归分析** — 以某道题为因变量，分析其影响因素
3. **综合指数构建** — 将多道量表题合成综合指数
4. **聚类/画像分析** — 基于回答模式进行人群聚类
5. **跳过** — 直接生成报告

#### S6.1 量表题相关性分析

```python
# 从 df_numeric 中筛选有序量表编码的列（序数编码的列）
ordinal_cols = [ep['id'][:40] for ep in encoding_plan if ep['method'] == 'ordinal']
ordinal_cols = [c for c in ordinal_cols if c in df_numeric.columns]

if len(ordinal_cols) >= 2:
    corr = df_numeric[ordinal_cols].corr(method='spearman')

    plt.figure(figsize=(max(10, len(ordinal_cols)*0.8), max(8, len(ordinal_cols)*0.6)))
    sns.heatmap(corr, annot=True, cmap='RdBu_r', center=0, fmt='.2f', vmin=-1, vmax=1,
                xticklabels=[c[:20] for c in ordinal_cols],
                yticklabels=[c[:20] for c in ordinal_cols])
    plt.title('有序量表题 Spearman 相关矩阵')
    plt.tight_layout()
    plt.savefig('survey_plots/ordinal_correlation.png', dpi=150)
    plt.close()

    # 输出强相关对
    print("\n📊 显著相关的题目对 (|r| >= 0.3):")
    for i in range(len(ordinal_cols)):
        for j in range(i+1, len(ordinal_cols)):
            r = corr.iloc[i, j]
            if abs(r) >= 0.3:
                print(f"  {ordinal_cols[i][:25]} × {ordinal_cols[j][:25]}: r={r:.3f}")
else:
    print("⚠️ 有序量表题不足 2 道，无法做相关性分析")
```

#### S6.2 问卷回归分析 ⚠️ 必须交互

交互步骤（编码已在 S5.5 完成，此处仅需）：
- **S6-B1**: 选择因变量（Y）和自变量（X）— 从 `df_numeric` 的列中选择
- **S6-B2**: 缺失值处理方式（删除/均值填充/中位数填充/众数填充）
- **S6-B3**: 标准化处理方式（不标准化/Z-score/Min-Max/Robust）

```python
import statsmodels.api as sm

# 基于 df_numeric 的回归分析（数据已经是数值型）
y = df_numeric[y_col].dropna()
X = df_numeric[x_cols].loc[y.index]

# 缺失值处理（按用户选择）
# ... (根据用户选择执行)

# 标准化处理（按用户选择）
# ... (根据用户选择执行)

# 自动选择模型
y_nunique = y.nunique()
if y_nunique == 2:
    # 二分类 → Logistic 回归
    from sklearn.linear_model import LogisticRegression
    model = LogisticRegression(max_iter=1000)
    model.fit(X, y)
    print("📊 Logistic 回归结果（二分类因变量）:")
elif y_nunique <= 5:
    # 有序因变量 → 有序 Logistic 回归
    from statsmodels.miscmodels.ordinal_model import OrderedModel
    model = OrderedModel(y, X, distr='logit')
    result = model.fit(method='bfgs', disp=False)
    print("📊 有序 Logistic 回归结果（因变量类别 3 到 5）:")
    print(result.summary())
else:
    # 连续/高类别 → OLS 回归
    X_const = sm.add_constant(X)
    model = sm.OLS(y, X_const).fit()
    print("📊 OLS 回归结果:")
    print(model.summary())
```

#### S6.3 综合评分/指数构建

```python
# 基于 df_numeric 中的有序量表列构建综合指数
if len(ordinal_cols) >= 2:
    # ===== S6.3.1 Cronbach's Alpha（总体 + 分维度）=====
    def cronbach_alpha(data):
        """计算 Cronbach's Alpha 系数"""
        k = data.shape[1]
        if k < 2:
            return float('nan')
        item_vars = data.var()
        total_var = data.sum(axis=1).var()
        if total_var == 0:
            return float('nan')
        return (k / (k - 1)) * (1 - item_vars.sum() / total_var)

    # 总体 Alpha
    alpha_total = cronbach_alpha(df_numeric[ordinal_cols].dropna())
    print(f"\n📊 总体 Cronbach's Alpha = {alpha_total:.3f}")
    if alpha_total >= 0.9:
        print("  ✅ 内部一致性极好")
    elif alpha_total >= 0.7:
        print("  ✅ 内部一致性良好，适合合成综合指数")
    elif alpha_total >= 0.6:
        print("  ⚠️ 内部一致性可接受，合成指数需谨慎")
    else:
        print("  ❌ 内部一致性差，不建议直接合成综合指数")

    # 逐题删除后 Alpha（Item-Total Analysis）
    print(f"\n📋 逐题删除分析（若删除该题后 Alpha 上升，说明该题与量表不一致）:")
    print(f"  {'题目':<35} {'删除后Alpha':>10} {'变化':>8}")
    print("  " + "-" * 55)
    for col in ordinal_cols:
        remaining = [c for c in ordinal_cols if c != col]
        if len(remaining) >= 2:
            alpha_without = cronbach_alpha(df_numeric[remaining].dropna())
            change = alpha_without - alpha_total
            flag = ' ⚠️ 建议删除' if change > 0.02 else ''
            print(f"  {col[:35]:<35} {alpha_without:>10.3f} {change:>+8.3f}{flag}")

    # ===== S6.3.2 探索性因子分析（EFA）=====
    print(f"\n{'='*70}")
    print("📊 探索性因子分析（EFA）")
    print(f"{'='*70}")

    try:
        from factor_analyzer import FactorAnalyzer
        from factor_analyzer.factor_analyzer import calculate_bartlett_sphericity, calculate_kmo

        fa_data = df_numeric[ordinal_cols].dropna()

        # KMO 检验
        kmo_all, kmo_model = calculate_kmo(fa_data)
        print(f"\n  KMO 检验: {kmo_model:.3f}", end='')
        if kmo_model >= 0.8:
            print(" ✅ 非常适合因子分析")
        elif kmo_model >= 0.6:
            print(" ✅ 适合因子分析")
        else:
            print(" ⚠️ 不太适合因子分析")

        # Bartlett 球形检验
        chi_square, p_value = calculate_bartlett_sphericity(fa_data)
        print(f"  Bartlett 球形检验: χ²={chi_square:.2f}, p={p_value:.4e}", end='')
        if p_value < 0.05:
            print(" ✅ 变量间存在相关性")
        else:
            print(" ❌ 变量间相关性不足")

        if kmo_model >= 0.6 and p_value < 0.05:
            # 确定因子数（特征值 > 1 准则）
            fa_initial = FactorAnalyzer(rotation=None, n_factors=len(ordinal_cols))
            fa_initial.fit(fa_data)
            ev = fa_initial.get_eigenvalues()[0]
            n_factors = sum(1 for e in ev if e > 1)
            n_factors = max(1, min(n_factors, len(ordinal_cols) // 2))

            print(f"\n  特征值 > 1 的因子数: {n_factors}")
            print(f"  特征值: {', '.join(f'{e:.2f}' for e in ev[:min(8, len(ev))])}")

            # 执行因子分析（Varimax 旋转）
            fa = FactorAnalyzer(rotation='varimax', n_factors=n_factors)
            fa.fit(fa_data)
            loadings = pd.DataFrame(
                fa.loadings_,
                index=ordinal_cols,
                columns=[f'因子{i+1}' for i in range(n_factors)]
            )
            variance = fa.get_factor_variance()

            print(f"\n  旋转后因子载荷矩阵（Varimax）:")
            print(loadings.round(3).to_string())
            print(f"\n  各因子解释方差比例: {', '.join(f'{v:.1%}' for v in variance[1])}")
            print(f"  累计解释方差: {sum(variance[1]):.1%}")

            # 分维度 Cronbach's Alpha
            print(f"\n📋 分维度信度（每个因子的 Cronbach's Alpha）:")
            for factor_idx in range(n_factors):
                # 载荷绝对值 > 0.4 的题归入该因子
                factor_items = loadings.index[loadings.iloc[:, factor_idx].abs() > 0.4].tolist()
                if len(factor_items) >= 2:
                    alpha_dim = cronbach_alpha(df_numeric[factor_items].dropna())
                    print(f"  因子{factor_idx+1} ({len(factor_items)}题): Alpha = {alpha_dim:.3f}  题目: {', '.join(c[:20] for c in factor_items)}")
                else:
                    print(f"  因子{factor_idx+1}: 仅{len(factor_items)}题，无法计算 Alpha")

            # 保存因子得分
            scores = fa.transform(fa_data)
            for i in range(n_factors):
                df_numeric.loc[fa_data.index, f'因子{i+1}得分'] = scores[:, i]
            print(f"\n  ✅ 因子得分已添加到 df_numeric")

    except ImportError:
        print("  ⚠️ 需要安装 factor_analyzer 库: pip install factor-analyzer")
        print("  跳过因子分析，仅使用简单均值法构建综合指数")
    except TypeError as e:
        # factor-analyzer 0.5.1 调用 check_array(force_all_finite=...)，较新的 scikit-learn 已不接受该参数
        print(f"  ⚠️ factor_analyzer 与当前 scikit-learn 版本不兼容（{e}）")
        print("  跳过因子分析，仅使用简单均值法构建综合指数")

    # ===== S6.3.3 简单均值法（兜底）=====
    df_numeric['综合指数_均值'] = df_numeric[ordinal_cols].mean(axis=1)
    print(f"\n📊 综合指数（简单均值法）已生成: 均值={df_numeric['综合指数_均值'].mean():.2f}, 标准差={df_numeric['综合指数_均值'].std():.2f}")

    # 按维度分组对比
    for dim in cross_dims:
        dim_col = f'{dim}_分组' if f'{dim}_分组' in df.columns else dim
        if dim_col in df.columns:
            group_means = df_numeric.groupby(df[dim_col])['综合指数_均值'].agg(['mean', 'std', 'count'])
            print(f"\n  综合指数 × {dim}:")
            print(group_means.round(3).to_string())
```

#### S6.4 聚类/画像分析

```python
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

# 基于 df_numeric 做聚类
cluster_cols = ordinal_cols  # 或用户选定的列
X_cluster = df_numeric[cluster_cols].dropna()
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X_cluster)

# 肘部法确定 K
inertias = []
for k in range(2, min(8, len(X_cluster))):
    km = KMeans(n_clusters=k, random_state=42, n_init=10)
    km.fit(X_scaled)
    inertias.append(km.inertia_)

# 聚类并输出画像
best_k = 3  # 或由肘部法确定
km = KMeans(n_clusters=best_k, random_state=42, n_init=10)
df_numeric.loc[X_cluster.index, '聚类标签'] = km.fit_predict(X_scaled)

print(f"\n📊 {best_k} 类人群画像:")
for label in range(best_k):
    mask = df_numeric['聚类标签'] == label
    print(f"\n--- 群体 {label+1} ({mask.sum()} 人, {mask.sum()/len(X_cluster)*100:.1f}%) ---")
    print(df_numeric.loc[mask, cluster_cols].mean().round(2).to_string())
```

---

### 阶段 S7：报告生成与输出

#### 🔄 交互点 5：请用户选择输出格式

1. **Markdown 报告** → `survey_report.md`
2. **纯数据表格** → `survey_tables.xlsx`
3. **两者都要**

报告结构：调研概要 → 样本结构 → 核心发现摘要 → 逐题分析 → 交叉分析汇总 → **数值化编码方案** → 高级分析 → 结论与建议
