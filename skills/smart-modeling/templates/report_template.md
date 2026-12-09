# 数据建模分析报告

**生成时间**: {{datetime}}
**数据文件**: `{{file_path}}`
**目标变量**: `{{target_col}}`
**分析方法**: {{methods}}

---

## 1. 分析概要

| 项目 | 信息 |
|------|------|
| 数据来源 | {{file_path}} |
| 样本量 | {{n_samples}} |
| 变量总数 | {{n_vars}} |
| 自变量数 | {{n_features}} |
| 分析日期 | {{datetime}} |

---

## 2. 数据描述

### 2.1 变量说明

| 变量名 | 类型 | 缺失值 | 均值 | 标准差 | 最小值 | 最大值 |
|--------|------|--------|------|--------|--------|--------|
| {{for each variable}} |

### 2.2 预处理步骤

- 缺失值处理: {{missing_handling}}
- 编码方式: {{encoding}}
- 标准化: {{standardization}}
- 异常值处理: {{outlier_handling}}

#### 问卷数据数值化方案（如适用）

| 变量 | 原始类型 | 编码方式 | 映射规则 |
|------|---------|---------|---------|
| {{for each encoding_plan item}} |

> 注：有序量表采用序数编码存在"等距假设"。如分析结果对编码方式敏感，建议使用非参数方法验证。

---

## 3. 探索性数据分析

### 3.1 描述性统计
{{describe_table}}

### 3.2 高相关性变量对 (|r| > 0.7)
{{high_corr_table}}

### 3.3 可视化
- 相关系数热力图: ![heatmap](regression_plots/correlation_heatmap.png)
- 目标变量分布: ![distribution](regression_plots/target_distribution.png)
- 散点图矩阵: ![scatter](regression_plots/scatter_matrix.png)
- 箱线图: ![boxplot](regression_plots/boxplots.png)

---

## 4. OLS 回归模型

### 4.1 模型摘要
```
{{ols_summary}}
```

### 4.2 回归方程
{{equation}}

### 4.3 关键统计量

| 指标 | 值 | 解释 |
|------|-----|------|
| R² | {{r2}} | 模型解释了 {{r2_pct}}% 的变异 |
| 调整 R² | {{adj_r2}} | 考虑变量数量后的 R² |
| F 统计量 | {{f_stat}} | 模型整体显著性 |
| F p 值 | {{f_pvalue}} | {{f_sig}} |
| AIC | {{aic}} | 模型信息准则 |
| BIC | {{bic}} | 贝叶斯信息准则 |

### 4.4 系数表

| 变量 | 系数(β) | 标准误 | t 值 | p 值 | 95%CI 下限 | 95%CI 上限 | 显著性 |
|------|---------|--------|------|------|-----------|-----------|--------|
| {{for each coefficient}} |

### 4.5 标准化系数（变量重要性排序）
{{standardized_coefs}}

---

## 5. 模型诊断

### 5.1 诊断总结

| 假设 | 检验方法 | 统计量 | p 值 | 结论 |
|------|---------|--------|------|------|
| 无多重共线性 | VIF | max={{max_vif}} | — | {{vif_conclusion}} |
| 同方差性 | Breusch-Pagan | {{bp_stat}} | {{bp_p}} | {{bp_conclusion}} |
| 正态性 | Jarque-Bera | {{jb_stat}} | {{jb_p}} | {{jb_conclusion}} |
| 无自相关 | Durbin-Watson | {{dw}} | — | {{dw_conclusion}} |

### 5.2 VIF 详情
{{vif_table}}

### 5.3 诊断图
![诊断面板](regression_plots/diagnostics_panel.png)

### 5.4 修正建议
{{fix_suggestions}}

---

## 6. 高级建模（如适用）

### 6.1 模型比较

| 模型 | R² | Adj.R² | RMSE | MAE | CV R²(mean±std) |
|------|-----|--------|------|-----|-----------------|
| {{for each model}} |

### 6.2 Lasso 变量选择
- 最优 α: {{lasso_alpha}}
- 保留变量: {{lasso_selected}}

### 6.3 逐步回归结果
- 选入变量: {{stepwise_selected}}
- AIC: {{stepwise_aic}}

---

## 7. 结论与建议

### 核心发现
{{key_findings}}

### 局限性
{{limitations}}

### 后续建议
{{recommendations}}

---

## 附录

### 图表索引
| 图表 | 文件路径 |
|------|---------|
| 相关系数热力图 | regression_plots/correlation_heatmap.png |
| 目标变量分布 | regression_plots/target_distribution.png |
| 散点图矩阵 | regression_plots/scatter_matrix.png |
| 箱线图 | regression_plots/boxplots.png |
| 诊断面板 | regression_plots/diagnostics_panel.png |

---

*本报告由 smart-modeling Skill 自动生成*
