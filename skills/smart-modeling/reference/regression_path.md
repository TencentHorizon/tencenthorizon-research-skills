# 📈 回归路径（阶段 R2 ~ R8）

当 `data_type == "regression"` 时，按以下阶段执行。

**核心原则：先诊断，再建模，后验证。**

```
阶段 R2 EDA → R2.5 变量选择 → R3 预处理 → R4 前置诊断
  → R5 OLS建模 → R6 残差诊断 → R7 高级建模 → R8 报告
```

---

### 阶段 R2：探索性数据分析（EDA）

1. 计算描述性统计（均值、标准差、最小值、最大值、分位数）
2. 计算所有数值变量之间的 Pearson 相关系数矩阵
3. 生成以下可视化并保存到 `regression_plots/` 目录：
   - 相关系数热力图 (`correlation_heatmap.png`)
   - 目标变量分布直方图 (`target_distribution.png`)
   - 关键变量散点图矩阵 (`scatter_matrix.png`)
   - 箱线图检查异常值 (`boxplots.png`)
4. 向用户报告关键发现：高相关性变量对、可能的多重共线性预警

```python
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import os

os.makedirs('regression_plots', exist_ok=True)
plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'SimHei',
                                   'Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

numeric_df = df.select_dtypes(include=[np.number])
corr = numeric_df.corr()

# 相关系数热力图
plt.figure(figsize=(10, 8))
sns.heatmap(corr, annot=True, cmap='RdBu_r', center=0, fmt='.2f')
plt.title('Correlation Matrix Heatmap')
plt.tight_layout()
plt.savefig('regression_plots/correlation_heatmap.png', dpi=150)
plt.close()

# 目标变量分布
plt.figure(figsize=(8, 5))
df[target_col].hist(bins=30, edgecolor='black')
plt.title(f'Distribution of {target_col}')
plt.xlabel(target_col)
plt.ylabel('Frequency')
plt.tight_layout()
plt.savefig('regression_plots/target_distribution.png', dpi=150)
plt.close()

# 箱线图
fig, axes = plt.subplots(1, min(len(numeric_df.columns), 6), figsize=(15, 5))
for i, col in enumerate(numeric_df.columns[:6]):
    if hasattr(axes, '__len__'):
        numeric_df[col].plot(kind='box', ax=axes[i])
        axes[i].set_title(col)
    else:
        numeric_df[col].plot(kind='box', ax=axes)
        axes.set_title(col)
plt.tight_layout()
plt.savefig('regression_plots/boxplots.png', dpi=150)
plt.close()

print("可视化图表已保存到 regression_plots/ 目录")
print(f"\n相关系数矩阵:\n{corr}")

# 高相关性预警
high_corr = []
for i in range(len(corr.columns)):
    for j in range(i+1, len(corr.columns)):
        if abs(corr.iloc[i, j]) > 0.7:
            high_corr.append((corr.columns[i], corr.columns[j], corr.iloc[i, j]))
if high_corr:
    print("\n⚠️ 高相关性变量对 (|r| > 0.7):")
    for c1, c2, r in high_corr:
        print(f"  {c1} ↔ {c2}: r = {r:.3f}")
```

---

### 阶段 R2.5：变量选择交互 ⚠️ 必须交互

在EDA之后、预处理之前，**必须与用户确认因变量（Y）和自变量（X）**。

#### 🔄 交互点 R-A：选择因变量（Y）和自变量（X）

首先展示数据概览，然后请用户选择：

```python
# 展示所有可用变量
print("=" * 70)
print("📌 变量选择")
print("=" * 70)

# 数值型变量
numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
print(f"\n数值型变量 ({len(numeric_cols)}):")
for i, col in enumerate(numeric_cols, 1):
    print(f"  {i}. {col}  (均值={df[col].mean():.2f}, 缺失={df[col].isnull().sum()})")

# 分类型变量
cat_cols = df.select_dtypes(exclude=[np.number]).columns.tolist()
print(f"\n分类型变量 ({len(cat_cols)}):")
for i, col in enumerate(cat_cols, 1):
    nunique = df[col].nunique()
    print(f"  {i}. {col}  ({nunique}个类别, 缺失={df[col].isnull().sum()})")
```

向用户提问：

> **请选择因变量（Y）：** 您想预测/解释哪个变量？
> - 选项列出主要候选变量
>
> **请选择自变量（X）：** 哪些变量作为解释变量？
> - 可选"全部数值型变量"
> - 可选"手动指定"并列出变量名
> - 可选"让我来选"自行输入

**必须等用户确认Y和X后才进入预处理。** 将用户选择存入 `target_col`（Y）和 `feature_columns`（X列表）。

---

### 阶段 R3：数据预处理 ⚠️ 每一步都需用户确认

根据阶段 R2 和 R2.5 的结果，**逐项向用户展示预处理方案并获得确认**。

#### 🔄 交互点 R-B：缺失值处理方式

首先展示缺失值现状：

```python
# 展示选定变量的缺失值情况
selected_cols = [target_col] + feature_columns
missing_info = []
for col in selected_cols:
    n_miss = df[col].isnull().sum()
    pct = n_miss / len(df) * 100
    if n_miss > 0:
        missing_info.append({'变量': col, '缺失数': n_miss, '缺失率': f'{pct:.1f}%'})

if missing_info:
    print("⚠️ 以下变量存在缺失值：")
    for m in missing_info:
        print(f"  {m['变量']}: {m['缺失数']}条 ({m['缺失率']})")
```

向用户提问，选项包括：
1. **删除缺失行（Listwise Deletion）** — 只保留完整数据行，适合缺失较少时
2. **均值/中位数填充（数值型）+ 众数填充（分类型）** — 简单快速，可能引入偏差
3. **多重插补（Multiple Imputation）** — 最严谨，但计算量大
4. **分变量决定** — 对每个缺失变量单独选择处理方式

**必须等用户选择后再执行缺失值处理。**

#### 🔄 交互点 R-C：名义变量（分类变量）处理方式

如果自变量中包含分类变量，展示情况并询问：

```python
cat_features = [col for col in feature_columns if not pd.api.types.is_numeric_dtype(df[col])]
if cat_features:
    print("📌 以下自变量为分类型，需要编码后才能纳入回归：")
    for col in cat_features:
        nunique = df[col].nunique()
        top3 = df[col].value_counts().head(3)
        print(f"  {col}: {nunique}个类别, 前3位: {dict(top3)}")
```

向用户提问，选项包括：
1. **独热编码（One-Hot / Dummy）** — 每个类别变为0/1列，适合类别数较少（<10）的变量
2. **标签编码（Label Encoding）** — 赋予整数值1,2,3...，仅适用于有自然顺序的变量（如学历、收入区间）
3. **排除这些变量** — 不将分类变量纳入回归模型
4. **分变量决定** — 有序变量用标签编码，无序变量用独热编码

如果有类别数很多的变量（>10个类别，如"行业"、"省份"），需特别提醒：
> ⚠️ 变量 "{col}" 有 {n} 个类别，独热编码会产生 {n-1} 个哑变量，可能导致维度过高。建议：合并小类别 或 排除该变量。

**必须等用户选择后再执行编码。**

#### 🔄 交互点 R-D：标准化处理方式

向用户提问，选项包括：
1. **Z-score 标准化（StandardScaler）** — 均值=0，标准差=1，适合OLS回归比较标准化系数
2. **Min-Max 归一化** — 缩放到[0,1]区间，适合变量量纲差异大时
3. **不做标准化** — 保留原始尺度，系数反映原始单位的变化
4. **仅对自变量标准化** — Y保持原始尺度，X标准化后系数可比

**必须等用户选择后再执行。** 若用户选择标准化，在报告中同时展示标准化系数和非标准化系数。

#### R3.5 异常值处理 ⚠️ 必须交互

首先检测异常值：

```python
# IQR 方法检测异常值
outlier_info = {}
for col in [target_col] + [c for c in feature_columns if pd.api.types.is_numeric_dtype(df[c])]:
    Q1 = df[col].quantile(0.25)
    Q3 = df[col].quantile(0.75)
    IQR = Q3 - Q1
    lower = Q1 - 1.5 * IQR
    upper = Q3 + 1.5 * IQR
    outlier_mask = (df[col] < lower) | (df[col] > upper)
    n_outliers = outlier_mask.sum()
    if n_outliers > 0:
        outlier_info[col] = {
            'count': n_outliers,
            'pct': n_outliers / len(df) * 100,
            'lower': lower,
            'upper': upper,
            'min': df[col].min(),
            'max': df[col].max(),
            'mask': outlier_mask,
        }
        print(f"  {col}: {n_outliers} 个异常值 ({n_outliers/len(df)*100:.1f}%)  范围 [{lower:.2f}, {upper:.2f}], 实际 [{df[col].min():.2f}, {df[col].max():.2f}]")

if not outlier_info:
    print("  ✅ 未检测到异常值")
```

展示异常值情况后，向用户提问处理方式：

> 📊 以上变量存在异常值（基于 1.5×IQR 准则）。请选择处理方式：

选项包括：
1. **保留所有异常值** — 不做任何处理，保持原始数据。适合异常值可能是真实极端情况时
2. **删除异常值所在行** — 直接移除包含异常值的观测。适合异常值可能是录入错误时
3. **缩尾处理（Winsorize）** — 将超出边界的值替换为边界值（如超过上限的替换为上限值）。适合保留样本量但减少极端影响
4. **分变量决定** — 对每个有异常值的变量单独选择处理方式

**必须等用户选择后再执行异常值处理。**

```python
# 根据用户选择执行异常值处理
n_before = len(df)

# 方案1: 保留（不做任何处理）
# pass

# 方案2: 删除异常值所在行
all_outlier_mask = pd.Series(False, index=df.index)
for col, info in outlier_info.items():
    all_outlier_mask |= info['mask']
df = df[~all_outlier_mask]
print(f"  删除 {all_outlier_mask.sum()} 行异常值，剩余 {len(df)} 行")

# 方案3: 缩尾处理（Winsorize）
for col, info in outlier_info.items():
    df[col] = df[col].clip(lower=info['lower'], upper=info['upper'])
    print(f"  {col}: 缩尾到 [{info['lower']:.2f}, {info['upper']:.2f}]")

# 方案4: 分变量决定 — 对每个变量单独询问用户（保留/删除/缩尾/排除该变量）

print(f"\n✅ 异常值处理完成: {n_before} 行 → {len(df)} 行")
df.to_csv('intermediate_data/R3.5_outlier_handled.csv', index=False)
```

#### R3.6 预处理汇总确认

在所有预处理完成后，向用户展示汇总表：

> | 处理项 | 方案 | 影响 |
> |--------|------|------|
> | 缺失值 | {用户选择} | 原{n}行 → 处理后{m}行 |
> | 分类变量 | {用户选择} | 新增{k}个哑变量 |
> | 标准化 | {用户选择} | 应用于{j}个变量 |
> | 异常值 | {用户选择} | 处理{p}个观测值 |

向用户展示预处理后的数据概况，确认无误后再进入建模阶段。

---

### 阶段 R4：前置诊断（建模前假设检验）⚠️ 关键步骤

**在拟合 OLS 之前，必须先检查回归分析的前提条件是否满足。**

#### R4.1 多重共线性检验（VIF）

```python
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor

X = df[feature_columns]
X_const = sm.add_constant(X)

vif_data = pd.DataFrame()
vif_data["Variable"] = X.columns
vif_data["VIF"] = [variance_inflation_factor(X_const.values, i) for i in range(1, X_const.shape[1])]
vif_data = vif_data.sort_values("VIF", ascending=False)
print(vif_data)
```

判断标准：
- VIF < 5: ✅ 无共线性问题
- 5 ≤ VIF ≤ 10: ⚠️ 中等共线性
- VIF > 10: ❌ 严重共线性，**必须先处理**

#### R4.2 变量分布检验（正态性）

```python
from scipy import stats as scipy_stats

y = df[target_col]
if len(y) < 5000:
    sw_stat, sw_p = scipy_stats.shapiro(y)
    print(f"因变量 Shapiro-Wilk 检验: W={sw_stat:.4f}, p={sw_p:.4f}")

print(f"偏度 (Skewness): {y.skew():.4f}")
print(f"峰度 (Kurtosis): {y.kurtosis():.4f}")

if abs(y.skew()) > 1:
    print("⚠️ 因变量严重偏态，建议尝试对数变换: log(Y)")
```

#### R4.3 线性关系检验

使用 LOWESS 平滑散点图检验 Y 与各 X 之间的线性关系，同时绘制偏残差图（Partial Residual Plot）。

```python
from statsmodels.nonparametric.smoothers_lowess import lowess as sm_lowess

os.makedirs('regression_plots', exist_ok=True)

n_features = len(feature_columns)
n_cols_plot = min(3, n_features)
n_rows_plot = (n_features + n_cols_plot - 1) // n_cols_plot

# --- LOWESS 散点图：Y vs 每个 X ---
fig, axes = plt.subplots(n_rows_plot, n_cols_plot,
                         figsize=(6 * n_cols_plot, 5 * n_rows_plot))
axes = np.array(axes).flatten() if n_features > 1 else [axes]

linearity_flags = {}
for idx, col in enumerate(feature_columns):
    ax = axes[idx]
    xi = df[col].values.astype(float)
    yi = y.values.astype(float)
    mask = np.isfinite(xi) & np.isfinite(yi)
    xi, yi = xi[mask], yi[mask]

    ax.scatter(xi, yi, alpha=0.4, s=15, label='观测值')
    # LOWESS 平滑
    lowess_result = sm_lowess(yi, xi, frac=0.6, return_sorted=True)
    ax.plot(lowess_result[:, 0], lowess_result[:, 1],
            color='red', linewidth=2, label='LOWESS')
    # 线性拟合参考线
    z = np.polyfit(xi, yi, 1)
    x_line = np.linspace(xi.min(), xi.max(), 100)
    ax.plot(x_line, np.polyval(z, x_line),
            color='green', linewidth=1.5, linestyle='--', label='线性拟合')

    ax.set_xlabel(col)
    ax.set_ylabel(target_col)
    ax.set_title(f'{target_col} vs {col}')
    ax.legend(fontsize=8)

    # 简易线性偏离度判定：LOWESS 与线性拟合的最大绝对偏差 / y 范围
    linear_pred = np.polyval(z, lowess_result[:, 0])
    max_dev = np.max(np.abs(lowess_result[:, 1] - linear_pred))
    y_range = yi.max() - yi.min() if yi.max() != yi.min() else 1.0
    deviation_ratio = max_dev / y_range
    linearity_flags[col] = '✅' if deviation_ratio < 0.10 else '⚠️'

# 隐藏多余子图
for idx in range(n_features, len(axes)):
    axes[idx].set_visible(False)
plt.tight_layout()
plt.savefig('regression_plots/lowess_scatter.png', dpi=150)
plt.close()
print("LOWESS 散点图已保存: regression_plots/lowess_scatter.png")

# --- 偏残差图（Component + Residual Plot）---
# 先拟合一次完整 OLS 以获取残差
X_pr = df[feature_columns]
X_pr_const = sm.add_constant(X_pr)
model_pr = sm.OLS(y, X_pr_const).fit()

fig, axes = plt.subplots(n_rows_plot, n_cols_plot,
                         figsize=(6 * n_cols_plot, 5 * n_rows_plot))
axes = np.array(axes).flatten() if n_features > 1 else [axes]

for idx, col in enumerate(feature_columns):
    ax = axes[idx]
    coef_idx = feature_columns.index(col) + 1  # +1 因为有截距项
    partial_resid = model_pr.resid + model_pr.params.iloc[coef_idx] * df[col]
    xi = df[col].values.astype(float)
    pri = partial_resid.values.astype(float)
    mask = np.isfinite(xi) & np.isfinite(pri)

    ax.scatter(xi[mask], pri[mask], alpha=0.4, s=15)
    # LOWESS 平滑
    lowess_pr = sm_lowess(pri[mask], xi[mask], frac=0.6, return_sorted=True)
    ax.plot(lowess_pr[:, 0], lowess_pr[:, 1], color='red', linewidth=2, label='LOWESS')
    ax.set_xlabel(col)
    ax.set_ylabel(f'偏残差 ({col})')
    ax.set_title(f'Partial Residual: {col}')
    ax.legend(fontsize=8)

for idx in range(n_features, len(axes)):
    axes[idx].set_visible(False)
plt.tight_layout()
plt.savefig('regression_plots/partial_residual_plots.png', dpi=150)
plt.close()
print("偏残差图已保存: regression_plots/partial_residual_plots.png")

for col, flag in linearity_flags.items():
    print(f"  {col}: 线性关系 {flag}")
```

#### R4.4 样本量充足性检验

检查样本量与自变量数的比值（n/p），推荐 n/p ≥ 10（保守建议 ≥ 20）。

```python
n_obs = len(df)
n_pred = len(feature_columns)
np_ratio = n_obs / n_pred if n_pred > 0 else float('inf')

print(f"\n📐 样本量充足性检验:")
print(f"  样本量 (n) = {n_obs}")
print(f"  自变量数 (p) = {n_pred}")
print(f"  n/p 比 = {safe_float(np_ratio):.1f}")

if np_ratio >= 20:
    sample_flag = '✅'
    print(f"  ✅ n/p ≥ 20，样本量充足")
elif np_ratio >= 10:
    sample_flag = '⚠️'
    print(f"  ⚠️ 10 ≤ n/p < 20，样本量基本满足但偏少，建议谨慎解读结果")
else:
    sample_flag = '❌'
    print(f"  ❌ n/p < 10，样本量不足，回归系数估计不稳定")
    print(f"     建议：减少自变量数量，或增加样本量至 {n_pred * 20} 以上")
```

#### R4.3b Ramsey RESET 检验

检验模型是否遗漏非线性项（功能形式误设检验）。

```python
from statsmodels.stats.diagnostic import linear_reset

# 使用阶段 R4.3 中拟合的 model_pr 进行 RESET 检验
reset_result = linear_reset(model_pr, power=3, use_f=True)
print(f"\n📐 Ramsey RESET 检验:")
print(f"  RESET F统计量: {safe_float(reset_result.fvalue):.4f}, p值: {safe_float(reset_result.pvalue):.4f}")

if reset_result.pvalue < 0.05:
    reset_flag = '❌'
    print("  ⚠️ RESET检验显著 (p < 0.05)，可能遗漏非线性项，建议添加多项式或交互项")
else:
    reset_flag = '✅'
    print("  ✅ RESET检验不显著，线性功能形式基本合适")
```

#### R4.5 前置诊断总结

| 检查项 | 方法 | 结果 | 状态 | 处理建议 |
|--------|------|------|------|---------|
| 多重共线性 | VIF | max=... | ✅/❌ | ... |
| 因变量分布 | Shapiro-Wilk + 偏度 | p=..., skew=... | ✅/❌ | ... |
| 线性关系 | 散点图 + LOWESS | 目视检查 | ✅/❌ | ... |
| 样本量充足 | n/p 比 | n/p=... | ✅/❌ | ... |
| 功能形式 | Ramsey RESET | F=..., p=... | ✅/❌ | ... |

---

### 阶段 R5：OLS 回归建模

```python
import statsmodels.api as sm

X = df[feature_columns]
y = df[target_col]
X_const = sm.add_constant(X)

model = sm.OLS(y, X_const).fit()
print(model.summary())
```

向用户展示：回归方程、R²、F检验、各系数显著性、标准化系数。

---

### 阶段 R6：残差诊断（建模后验证）

#### R6.1 异方差性检验（Breusch-Pagan）

```python
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.stattools import durbin_watson

bp_stat, bp_p, _, _ = het_breuschpagan(model.resid, model.model.exog)
print(f"\n📐 Breusch-Pagan 异方差检验:")
print(f"  BP统计量 = {safe_float(bp_stat):.4f}, p值 = {safe_float(bp_p):.4f}")

if bp_p < 0.05:
    bp_flag = '❌'
    print("  ⚠️ 存在异方差（p < 0.05），建议使用稳健标准误（HC3）或加权最小二乘")
else:
    bp_flag = '✅'
    print("  ✅ 未检测到显著异方差")
```

#### R6.2 残差正态性检验

```python
resid = model.resid
n_resid = len(resid)

# Shapiro-Wilk（适用于 n < 5000）
if n_resid < 5000:
    sw_resid_stat, sw_resid_p = scipy_stats.shapiro(resid)
    print(f"\n📐 残差正态性检验 (Shapiro-Wilk):")
    print(f"  W = {safe_float(sw_resid_stat):.4f}, p值 = {safe_float(sw_resid_p):.4f}")
else:
    # 大样本用 K-S 检验
    ks_stat, ks_p = scipy_stats.kstest(resid, 'norm', args=(resid.mean(), resid.std()))
    print(f"\n📐 残差正态性检验 (K-S, n >= 5000):")
    print(f"  D = {safe_float(ks_stat):.4f}, p值 = {safe_float(ks_p):.4f}")
    sw_resid_p = ks_p

# Jarque-Bera 检验（基于偏度和峰度）
jb_stat, jb_p = scipy_stats.jarque_bera(resid)[:2]
print(f"  Jarque-Bera: JB={safe_float(jb_stat):.4f}, p={safe_float(jb_p):.4f}")

resid_skew = resid.skew() if hasattr(resid, 'skew') else float(scipy_stats.skew(resid))
resid_kurt = resid.kurtosis() if hasattr(resid, 'kurtosis') else float(scipy_stats.kurtosis(resid))
print(f"  残差偏度 = {safe_float(resid_skew):.4f}")
print(f"  残差峰度 = {safe_float(resid_kurt):.4f}")

if sw_resid_p < 0.05:
    norm_flag = '❌'
    print("  ⚠️ 残差不服从正态分布（p < 0.05）")
else:
    norm_flag = '✅'
    print("  ✅ 残差近似正态分布")
```

#### R6.3 自相关检验（Durbin-Watson）

```python
dw = durbin_watson(model.resid)
print(f"\n📐 Durbin-Watson 自相关检验:")
print(f"  DW = {safe_float(dw):.4f}")

if dw < 1.5:
    dw_flag = '❌'
    print("  ⚠️ DW < 1.5，可能存在正自相关")
elif dw > 2.5:
    dw_flag = '❌'
    print("  ⚠️ DW > 2.5，可能存在负自相关")
else:
    dw_flag = '✅'
    print("  ✅ DW ≈ 2，无明显自相关")
```

#### R6.4 残差可视化面板（6 子图）

完整的 6 子图残差诊断面板，覆盖残差分布、正态性、异方差、影响力和杠杆值。

```python
from statsmodels.stats.outliers_influence import OLSInfluence
from statsmodels.nonparametric.smoothers_lowess import lowess as sm_lowess
from scipy.stats import probplot, norm as sp_norm

influence = OLSInfluence(model)
std_resid = influence.resid_studentized_internal
cooks_d = influence.cooks_distance[0]
leverage = influence.hat_matrix_diag
fitted = model.fittedvalues

fig, axes = plt.subplots(2, 3, figsize=(18, 11))

# ① Residuals vs Fitted
ax = axes[0, 0]
ax.scatter(fitted, model.resid, alpha=0.5, s=15)
lowess_rv = sm_lowess(model.resid.values, fitted.values, frac=0.6, return_sorted=True)
ax.plot(lowess_rv[:, 0], lowess_rv[:, 1], color='red', linewidth=2)
ax.axhline(y=0, color='grey', linestyle='--', linewidth=1)
ax.set_xlabel('Fitted Values')
ax.set_ylabel('Residuals')
ax.set_title('① Residuals vs Fitted')

# ② Normal Q-Q Plot
ax = axes[0, 1]
(osm, osr), (slope, intercept, r_qq) = probplot(model.resid, dist="norm")
ax.scatter(osm, osr, alpha=0.5, s=15, color='steelblue')
qq_line = slope * np.array(osm) + intercept
ax.plot(osm, qq_line, color='red', linewidth=1.5)
ax.set_xlabel('Theoretical Quantiles')
ax.set_ylabel('Sample Quantiles')
ax.set_title('② Normal Q-Q Plot')

# ③ Scale-Location（√|标准化残差| vs 拟合值）
ax = axes[0, 2]
sqrt_abs_std_resid = np.sqrt(np.abs(std_resid))
ax.scatter(fitted, sqrt_abs_std_resid, alpha=0.5, s=15)
lowess_sl = sm_lowess(sqrt_abs_std_resid, fitted.values, frac=0.6, return_sorted=True)
ax.plot(lowess_sl[:, 0], lowess_sl[:, 1], color='red', linewidth=2)
ax.set_xlabel('Fitted Values')
ax.set_ylabel('√|Standardized Residuals|')
ax.set_title('③ Scale-Location')

# ④ Cook's Distance 茎叶图
ax = axes[1, 0]
ax.stem(range(len(cooks_d)), cooks_d, markerfmt=',', linefmt='C0-', basefmt='C7-')
cooks_threshold = 4 / len(cooks_d)
ax.axhline(y=cooks_threshold, color='red', linestyle='--',
           label=f'阈值 4/n = {cooks_threshold:.4f}')
n_influential = int(np.sum(cooks_d > cooks_threshold))
ax.set_xlabel('Observation Index')
ax.set_ylabel("Cook's Distance")
ax.set_title(f"④ Cook's Distance ({n_influential} influential)")
ax.legend(fontsize=8)

# ⑤ 残差直方图 + 正态叠加曲线
ax = axes[1, 1]
ax.hist(model.resid, bins=30, density=True, edgecolor='black', alpha=0.7, label='残差分布')
xmin, xmax = ax.get_xlim()
x_norm = np.linspace(xmin, xmax, 200)
mu_r, sigma_r = model.resid.mean(), model.resid.std()
ax.plot(x_norm, sp_norm.pdf(x_norm, mu_r, sigma_r),
        color='red', linewidth=2, label='正态曲线')
ax.set_xlabel('Residuals')
ax.set_ylabel('Density')
ax.set_title('⑤ Residual Histogram')
ax.legend(fontsize=8)

# ⑥ Leverage vs Standardized Residuals
ax = axes[1, 2]
ax.scatter(leverage, std_resid, alpha=0.5, s=15)
ax.axhline(y=0, color='grey', linestyle='--', linewidth=0.8)
ax.axhline(y=2, color='red', linestyle='--', linewidth=0.8, alpha=0.5)
ax.axhline(y=-2, color='red', linestyle='--', linewidth=0.8, alpha=0.5)
p_params = model.df_model + 1  # 参数个数（含截距）
leverage_threshold = 2 * p_params / len(model.resid)
ax.axvline(x=leverage_threshold, color='orange', linestyle='--', linewidth=0.8,
           label=f'杠杆阈值 2p/n={leverage_threshold:.3f}')
ax.set_xlabel('Leverage')
ax.set_ylabel('Standardized Residuals')
ax.set_title('⑥ Leverage vs Std Residuals')
ax.legend(fontsize=8)

plt.tight_layout()
plt.savefig('regression_plots/residual_diagnostics.png', dpi=150)
plt.close()
print("✅ 残差诊断 6 子图面板已保存: regression_plots/residual_diagnostics.png")
```

#### R6.4b HC3 稳健标准误修正

当 Breusch-Pagan 检验检测到异方差时，自动输出 HC3 稳健标准误修正后的回归结果。

```python
if bp_p < 0.05:
    robust_model = model.get_robustcov_results(cov_type='HC3')
    print("\n⚠️ 检测到异方差，以下为 HC3 稳健标准误修正结果：")
    print(robust_model.summary())
    print("\n📌 提示：HC3 修正后的标准误和 p 值更可靠，建议以此为准。")
    print("   若异方差严重，还可考虑加权最小二乘（WLS）或对因变量取对数。")
else:
    print("\n✅ Breusch-Pagan 不显著，OLS 标准误有效，无需 HC3 修正。")
```

#### R6.5 残差诊断总结

```python
resid_normality_flag = '✅' if sw_resid_p >= 0.05 else '⚠️'
cooks_flag = '✅' if n_influential == 0 else f'⚠️ ({n_influential}个)'

print("\n" + "=" * 70)
print("📋 R6 残差诊断总结")
print("=" * 70)

diag_rows = [
    ("异方差性", "Breusch-Pagan", f"BP={safe_float(bp_stat):.4f}, p={safe_float(bp_p):.4f}", bp_flag,
     "若显著 → HC3稳健标准误 / WLS"),
    ("残差正态性", "Shapiro-Wilk / JB",
     f"p={safe_float(sw_resid_p):.4f}, skew={safe_float(resid_skew):.3f}", resid_normality_flag,
     "若偏态 → 对Y取对数 / Box-Cox"),
    ("自相关", "Durbin-Watson", f"DW={safe_float(dw):.4f}", dw_flag,
     "若显著 → GLS / Newey-West HAC"),
    ("高影响点", "Cook's Distance", f"{n_influential}个 > 4/n", cooks_flag,
     "检查异常值是否为数据错误"),
]

print(f"| {'检查项':<12} | {'方法':<20} | {'结果':<30} | {'状态':<4} | {'处理建议':<24} |")
print(f"|{'-'*14}|{'-'*22}|{'-'*32}|{'-'*6}|{'-'*26}|")
for item, method, result, flag, advice in diag_rows:
    print(f"| {item:<10} | {method:<20} | {result:<28} | {flag:<3} | {advice:<22} |")
```

---

### 阶段 R7：高级建模

> ⚠️ **numpy 类型安全提示**：`StandardScaler` 的 `.mean_`, `.scale_`, `.var_` 以及
> sklearn 模型的 `.alpha_`, `.l1_ratio_` 等属性返回的都是 **numpy ndarray**（即使只含 1 个元素）。
> 在 f-string / `format()` 中使用 `:.2f` 等格式符时必须先转为 Python float，否则会抛出
> `TypeError: unsupported format string passed to numpy.ndarray.__format__`。
>
> **统一做法**：使用 `float(val)` 或下方的 `safe_float()` 辅助函数。

```python
# --- 工具函数（放在脚本开头或公共模块中）---
def safe_float(val):
    """将 numpy 标量/数组安全转为 Python float。"""
    import numpy as np
    if isinstance(val, np.ndarray):
        return float(val.flat[0])
    return float(val)
```

#### R7.1 标准化系数→原始尺度转换

当同时对 X 和 Y 做了 StandardScaler 时，需要将标准化空间的系数转换回原始尺度：

```python
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression

scaler_X = StandardScaler()
scaler_y = StandardScaler()
X_scaled = scaler_X.fit_transform(X_raw)
y_scaled = scaler_y.fit_transform(y_raw.values.reshape(-1, 1)).ravel()

std_lr_model = LinearRegression().fit(X_scaled, y_scaled)  # 另起变量名，避免覆盖 R5 的 OLS 结果 model

# ⚠️ 关键：用 safe_float() 取出标量，避免 f-string 格式化报错
coefs_raw = std_lr_model.coef_ * safe_float(scaler_y.scale_) / scaler_X.scale_
intercept_raw = (safe_float(scaler_y.mean_)
                 + safe_float(scaler_y.scale_) * std_lr_model.intercept_
                 - float(np.sum(coefs_raw * scaler_X.mean_)))

# 现在可以安全地格式化输出
print(f"截距 = {intercept_raw:.4f}")
for i, feat in enumerate(feature_columns):
    print(f"  {feat}: 原始系数 = {float(coefs_raw[i]):+.4f}")
```

#### R7.2 Ridge / Lasso / ElasticNet 正则化回归（交叉验证）

```python
from sklearn.linear_model import RidgeCV, LassoCV, ElasticNetCV
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.model_selection import cross_val_score
from sklearn.preprocessing import StandardScaler

# 标准化（正则化回归必须先标准化）
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# --- Ridge 回归 ---
ridge_alphas = np.logspace(-4, 4, 20)
ridge = RidgeCV(alphas=ridge_alphas, cv=5, scoring='r2')
ridge.fit(X_scaled, y)
ridge_pred = ridge.predict(X_scaled)
ridge_cv_scores = cross_val_score(ridge, X_scaled, y, cv=5, scoring='r2')

print("=" * 60)
print("📌 Ridge 回归")
print(f"  最优 alpha = {safe_float(ridge.alpha_):.6f}")
print(f"  R² = {safe_float(r2_score(y, ridge_pred)):.4f}")
print(f"  RMSE = {safe_float(np.sqrt(mean_squared_error(y, ridge_pred))):.4f}")
print(f"  MAE = {safe_float(mean_absolute_error(y, ridge_pred)):.4f}")
print(f"  5-fold CV R² = {safe_float(ridge_cv_scores.mean()):.4f} ± {safe_float(ridge_cv_scores.std()):.4f}")

# --- Lasso 回归 ---
lasso_alphas = np.logspace(-4, 2, 50)
lasso = LassoCV(alphas=lasso_alphas, cv=5, max_iter=10000, random_state=42)
lasso.fit(X_scaled, y)
lasso_pred = lasso.predict(X_scaled)
lasso_cv_scores = cross_val_score(lasso, X_scaled, y, cv=5, scoring='r2')

print("\n" + "=" * 60)
print("📌 Lasso 回归")
print(f"  最优 alpha = {safe_float(lasso.alpha_):.6f}")
print(f"  R² = {safe_float(r2_score(y, lasso_pred)):.4f}")
print(f"  RMSE = {safe_float(np.sqrt(mean_squared_error(y, lasso_pred))):.4f}")
print(f"  MAE = {safe_float(mean_absolute_error(y, lasso_pred)):.4f}")
print(f"  5-fold CV R² = {safe_float(lasso_cv_scores.mean()):.4f} ± {safe_float(lasso_cv_scores.std()):.4f}")

# Lasso 特征选择结果
lasso_coefs = pd.DataFrame({
    '变量': feature_columns,
    'Lasso系数': lasso.coef_
})
selected = lasso_coefs[lasso_coefs['Lasso系数'] != 0].sort_values('Lasso系数', key=abs, ascending=False)
excluded = lasso_coefs[lasso_coefs['Lasso系数'] == 0]
print(f"\n  Lasso 选出 {len(selected)}/{len(feature_columns)} 个变量:")
for _, row in selected.iterrows():
    print(f"    {row['变量']}: {safe_float(row['Lasso系数']):+.4f}")
if len(excluded) > 0:
    print(f"  被排除的变量: {', '.join(excluded['变量'].tolist())}")

# --- ElasticNet 回归 ---
enet = ElasticNetCV(
    l1_ratio=[0.1, 0.3, 0.5, 0.7, 0.9],
    alphas=np.logspace(-4, 2, 50),
    cv=5, max_iter=10000, random_state=42
)
enet.fit(X_scaled, y)
enet_pred = enet.predict(X_scaled)
enet_cv_scores = cross_val_score(enet, X_scaled, y, cv=5, scoring='r2')

print("\n" + "=" * 60)
print("📌 ElasticNet 回归")
print(f"  最优 alpha = {safe_float(enet.alpha_):.6f}")
print(f"  最优 l1_ratio = {safe_float(enet.l1_ratio_):.2f}")
print(f"  R² = {safe_float(r2_score(y, enet_pred)):.4f}")
print(f"  RMSE = {safe_float(np.sqrt(mean_squared_error(y, enet_pred))):.4f}")
print(f"  MAE = {safe_float(mean_absolute_error(y, enet_pred)):.4f}")
print(f"  5-fold CV R² = {safe_float(enet_cv_scores.mean()):.4f} ± {safe_float(enet_cv_scores.std()):.4f}")
```

#### R7.3 逐步回归（基于 AIC，前向 + 后向）

```python
def stepwise_aic(X, y, feature_names, direction='both'):
    """
    基于 AIC 的逐步回归（前向 + 后向混合）。
    返回选中特征列表和最终模型。
    """
    import statsmodels.api as sm

    remaining = list(feature_names)
    selected = []
    current_aic = np.inf

    # 仅截距模型的 AIC
    X_const_only = sm.add_constant(pd.DataFrame(np.ones(len(y)), columns=['const']))
    null_model = sm.OLS(y, sm.add_constant(np.ones(len(y)))).fit()
    current_aic = null_model.aic
    best_model = null_model

    print("📌 逐步回归 (AIC)")
    print(f"  起始 AIC (仅截距): {safe_float(current_aic):.2f}")

    step = 0
    while True:
        step += 1
        improved = False

        # --- 前向步骤：尝试加入变量 ---
        best_new_aic = current_aic
        best_candidate = None
        for candidate in remaining:
            trial_features = selected + [candidate]
            X_trial = sm.add_constant(X[trial_features])
            try:
                trial_model = sm.OLS(y, X_trial).fit()
                if trial_model.aic < best_new_aic:
                    best_new_aic = trial_model.aic
                    best_candidate = candidate
            except Exception:
                continue

        if best_candidate is not None:
            selected.append(best_candidate)
            remaining.remove(best_candidate)
            current_aic = best_new_aic
            X_current = sm.add_constant(X[selected])
            best_model = sm.OLS(y, X_current).fit()
            improved = True
            print(f"  Step {step} [+{best_candidate}] AIC={safe_float(current_aic):.2f}")

        # --- 后向步骤：尝试移除变量 ---
        if direction == 'both' and len(selected) > 1:
            best_drop_aic = current_aic
            worst_feature = None
            for candidate in selected:
                trial_features = [f for f in selected if f != candidate]
                X_trial = sm.add_constant(X[trial_features])
                try:
                    trial_model = sm.OLS(y, X_trial).fit()
                    if trial_model.aic < best_drop_aic:
                        best_drop_aic = trial_model.aic
                        worst_feature = candidate
                except Exception:
                    continue

            if worst_feature is not None:
                selected.remove(worst_feature)
                remaining.append(worst_feature)
                current_aic = best_drop_aic
                X_current = sm.add_constant(X[selected])
                best_model = sm.OLS(y, X_current).fit()
                improved = True
                print(f"  Step {step} [-{worst_feature}] AIC={safe_float(current_aic):.2f}")

        if not improved:
            break

    print(f"\n  最终选择 {len(selected)} 个变量: {selected}")
    print(f"  最终 AIC = {safe_float(current_aic):.2f}")
    return selected, best_model

# 执行逐步回归
step_features, step_model = stepwise_aic(X, y, feature_columns, direction='both')
step_pred = step_model.predict(sm.add_constant(X[step_features]))
step_cv_r2_list = []
from sklearn.model_selection import KFold
kf = KFold(n_splits=5, shuffle=True, random_state=42)
for train_idx, test_idx in kf.split(X):
    X_tr = sm.add_constant(X[step_features].iloc[train_idx])
    X_te = sm.add_constant(X[step_features].iloc[test_idx])
    y_tr, y_te = y.iloc[train_idx], y.iloc[test_idx]
    fold_model = sm.OLS(y_tr, X_tr).fit()
    fold_pred = fold_model.predict(X_te)
    step_cv_r2_list.append(safe_float(r2_score(y_te, fold_pred)))
step_cv_r2 = np.mean(step_cv_r2_list)

print(f"\n  逐步回归 R² = {safe_float(r2_score(y, step_pred)):.4f}")
print(f"  逐步回归 5-fold CV R² = {safe_float(step_cv_r2):.4f}")
print("\n逐步回归模型摘要:")
print(step_model.summary())
```

#### R7.4 模型比较汇总表

```python
# OLS 交叉验证 R²
ols_pred = model.predict(X_const)
ols_cv_r2_list = []
for train_idx, test_idx in kf.split(X):
    X_tr = sm.add_constant(X.iloc[train_idx])
    X_te = sm.add_constant(X.iloc[test_idx])
    y_tr, y_te = y.iloc[train_idx], y.iloc[test_idx]
    fold_model = sm.OLS(y_tr, X_tr).fit()
    fold_pred = fold_model.predict(X_te)
    ols_cv_r2_list.append(safe_float(r2_score(y_te, fold_pred)))
ols_cv_r2 = np.mean(ols_cv_r2_list)

comparison = pd.DataFrame({
    '模型': ['OLS', 'Ridge', 'Lasso', 'ElasticNet', '逐步回归(AIC)'],
    'R²': [
        safe_float(r2_score(y, ols_pred)),
        safe_float(r2_score(y, ridge_pred)),
        safe_float(r2_score(y, lasso_pred)),
        safe_float(r2_score(y, enet_pred)),
        safe_float(r2_score(y, step_pred)),
    ],
    'RMSE': [
        safe_float(np.sqrt(mean_squared_error(y, ols_pred))),
        safe_float(np.sqrt(mean_squared_error(y, ridge_pred))),
        safe_float(np.sqrt(mean_squared_error(y, lasso_pred))),
        safe_float(np.sqrt(mean_squared_error(y, enet_pred))),
        safe_float(np.sqrt(mean_squared_error(y, step_pred))),
    ],
    'MAE': [
        safe_float(mean_absolute_error(y, ols_pred)),
        safe_float(mean_absolute_error(y, ridge_pred)),
        safe_float(mean_absolute_error(y, lasso_pred)),
        safe_float(mean_absolute_error(y, enet_pred)),
        safe_float(mean_absolute_error(y, step_pred)),
    ],
    'CV R²': [
        safe_float(ols_cv_r2),
        safe_float(ridge_cv_scores.mean()),
        safe_float(lasso_cv_scores.mean()),
        safe_float(enet_cv_scores.mean()),
        safe_float(step_cv_r2),
    ],
})
comparison = comparison.round(4)

print("\n" + "=" * 70)
print("📊 模型比较汇总表")
print("=" * 70)
print(comparison.to_string(index=False))

# 推荐最优模型（基于 CV R²）
best_idx = comparison['CV R²'].idxmax()
best_model_name = comparison.loc[best_idx, '模型']
print(f"\n🏆 基于 5-fold CV R²，推荐模型: {best_model_name} (CV R² = {safe_float(comparison.loc[best_idx, 'CV R²']):.4f})")
```

---

### 阶段 R8：回归分析报告生成

生成 `regression_report.md`。
