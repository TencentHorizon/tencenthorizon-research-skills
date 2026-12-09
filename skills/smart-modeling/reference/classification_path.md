# 📂 分类路径（阶段 C2 ~ C6）

当 `data_type == "classification"` 时，按以下阶段执行。

**核心原则：先理解数据，再建模对比，后深度评估。**

```
阶段 C2 EDA → C2.5 变量选择 → C3 预处理 → C3.5 类别不平衡处理
  → C3.6 分层分割 → C4 多模型训练与对比 → C5 最佳模型深度评估 → C6 报告
```

---

### 阶段 C2：探索性数据分析（分类版 EDA）

1. 目标变量类别分布柱状图 + 不平衡比检查
2. 特征-目标关联分析：数值特征按类别箱线图、分类特征堆叠柱状图
3. 数值特征相关系数热力图
4. 所有图表保存到 `classification_plots/` 目录

```python
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import pandas as pd
import os

os.makedirs('classification_plots', exist_ok=True)
plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'SimHei',
                                   'Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# ===== C2.1 目标变量类别分布 =====
target_counts = df[target_col].value_counts()
target_pcts = df[target_col].value_counts(normalize=True) * 100

print("=" * 60)
print(f"📊 目标变量 '{target_col}' 类别分布")
print("=" * 60)
print(f"{'类别':<20} {'数量':>6} {'占比':>8}")
print("-" * 40)
for cls in target_counts.index:
    print(f"  {str(cls):<18} {target_counts[cls]:>6}   {target_pcts[cls]:>5.1f}%")

# 不平衡比检查
max_class = target_counts.max()
min_class = target_counts.min()
imbalance_ratio = max_class / min_class
print(f"\n📌 类别不平衡比 (最大/最小): {imbalance_ratio:.2f}")
if imbalance_ratio > 3:
    print("⚠️ 类别严重不平衡！建议在 C3.5 阶段进行不平衡处理（SMOTE / 欠采样 / class_weight）")
elif imbalance_ratio > 1.5:
    print("⚠️ 类别存在一定不平衡，建议关注少数类的召回率")
else:
    print("✅ 类别分布较为均衡")

# 柱状图
plt.figure(figsize=(8, 5))
bars = plt.bar(range(len(target_counts)), target_counts.values, color='steelblue', edgecolor='black')
plt.xticks(range(len(target_counts)), [str(c) for c in target_counts.index], fontsize=10)
for bar, pct in zip(bars, target_pcts.values):
    plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 5,
             f'{pct:.1f}%', ha='center', fontsize=9)
plt.title(f'Target Distribution: {target_col}')
plt.xlabel('Class')
plt.ylabel('Count')
plt.tight_layout()
plt.savefig('classification_plots/target_distribution.png', dpi=150)
plt.close()

# ===== C2.2 特征-目标关联分析 =====
numeric_cols = df[feature_columns].select_dtypes(include=[np.number]).columns.tolist()
cat_cols = df[feature_columns].select_dtypes(exclude=[np.number]).columns.tolist()

# 数值特征：按类别画箱线图
if numeric_cols:
    n_num = min(len(numeric_cols), 9)
    fig, axes = plt.subplots(1, n_num, figsize=(5 * n_num, 5))
    if n_num == 1:
        axes = [axes]
    for i, col in enumerate(numeric_cols[:n_num]):
        sns.boxplot(x=target_col, y=col, data=df, ax=axes[i], palette='Set2')
        axes[i].set_title(f'{col} by {target_col}', fontsize=10)
        axes[i].tick_params(axis='x', rotation=30)
    plt.tight_layout()
    plt.savefig('classification_plots/numeric_boxplots_by_class.png', dpi=150)
    plt.close()
    print(f"\n✅ 数值特征箱线图已保存（{n_num} 个特征）")

# 分类特征：堆叠柱状图
if cat_cols:
    n_cat = min(len(cat_cols), 6)
    for col in cat_cols[:n_cat]:
        ct = pd.crosstab(df[col], df[target_col], normalize='index') * 100
        fig, ax = plt.subplots(figsize=(10, 5))
        ct.plot(kind='bar', stacked=True, ax=ax, colormap='Set2', edgecolor='white')
        ax.set_ylabel('Proportion (%)')
        ax.set_title(f'{col} vs {target_col} (Stacked Bar)')
        ax.legend(title=target_col, bbox_to_anchor=(1.02, 1), loc='upper left')
        ax.tick_params(axis='x', rotation=30)
        plt.tight_layout()
        import re
        safe_name = re.sub(r'[^\w]', '_', col[:30])
        plt.savefig(f'classification_plots/stacked_bar_{safe_name}.png', dpi=150, bbox_inches='tight')
        plt.close()
    print(f"✅ 分类特征堆叠柱状图已保存（{n_cat} 个特征）")

# ===== C2.3 数值特征相关系数热力图 =====
if len(numeric_cols) >= 2:
    numeric_df = df[numeric_cols]
    corr = numeric_df.corr()

    plt.figure(figsize=(max(10, len(numeric_cols)*0.8), max(8, len(numeric_cols)*0.6)))
    sns.heatmap(corr, annot=True, cmap='RdBu_r', center=0, fmt='.2f')
    plt.title('Numeric Features Correlation Heatmap')
    plt.tight_layout()
    plt.savefig('classification_plots/correlation_heatmap.png', dpi=150)
    plt.close()

    # 高相关性预警
    high_corr = []
    for i in range(len(corr.columns)):
        for j in range(i+1, len(corr.columns)):
            if abs(corr.iloc[i, j]) > 0.7:
                high_corr.append((corr.columns[i], corr.columns[j], corr.iloc[i, j]))
    if high_corr:
        print("\n⚠️ 高相关性特征对 (|r| > 0.7):")
        for c1, c2, r in high_corr:
            print(f"  {c1} ↔ {c2}: r = {r:.3f}")
    print("✅ 相关系数热力图已保存")

print("\n📁 所有可视化图表已保存到 classification_plots/ 目录")
```

---

### 阶段 C2.5：变量选择交互 ⚠️ 必须交互

在EDA之后、预处理之前，**必须与用户确认目标变量（Y）和特征变量（X）**。

#### 🔄 交互点 C-A：选择目标变量（Y）和特征变量（X）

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
    nunique = df[col].nunique()
    print(f"  {i}. {col}  (唯一值={nunique}, 均值={df[col].mean():.2f}, 缺失={df[col].isnull().sum()})")

# 分类型变量
cat_cols = df.select_dtypes(exclude=[np.number]).columns.tolist()
print(f"\n分类型变量 ({len(cat_cols)}):")
for i, col in enumerate(cat_cols, 1):
    nunique = df[col].nunique()
    top3 = df[col].value_counts().head(3)
    print(f"  {i}. {col}  ({nunique}个类别, 缺失={df[col].isnull().sum()}, 前3: {dict(top3)})")
```

向用户提问：

> **请选择目标变量（Y）：** 您想预测/分类哪个变量？
> - 选项列出主要候选变量（类别数 ≤ 20 的变量优先推荐）
>
> **请选择特征变量（X）：** 哪些变量作为特征？
> - 可选"全部变量（除目标变量）"
> - 可选"仅数值型变量"
> - 可选"手动指定"并列出变量名
> - 可选"让我来选"自行输入

**必须等用户确认Y和X后才进入预处理。** 将用户选择存入 `target_col`（Y）和 `feature_columns`（X列表）。

---

### 阶段 C3：数据预处理 ⚠️ 每一步都需用户确认

根据阶段 C2 和 C2.5 的结果，**逐项向用户展示预处理方案并获得确认**。

#### 🔄 交互点 C-B：缺失值处理方式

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
else:
    print("✅ 所有选定变量无缺失值")
```

向用户提问，选项包括：
1. **删除缺失行（Listwise Deletion）** — 只保留完整数据行，适合缺失较少时
2. **均值/中位数填充（数值型）+ 众数填充（分类型）** — 简单快速，可能引入偏差
3. **多重插补（Multiple Imputation）** — 最严谨，但计算量大
4. **分变量决定** — 对每个缺失变量单独选择处理方式

**必须等用户选择后再执行缺失值处理。**

```python
# 方案1: 删除缺失行
df = df.dropna(subset=selected_cols)

# 方案2: 均值/中位数 + 众数填充
for col in selected_cols:
    if df[col].isnull().sum() > 0:
        if pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].fillna(df[col].median())
        else:
            df[col] = df[col].fillna(df[col].mode()[0])

# 方案3: 多重插补
from sklearn.experimental import enable_iterative_imputer
from sklearn.impute import IterativeImputer
imputer = IterativeImputer(random_state=42, max_iter=10)
df[numeric_features] = imputer.fit_transform(df[numeric_features])

print(f"✅ 缺失值处理完成，剩余 {len(df)} 行数据")
df.to_csv('intermediate_data/C3_missing_handled.csv', index=False)
```

#### C3.4b 异常值处理 ⚠️ 必须交互

对所有数值型特征检测异常值：

```python
# IQR 方法检测异常值
outlier_info = {}
numeric_features = [c for c in feature_columns if pd.api.types.is_numeric_dtype(df[c])]
for col in numeric_features:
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
            'mask': outlier_mask,
        }
        print(f"  {col}: {n_outliers} 个异常值 ({n_outliers/len(df)*100:.1f}%)  正常范围 [{lower:.2f}, {upper:.2f}]")

if not outlier_info:
    print("  ✅ 未检测到异常值")
```

展示异常值情况后，向用户提问：

> 📊 以上数值型特征存在异常值（基于 1.5×IQR 准则）。请选择处理方式：

选项包括：
1. **保留所有异常值** — 不做处理，保持原始数据。适合树模型（随机森林/梯度提升对异常值不敏感）
2. **删除异常值所在行** — 移除包含异常值的观测。适合异常值可能是录入错误时
3. **缩尾处理（Winsorize）** — 超出边界的值替换为边界值。适合 SVM/KNN 等距离敏感模型
4. **分变量决定** — 对每个有异常值的变量单独选择

**必须等用户选择后再执行。**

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

# 方案3: 缩尾处理
for col, info in outlier_info.items():
    df[col] = df[col].clip(lower=info['lower'], upper=info['upper'])
    print(f"  {col}: 缩尾到 [{info['lower']:.2f}, {info['upper']:.2f}]")

# 方案4: 分变量决定 — 对每个变量单独询问

print(f"\n✅ 异常值处理完成: {n_before} 行 → {len(df)} 行")
df.to_csv('intermediate_data/C3_outlier_handled.csv', index=False)
```

#### 🔄 交互点 C-C：名义变量（分类变量）编码方式

如果特征中包含分类变量，展示情况并询问：

```python
cat_features = [col for col in feature_columns if not pd.api.types.is_numeric_dtype(df[col])]
if cat_features:
    print("📌 以下特征为分类型，需要编码后才能纳入模型：")
    for col in cat_features:
        nunique = df[col].nunique()
        top3 = df[col].value_counts().head(3)
        print(f"  {col}: {nunique}个类别, 前3位: {dict(top3)}")
        if nunique > 10:
            print(f"    ⚠️ 该变量有 {nunique} 个类别，独热编码会产生 {nunique-1} 个哑变量，可能导致维度过高。")
            print(f"    💡 建议：合并小类别 或 排除该变量。")
```

向用户提问，选项包括：
1. **独热编码（One-Hot / Dummy）** — 每个类别变为0/1列，适合类别数较少（<10）的变量
2. **标签编码（Label Encoding）** — 赋予整数值1,2,3...，仅适用于有自然顺序的变量（如学历、收入区间）
3. **排除这些变量** — 不将分类变量纳入模型
4. **分变量决定** — 有序变量用标签编码，无序变量用独热编码

**必须等用户选择后再执行编码。**

```python
# 方案1: 独热编码
df_encoded = pd.get_dummies(df, columns=cat_features, drop_first=True, dtype=int)

# 方案2: 标签编码
from sklearn.preprocessing import LabelEncoder
le = LabelEncoder()
for col in cat_features:
    df[col] = le.fit_transform(df[col].astype(str))

# 方案3: 排除
feature_columns = [col for col in feature_columns if col not in cat_features]

print(f"✅ 分类变量编码完成")
df.to_csv('intermediate_data/C3_encoded.csv', index=False)
```

#### 🔄 交互点 C-D：标准化处理方式

向用户提问，选项包括：
1. **Z-score 标准化（StandardScaler）** — 均值=0，标准差=1，适合SVM、KNN等对尺度敏感的模型
2. **Min-Max 归一化** — 缩放到[0,1]区间，适合变量量纲差异大时
3. **不做标准化** — 保留原始尺度，树模型不受影响
4. **仅对自变量（X）标准化** — 特征标准化，目标保持原始类别

**必须等用户选择后再执行。**

```python
from sklearn.preprocessing import StandardScaler, MinMaxScaler

# 方案1: Z-score 标准化
scaler = StandardScaler()
X[numeric_features] = scaler.fit_transform(X[numeric_features])

# 方案2: Min-Max 归一化
scaler = MinMaxScaler()
X[numeric_features] = scaler.fit_transform(X[numeric_features])

# 方案3: 不做标准化
pass

# 方案4: 仅对自变量标准化
scaler = StandardScaler()
X[numeric_features] = scaler.fit_transform(X[numeric_features])

print(f"✅ 标准化处理完成")
df.to_csv('intermediate_data/C3_standardized.csv', index=False)
```

#### C3.5 类别不平衡处理

根据 C2 阶段的不平衡比检查结果，向用户展示并选择处理方案。

向用户提问，选项包括：
1. **SMOTE 过采样** — 对少数类合成新样本，增加样本量，适合少数类样本极少时
2. **随机欠采样（Random Undersampling）** — 随机删除多数类样本，适合数据量大且不平衡时
3. **class_weight='balanced'（模型内置）** — 在模型中自动调整权重，简单且不改变数据
4. **不处理** — 类别分布可接受，无需额外处理

**必须等用户选择后再执行。**

```python
# 方案1: SMOTE 过采样（仅对训练集执行）
from imblearn.over_sampling import SMOTE
smote = SMOTE(random_state=42)
X_resampled, y_resampled = smote.fit_resample(X_train, y_train)
print(f"✅ SMOTE 过采样完成")
print(f"   原始训练集: {len(X_train)} 行")
print(f"   过采样后:   {len(X_resampled)} 行")
print(f"   类别分布: {pd.Series(y_resampled).value_counts().to_dict()}")

# 方案2: 随机欠采样
from imblearn.under_sampling import RandomUnderSampler
rus = RandomUnderSampler(random_state=42)
X_resampled, y_resampled = rus.fit_resample(X_train, y_train)
print(f"✅ 随机欠采样完成")
print(f"   原始训练集: {len(X_train)} 行")
print(f"   欠采样后:   {len(X_resampled)} 行")
print(f"   类别分布: {pd.Series(y_resampled).value_counts().to_dict()}")

# 方案3: class_weight='balanced'（在 C4 模型初始化时设置）
# 不需要额外操作，模型参数中已包含 class_weight='balanced'
print("✅ 将在模型训练时使用 class_weight='balanced'")

# 方案4: 不处理
print("✅ 保持原始类别分布")
```

#### C3.6 分层训练/测试集分割

使用 Stratified Split 确保训练集和测试集的类别比例一致。

```python
from sklearn.model_selection import train_test_split

X = df[feature_columns]
y = df[target_col]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y)

print(f"✅ 分层分割完成")
print(f"   训练集: {len(X_train)} 行 ({len(X_train)/len(X)*100:.1f}%)")
print(f"   测试集: {len(X_test)} 行 ({len(X_test)/len(X)*100:.1f}%)")
print(f"\n   训练集类别分布:")
for cls, cnt in y_train.value_counts().items():
    print(f"     {cls}: {cnt} ({cnt/len(y_train)*100:.1f}%)")
print(f"\n   测试集类别分布:")
for cls, cnt in y_test.value_counts().items():
    print(f"     {cls}: {cnt} ({cnt/len(y_test)*100:.1f}%)")

df.to_csv('intermediate_data/C3_split_done.csv', index=False)
```

#### C3.7 预处理汇总确认

在所有预处理完成后，向用户展示汇总表：

> | 处理项 | 方案 | 影响 |
> |--------|------|------|
> | 缺失值 | {用户选择} | 原{n}行 → 处理后{m}行 |
> | 分类变量编码 | {用户选择} | 新增{k}个哑变量 / 标签编码{j}个变量 |
> | 标准化 | {用户选择} | 应用于{p}个数值特征 |
> | 类别不平衡 | {用户选择} | 训练集{a}行 → 处理后{b}行 |
> | 数据分割 | Stratified 80/20 | 训练{x}行 / 测试{y}行 |

向用户展示预处理后的数据概况，确认无误后再进入建模阶段。

---

### 阶段 C4：多模型训练与对比 🤖

5 个模型自动对比：LogisticRegression、RandomForest、GradientBoosting、SVM、KNN。

```python
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.svm import SVC
from sklearn.neighbors import KNeighborsClassifier
from sklearn.model_selection import cross_val_score
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score

models = {
    'LogisticRegression': LogisticRegression(max_iter=1000, class_weight='balanced', random_state=42),
    'RandomForest': RandomForestClassifier(n_estimators=200, max_depth=8, class_weight='balanced', random_state=42),
    'GradientBoosting': GradientBoostingClassifier(n_estimators=200, max_depth=4, random_state=42),
    'SVM': SVC(kernel='rbf', class_weight='balanced', probability=True, random_state=42),
    'KNN': KNeighborsClassifier(n_neighbors=5),
}

results = {}
trained_models = {}

print("=" * 70)
print("🤖 多模型训练与对比")
print("=" * 70)

for name, model in models.items():
    print(f"\n🔄 正在训练 {name}...")
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test) if hasattr(model, 'predict_proba') else None
    cv_scores = cross_val_score(model, X, y, cv=5, scoring='f1_weighted')

    results[name] = {
        'Accuracy': accuracy_score(y_test, y_pred),
        'Precision': precision_score(y_test, y_pred, average='weighted', zero_division=0),
        'Recall': recall_score(y_test, y_pred, average='weighted', zero_division=0),
        'F1': f1_score(y_test, y_pred, average='weighted', zero_division=0),
        'CV_F1_mean': cv_scores.mean(),
        'CV_F1_std': cv_scores.std(),
    }
    # AUC 仅对二分类计算
    if y_prob is not None and len(np.unique(y)) == 2:
        results[name]['AUC'] = roc_auc_score(y_test, y_prob[:, 1])

    trained_models[name] = model
    print(f"  ✅ {name}: Accuracy={results[name]['Accuracy']:.4f}, F1={results[name]['F1']:.4f}, CV_F1={results[name]['CV_F1_mean']:.4f}±{results[name]['CV_F1_std']:.4f}")

# ===== 对比表格 =====
results_df = pd.DataFrame(results).T
results_df = results_df.sort_values('F1', ascending=False)

print(f"\n{'=' * 70}")
print("📊 模型对比汇总（按 F1 降序排列）")
print(f"{'=' * 70}")
print(results_df.round(4).to_string())

# 最佳模型
best_model_name = results_df.index[0]
best_f1 = results_df.iloc[0]['F1']
print(f"\n🏆 最佳模型: {best_model_name} (F1 = {best_f1:.4f})")

# 对比柱状图
fig, ax = plt.subplots(figsize=(12, 6))
metrics_to_plot = ['Accuracy', 'Precision', 'Recall', 'F1']
x = np.arange(len(results_df.index))
width = 0.2
for i, metric in enumerate(metrics_to_plot):
    ax.bar(x + i * width, results_df[metric].values, width, label=metric)
ax.set_xticks(x + width * 1.5)
ax.set_xticklabels(results_df.index, rotation=30, ha='right')
ax.set_ylabel('Score')
ax.set_title('Model Comparison')
ax.legend()
ax.set_ylim(0, 1.05)
plt.tight_layout()
plt.savefig('classification_plots/model_comparison.png', dpi=150)
plt.close()
print("✅ 模型对比图已保存到 classification_plots/model_comparison.png")
```

---

### 阶段 C5：最佳模型深度评估

对 C4 阶段选出的最佳模型进行全面评估：混淆矩阵、ROC 曲线、特征重要性、分类报告。

```python
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from sklearn.metrics import (confusion_matrix, ConfusionMatrixDisplay,
                             classification_report, roc_curve, auc)
from sklearn.preprocessing import label_binarize
import os

os.makedirs('classification_plots', exist_ok=True)
plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'SimHei',
                                   'Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

best_model = trained_models[best_model_name]
y_pred = best_model.predict(X_test)
y_prob = best_model.predict_proba(X_test) if hasattr(best_model, 'predict_proba') else None
classes = np.unique(y)
n_classes = len(classes)

print("=" * 70)
print(f"🔍 最佳模型深度评估: {best_model_name}")
print("=" * 70)

# ===== C5.1 混淆矩阵热力图 =====
cm = confusion_matrix(y_test, y_pred, labels=classes)
fig, ax = plt.subplots(figsize=(8, 6))
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=classes, yticklabels=classes, ax=ax)
ax.set_xlabel('Predicted Label')
ax.set_ylabel('True Label')
ax.set_title(f'Confusion Matrix - {best_model_name}')
plt.tight_layout()
plt.savefig('classification_plots/confusion_matrix.png', dpi=150)
plt.close()
print("✅ 混淆矩阵已保存")

# 混淆矩阵数值解读
print(f"\n📊 混淆矩阵解读:")
for i, cls in enumerate(classes):
    tp = cm[i, i]
    fn = cm[i, :].sum() - tp
    fp = cm[:, i].sum() - tp
    print(f"  类别 '{cls}': 正确预测 {tp} 个, 漏判 {fn} 个, 误判 {fp} 个")

# ===== C5.2 ROC 曲线 =====
if y_prob is not None:
    fig, ax = plt.subplots(figsize=(8, 6))

    if n_classes == 2:
        # 二分类: 单条 ROC 曲线
        fpr, tpr, _ = roc_curve(y_test, y_prob[:, 1], pos_label=classes[1])
        roc_auc = auc(fpr, tpr)
        ax.plot(fpr, tpr, color='darkorange', lw=2, label=f'ROC curve (AUC = {roc_auc:.4f})')
        ax.plot([0, 1], [0, 1], color='gray', lw=1, linestyle='--')
        ax.set_title(f'ROC Curve - {best_model_name}')
        print(f"\n📊 AUC = {roc_auc:.4f}")
    else:
        # 多分类: OvR（One-vs-Rest）曲线
        y_test_bin = label_binarize(y_test, classes=classes)
        colors = plt.cm.Set1(np.linspace(0, 1, n_classes))
        for i, (cls, color) in enumerate(zip(classes, colors)):
            fpr, tpr, _ = roc_curve(y_test_bin[:, i], y_prob[:, i])
            roc_auc = auc(fpr, tpr)
            ax.plot(fpr, tpr, color=color, lw=2, label=f'{cls} (AUC = {roc_auc:.4f})')
        ax.plot([0, 1], [0, 1], color='gray', lw=1, linestyle='--')
        ax.set_title(f'ROC Curves (OvR) - {best_model_name}')

    ax.set_xlabel('False Positive Rate')
    ax.set_ylabel('True Positive Rate')
    ax.legend(loc='lower right')
    plt.tight_layout()
    plt.savefig('classification_plots/roc_curve.png', dpi=150)
    plt.close()
    print("✅ ROC 曲线已保存")
else:
    print("⚠️ 该模型不支持 predict_proba，跳过 ROC 曲线")

# ===== C5.3 特征重要性（树模型）=====
if hasattr(best_model, 'feature_importances_'):
    importances = best_model.feature_importances_
    feature_names = X_train.columns if hasattr(X_train, 'columns') else [f'Feature_{i}' for i in range(len(importances))]
    feat_imp = pd.DataFrame({
        'Feature': feature_names,
        'Importance': importances
    }).sort_values('Importance', ascending=False)

    print(f"\n📊 特征重要性 Top 10:")
    for _, row in feat_imp.head(10).iterrows():
        bar = '█' * int(row['Importance'] * 50)
        print(f"  {row['Feature']:<25} {row['Importance']:.4f} {bar}")

    fig, ax = plt.subplots(figsize=(10, max(6, len(feat_imp) * 0.3)))
    top_n = min(20, len(feat_imp))
    top_feat = feat_imp.head(top_n)
    ax.barh(range(top_n), top_feat['Importance'].values, color='steelblue')
    ax.set_yticks(range(top_n))
    ax.set_yticklabels(top_feat['Feature'].values, fontsize=9)
    ax.set_xlabel('Importance')
    ax.set_title(f'Feature Importance - {best_model_name}')
    ax.invert_yaxis()
    plt.tight_layout()
    plt.savefig('classification_plots/feature_importance.png', dpi=150)
    plt.close()
    print("✅ 特征重要性图已保存")

elif hasattr(best_model, 'coef_'):
    # LogisticRegression / SVM 的系数
    coefs = best_model.coef_
    feature_names = X_train.columns if hasattr(X_train, 'columns') else [f'Feature_{i}' for i in range(coefs.shape[-1])]
    if coefs.ndim > 1 and coefs.shape[0] > 1:
        # 多分类：取各类系数绝对值的均值
        avg_importance = np.abs(coefs).mean(axis=0)
    else:
        avg_importance = np.abs(coefs).flatten()
    feat_imp = pd.DataFrame({
        'Feature': feature_names,
        'Importance': avg_importance
    }).sort_values('Importance', ascending=False)

    print(f"\n📊 特征系数绝对值（重要性参考）Top 10:")
    for _, row in feat_imp.head(10).iterrows():
        print(f"  {row['Feature']:<25} {row['Importance']:.4f}")

    fig, ax = plt.subplots(figsize=(10, max(6, min(20, len(feat_imp)) * 0.3)))
    top_n = min(20, len(feat_imp))
    top_feat = feat_imp.head(top_n)
    ax.barh(range(top_n), top_feat['Importance'].values, color='coral')
    ax.set_yticks(range(top_n))
    ax.set_yticklabels(top_feat['Feature'].values, fontsize=9)
    ax.set_xlabel('|Coefficient|')
    ax.set_title(f'Feature Coefficient Magnitude - {best_model_name}')
    ax.invert_yaxis()
    plt.tight_layout()
    plt.savefig('classification_plots/feature_importance.png', dpi=150)
    plt.close()
    print("✅ 特征系数重要性图已保存")
else:
    print("⚠️ 该模型无 feature_importances_ 或 coef_ 属性，跳过特征重要性")

# ===== C5.4 完整分类报告 =====
report = classification_report(y_test, y_pred, digits=4, zero_division=0)
print(f"\n{'=' * 70}")
print(f"📋 Classification Report - {best_model_name}")
print(f"{'=' * 70}")
print(report)

print(f"\n📁 所有评估图表已保存到 classification_plots/ 目录")
```

---

### 阶段 C6：分类分析报告生成

生成结构化的分析报告 `classification_report.md`。

```python
import os
from datetime import datetime

os.makedirs('intermediate_data', exist_ok=True)

report_lines = []
report_lines.append("# 分类分析报告")
report_lines.append(f"\n> 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
report_lines.append(f"> 最佳模型: {best_model_name}")
report_lines.append("")

# ===== 1. 数据概览 =====
report_lines.append("## 1. 数据概览")
report_lines.append(f"- 样本总量: {len(df)} 行")
report_lines.append(f"- 特征数量: {len(feature_columns)} 个")
report_lines.append(f"- 目标变量: `{target_col}`")
report_lines.append(f"- 类别数量: {n_classes} 类")
for cls, cnt in target_counts.items():
    report_lines.append(f"  - {cls}: {cnt} 个 ({cnt/len(df)*100:.1f}%)")
report_lines.append(f"- 类别不平衡比: {imbalance_ratio:.2f}")
report_lines.append("")

# ===== 2. 预处理方案汇总 =====
report_lines.append("## 2. 预处理方案汇总")
report_lines.append("")
report_lines.append("| 处理项 | 方案 | 备注 |")
report_lines.append("|--------|------|------|")
report_lines.append(f"| 缺失值处理 | {{用户选择}} | 处理后 {len(df)} 行 |")
report_lines.append(f"| 分类变量编码 | {{用户选择}} | {len(cat_features)} 个分类变量 |")
report_lines.append(f"| 标准化 | {{用户选择}} | 应用于数值特征 |")
report_lines.append(f"| 类别不平衡 | {{用户选择}} | 不平衡比 {imbalance_ratio:.2f} |")
report_lines.append(f"| 数据分割 | Stratified 80/20 | 训练 {len(X_train)} / 测试 {len(X_test)} |")
report_lines.append("")

# ===== 3. 模型对比表 =====
report_lines.append("## 3. 模型对比")
report_lines.append("")
report_lines.append(results_df.round(4).to_markdown())
report_lines.append("")
report_lines.append(f"🏆 **最佳模型: {best_model_name}** (F1 = {best_f1:.4f})")
report_lines.append("")

# ===== 4. 最佳模型详细评估 =====
report_lines.append("## 4. 最佳模型详细评估")
report_lines.append(f"\n**模型**: {best_model_name}")
report_lines.append(f"\n**分类报告**:")
report_lines.append("```")
report_lines.append(report)
report_lines.append("```")
report_lines.append("")
report_lines.append("**混淆矩阵**: 见 `classification_plots/confusion_matrix.png`")
report_lines.append("")
report_lines.append("**ROC 曲线**: 见 `classification_plots/roc_curve.png`")
report_lines.append("")

# ===== 5. 特征重要性 =====
report_lines.append("## 5. 特征重要性")
if 'feat_imp' in dir():
    report_lines.append("")
    report_lines.append("| 排名 | 特征 | 重要性 |")
    report_lines.append("|------|------|--------|")
    for rank, (_, row) in enumerate(feat_imp.head(10).iterrows(), 1):
        report_lines.append(f"| {rank} | {row['Feature']} | {row['Importance']:.4f} |")
    report_lines.append("")
    report_lines.append("详细图表见 `classification_plots/feature_importance.png`")
else:
    report_lines.append("该模型不支持特征重要性输出。")
report_lines.append("")

# ===== 6. 结论与建议 =====
report_lines.append("## 6. 结论与建议")
report_lines.append("")
report_lines.append(f"- 在 5 个候选模型中，**{best_model_name}** 表现最佳，F1 = {best_f1:.4f}")
if 'roc_auc' in dir():
    report_lines.append(f"- AUC = {roc_auc:.4f}，模型具有{'良好' if roc_auc > 0.8 else '一定'}的区分能力")
report_lines.append(f"- 交叉验证 F1 = {results[best_model_name]['CV_F1_mean']:.4f} ± {results[best_model_name]['CV_F1_std']:.4f}，模型{'泛化能力稳定' if results[best_model_name]['CV_F1_std'] < 0.05 else '存在一定波动'}")
report_lines.append("")
report_lines.append("### 后续改进方向")
report_lines.append("1. 超参数调优（GridSearchCV / RandomizedSearchCV）")
report_lines.append("2. 特征工程（交互特征、多项式特征）")
report_lines.append("3. 集成方法（Stacking / Blending）")
report_lines.append("4. 增加数据量或获取更多特征")
report_lines.append("")

# ===== 写入文件 =====
report_content = '\n'.join(report_lines)
with open('classification_report.md', 'w', encoding='utf-8') as f:
    f.write(report_content)

print("=" * 70)
print("📄 分类分析报告已生成")
print("=" * 70)
print(f"  📝 报告文件: classification_report.md")
print(f"  📊 图表目录: classification_plots/")
print(f"     - target_distribution.png     （目标变量分布）")
print(f"     - numeric_boxplots_by_class.png（数值特征箱线图）")
print(f"     - correlation_heatmap.png     （相关系数热力图）")
print(f"     - model_comparison.png        （模型对比图）")
print(f"     - confusion_matrix.png        （混淆矩阵）")
print(f"     - roc_curve.png               （ROC 曲线）")
print(f"     - feature_importance.png      （特征重要性）")
print(f"\n✅ 分类分析全部完成！")
```
