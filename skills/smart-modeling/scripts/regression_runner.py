#!/usr/bin/env python3
"""
多元回归分析核心脚本 (Multiple Regression Analysis Runner)

⚠️ 定位说明：
  本脚本是【快速全自动】流程，不做交互确认。适合在已与用户确认所有参数后批量执行。
  如需【交互式深度分析】（逐步确认缺失值处理、编码方式、标准化等），
  请按 SKILL.md 的交互流程分析，它会在每个关键步骤暂停等待用户确认。

功能：
  - 数据加载与预处理
  - 探索性数据分析 (EDA)
  - OLS 回归建模
  - 模型诊断（VIF, BP检验, 正态性, DW检验, 残差分析）
  - 高级建模（Ridge, Lasso, 逐步回归）
  - 自动生成 Markdown 分析报告

用法：
  python3 scripts/regression_runner.py <数据文件> --target <目标变量> [选项]

选项：
  --features col1,col2,...   指定自变量（默认使用所有数值列）
  --method ols|ridge|lasso|stepwise|all   建模方法（默认 all）
  --output report.md         输出报告路径（默认 regression_report.md）
  --no-plots                 不生成图表
  --standardize              标准化特征
  --test-size 0.2            测试集比例
"""

import argparse
import os
import sys
import warnings
from datetime import datetime

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")


def safe_float(val):
    """将 numpy 标量/数组安全转为 Python float，避免 f-string 格式化报错。

    StandardScaler 的 .mean_, .scale_ 等属性返回 numpy ndarray（即使只有 1 个元素），
    直接在 f-string 中使用 :.2f 等格式会抛出
        TypeError: unsupported format string passed to numpy.ndarray.__format__
    本函数统一处理这种情况。
    """
    if isinstance(val, np.ndarray):
        return float(val.flat[0])
    return float(val)

# ===========================
# 数据加载
# ===========================
def load_data(file_path):
    """加载数据文件（CSV/Excel/TSV）"""
    if file_path.endswith((".xlsx", ".xls")):
        df = pd.read_excel(file_path)
    elif file_path.endswith(".tsv"):
        df = pd.read_csv(file_path, sep="\t")
    else:
        df = pd.read_csv(file_path)
    return df


def data_overview(df):
    """数据概览"""
    info = {
        "shape": df.shape,
        "numeric_cols": df.select_dtypes(include=[np.number]).columns.tolist(),
        "cat_cols": df.select_dtypes(exclude=[np.number]).columns.tolist(),
        "missing": df.isnull().sum(),
        "missing_pct": (df.isnull().sum() / len(df) * 100).round(2),
    }
    return info


# ===========================
# 探索性数据分析
# ===========================
def eda_analysis(df, target_col, plot_dir="regression_plots"):
    """执行探索性数据分析"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns

    os.makedirs(plot_dir, exist_ok=True)
    plt.rcParams["font.sans-serif"] = [
        "Arial Unicode MS", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "SimHei",
        "Noto Sans CJK SC", "WenQuanYi Micro Hei", "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False

    numeric_df = df.select_dtypes(include=[np.number])
    corr = numeric_df.corr()

    # 相关系数热力图
    plt.figure(figsize=(10, 8))
    sns.heatmap(corr, annot=True, cmap="RdBu_r", center=0, fmt=".2f")
    plt.title("Correlation Matrix Heatmap")
    plt.tight_layout()
    plt.savefig(os.path.join(plot_dir, "correlation_heatmap.png"), dpi=150)
    plt.close()

    # 目标变量分布
    plt.figure(figsize=(8, 5))
    df[target_col].hist(bins=30, edgecolor="black")
    plt.title(f"Distribution of {target_col}")
    plt.xlabel(target_col)
    plt.ylabel("Frequency")
    plt.tight_layout()
    plt.savefig(os.path.join(plot_dir, "target_distribution.png"), dpi=150)
    plt.close()

    # 箱线图
    n_cols = min(len(numeric_df.columns), 8)
    fig, axes = plt.subplots(1, n_cols, figsize=(3 * n_cols, 5))
    if n_cols == 1:
        axes = [axes]
    for i, col in enumerate(numeric_df.columns[:n_cols]):
        numeric_df[col].plot(kind="box", ax=axes[i])
        axes[i].set_title(col, fontsize=9)
    plt.tight_layout()
    plt.savefig(os.path.join(plot_dir, "boxplots.png"), dpi=150)
    plt.close()

    # 散点图矩阵（最多6个变量）
    scatter_cols = [target_col] + [c for c in numeric_df.columns if c != target_col][:5]
    scatter_df = df[scatter_cols].dropna()
    if len(scatter_cols) <= 6:
        sns.pairplot(scatter_df, diag_kind="kde", height=2)
        plt.savefig(os.path.join(plot_dir, "scatter_matrix.png"), dpi=100)
        plt.close()

    # 高相关性对
    high_corr_pairs = []
    for i in range(len(corr.columns)):
        for j in range(i + 1, len(corr.columns)):
            if abs(corr.iloc[i, j]) > 0.7:
                high_corr_pairs.append(
                    (corr.columns[i], corr.columns[j], corr.iloc[i, j])
                )

    return {
        "corr_matrix": corr,
        "high_corr_pairs": high_corr_pairs,
        "describe": numeric_df.describe(),
    }


# ===========================
# 数据预处理
# ===========================
def preprocess_data(df, target_col, features=None, standardize=False, test_size=0.0):
    """数据预处理"""
    from sklearn.preprocessing import StandardScaler

    # 选择特征
    if features:
        feature_cols = [f for f in features if f in df.columns and f != target_col]
    else:
        feature_cols = [
            c
            for c in df.select_dtypes(include=[np.number]).columns
            if c != target_col
        ]

    # 处理缺失值
    df_clean = df[feature_cols + [target_col]].copy()
    missing_info = {}
    for col in df_clean.columns:
        pct = df_clean[col].isnull().mean() * 100
        if pct > 0:
            if pct > 30:
                missing_info[col] = f"删除（缺失 {pct:.1f}%）"
                df_clean = df_clean.drop(columns=[col])
                if col in feature_cols:
                    feature_cols.remove(col)
            elif df_clean[col].dtype in [np.float64, np.int64]:
                df_clean[col] = df_clean[col].fillna(df_clean[col].median())
                missing_info[col] = f"中位数填充（缺失 {pct:.1f}%）"
            else:
                df_clean[col] = df_clean[col].fillna(df_clean[col].mode()[0])
                missing_info[col] = f"众数填充（缺失 {pct:.1f}%）"

    df_clean = df_clean.dropna()

    # 分类变量编码
    cat_features = [c for c in feature_cols if df_clean[c].dtype == "object"]
    if cat_features:
        df_clean = pd.get_dummies(df_clean, columns=cat_features, drop_first=True)
        feature_cols = [c for c in df_clean.columns if c != target_col]

    X = df_clean[feature_cols]
    y = df_clean[target_col]

    # 标准化
    scaler = None
    if standardize:
        scaler = StandardScaler()
        X_scaled = pd.DataFrame(
            scaler.fit_transform(X), columns=X.columns, index=X.index
        )
    else:
        X_scaled = X

    # 训练/测试集分割
    X_train, X_test, y_train, y_test = X_scaled, None, y, None
    if test_size > 0:
        from sklearn.model_selection import train_test_split

        X_train, X_test, y_train, y_test = train_test_split(
            X_scaled, y, test_size=test_size, random_state=42
        )

    return {
        "X": X_scaled,
        "y": y,
        "X_train": X_train,
        "X_test": X_test,
        "y_train": y_train,
        "y_test": y_test,
        "feature_cols": feature_cols,
        "scaler": scaler,
        "missing_info": missing_info,
        "n_samples": len(df_clean),
    }


# ===========================
# OLS 回归
# ===========================
def fit_ols(X, y):
    """拟合 OLS 回归模型"""
    import statsmodels.api as sm

    X_const = sm.add_constant(X)
    model = sm.OLS(y, X_const).fit()
    return model, X_const


# ===========================
# 模型诊断
# ===========================
def model_diagnostics(model, X_const, plot_dir="regression_plots"):
    """完整的模型诊断"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy import stats as scipy_stats
    from statsmodels.stats.diagnostic import het_breuschpagan
    from statsmodels.stats.outliers_influence import variance_inflation_factor
    from statsmodels.stats.stattools import durbin_watson
    import statsmodels.api as sm

    results = {}

    # 1. VIF
    vif_data = pd.DataFrame()
    vif_data["Variable"] = X_const.columns[1:]
    vif_data["VIF"] = [
        variance_inflation_factor(X_const.values, i)
        for i in range(1, X_const.shape[1])
    ]
    results["vif"] = vif_data
    results["max_vif"] = vif_data["VIF"].max()

    # 2. Breusch-Pagan
    bp_stat, bp_p, _, _ = het_breuschpagan(model.resid, model.model.exog)
    results["bp_stat"] = bp_stat
    results["bp_pvalue"] = bp_p

    # 3. 正态性
    if len(model.resid) < 5000:
        sw_stat, sw_p = scipy_stats.shapiro(model.resid)
        results["shapiro_stat"] = sw_stat
        results["shapiro_pvalue"] = sw_p

    jb_stat, jb_p, skew, kurtosis = sm.stats.jarque_bera(model.resid)
    results["jb_stat"] = jb_stat
    results["jb_pvalue"] = jb_p
    results["skewness"] = skew
    results["kurtosis"] = kurtosis

    # 4. Durbin-Watson
    dw = durbin_watson(model.resid)
    results["durbin_watson"] = dw

    # 5. 诊断图面板
    os.makedirs(plot_dir, exist_ok=True)
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))

    # 残差 vs 拟合值
    axes[0, 0].scatter(model.fittedvalues, model.resid, alpha=0.5, s=20)
    axes[0, 0].axhline(y=0, color="r", linestyle="--")
    axes[0, 0].set_xlabel("Fitted Values")
    axes[0, 0].set_ylabel("Residuals")
    axes[0, 0].set_title("Residuals vs Fitted")

    # Q-Q 图
    scipy_stats.probplot(model.resid, plot=axes[0, 1])
    axes[0, 1].set_title("Normal Q-Q Plot")

    # Scale-Location
    std_resid = model.get_influence().resid_studentized_internal
    axes[0, 2].scatter(model.fittedvalues, np.sqrt(np.abs(std_resid)), alpha=0.5, s=20)
    axes[0, 2].set_xlabel("Fitted Values")
    axes[0, 2].set_ylabel("√|Standardized Residuals|")
    axes[0, 2].set_title("Scale-Location")

    # Cook's Distance
    influence = model.get_influence()
    cooks_d = influence.cooks_distance[0]
    axes[1, 0].stem(range(len(cooks_d)), cooks_d, markerfmt=",")
    axes[1, 0].axhline(y=4 / len(cooks_d), color="r", linestyle="--", label=f"Threshold: {4/len(cooks_d):.4f}")
    axes[1, 0].set_xlabel("Observation")
    axes[1, 0].set_ylabel("Cook's Distance")
    axes[1, 0].set_title("Cook's Distance")
    axes[1, 0].legend()

    # 残差直方图
    axes[1, 1].hist(model.resid, bins=30, edgecolor="black", density=True)
    x_range = np.linspace(model.resid.min(), model.resid.max(), 100)
    axes[1, 1].plot(
        x_range,
        scipy_stats.norm.pdf(x_range, model.resid.mean(), model.resid.std()),
        "r-",
        linewidth=2,
    )
    axes[1, 1].set_xlabel("Residuals")
    axes[1, 1].set_title("Residual Distribution")

    # 杠杆值 vs 标准化残差
    leverage = influence.hat_matrix_diag
    axes[1, 2].scatter(leverage, std_resid, alpha=0.5, s=20)
    axes[1, 2].axhline(y=0, color="r", linestyle="--")
    axes[1, 2].set_xlabel("Leverage")
    axes[1, 2].set_ylabel("Standardized Residuals")
    axes[1, 2].set_title("Residuals vs Leverage")

    plt.tight_layout()
    plt.savefig(os.path.join(plot_dir, "diagnostics_panel.png"), dpi=150)
    plt.close()

    # 诊断总结
    results["summary"] = {
        "multicollinearity": "✅ 无问题" if results["max_vif"] < 5 else ("⚠️ 中等" if results["max_vif"] < 10 else "❌ 严重共线性"),
        "homoscedasticity": "✅ 同方差" if bp_p > 0.05 else "❌ 异方差",
        "normality": "✅ 正态" if jb_p > 0.05 else "❌ 非正态",
        "autocorrelation": "✅ 无自相关" if 1.5 < dw < 2.5 else "❌ 存在自相关",
    }

    return results


# ===========================
# 高级建模
# ===========================
def advanced_modeling(X, y, feature_cols, method="all"):
    """高级建模方法"""
    from sklearn.linear_model import ElasticNetCV, LassoCV, RidgeCV
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    from sklearn.model_selection import cross_val_score
    from sklearn.preprocessing import StandardScaler

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    results = {}

    if method in ("all", "ridge"):
        ridge = RidgeCV(alphas=np.logspace(-4, 4, 20), cv=5)
        ridge.fit(X_scaled, y)
        y_pred = ridge.predict(X_scaled)
        cv_scores = cross_val_score(ridge, X_scaled, y, cv=5, scoring="r2")
        results["ridge"] = {
            "alpha": safe_float(ridge.alpha_),
            "r2": r2_score(y, y_pred),
            "rmse": np.sqrt(mean_squared_error(y, y_pred)),
            "mae": mean_absolute_error(y, y_pred),
            "cv_r2_mean": cv_scores.mean(),
            "cv_r2_std": cv_scores.std(),
            "coefs": {f: safe_float(c) for f, c in zip(feature_cols, ridge.coef_)},
        }

    if method in ("all", "lasso"):
        lasso = LassoCV(alphas=np.logspace(-4, 2, 50), cv=5, max_iter=10000)
        lasso.fit(X_scaled, y)
        y_pred = lasso.predict(X_scaled)
        cv_scores = cross_val_score(lasso, X_scaled, y, cv=5, scoring="r2")
        selected = [
            f for f, c in zip(feature_cols, lasso.coef_) if abs(c) > 1e-6
        ]
        results["lasso"] = {
            "alpha": safe_float(lasso.alpha_),
            "r2": r2_score(y, y_pred),
            "rmse": np.sqrt(mean_squared_error(y, y_pred)),
            "mae": mean_absolute_error(y, y_pred),
            "cv_r2_mean": cv_scores.mean(),
            "cv_r2_std": cv_scores.std(),
            "coefs": {f: safe_float(c) for f, c in zip(feature_cols, lasso.coef_)},
            "selected_features": selected,
            "n_selected": len(selected),
        }

    if method in ("all", "elasticnet"):
        enet = ElasticNetCV(l1_ratio=[0.1, 0.3, 0.5, 0.7, 0.9], cv=5, max_iter=10000)
        enet.fit(X_scaled, y)
        y_pred = enet.predict(X_scaled)
        cv_scores = cross_val_score(enet, X_scaled, y, cv=5, scoring="r2")
        results["elasticnet"] = {
            "alpha": safe_float(enet.alpha_),
            "l1_ratio": safe_float(enet.l1_ratio_),
            "r2": r2_score(y, y_pred),
            "rmse": np.sqrt(mean_squared_error(y, y_pred)),
            "mae": mean_absolute_error(y, y_pred),
            "cv_r2_mean": cv_scores.mean(),
            "cv_r2_std": cv_scores.std(),
        }

    if method in ("all", "stepwise"):
        results["stepwise"] = stepwise_selection(X, y, feature_cols)

    return results


def stepwise_selection(X, y, feature_cols, direction="both"):
    """基于 AIC 的逐步回归"""
    import statsmodels.api as sm

    selected = []
    remaining = list(feature_cols)
    best_aic = np.inf

    # 前向选择
    while remaining:
        aic_values = {}
        for feat in remaining:
            test_features = selected + [feat]
            X_test = sm.add_constant(X[test_features])
            try:
                model = sm.OLS(y, X_test).fit()
                aic_values[feat] = model.aic
            except Exception:
                continue

        if not aic_values:
            break

        best_feat = min(aic_values, key=aic_values.get)
        if aic_values[best_feat] < best_aic:
            best_aic = aic_values[best_feat]
            selected.append(best_feat)
            remaining.remove(best_feat)
        else:
            break

        # 后向消除（双向逐步）
        if direction == "both" and len(selected) > 1:
            while True:
                worst_aic = best_aic
                worst_feat = None
                for feat in selected:
                    test_features = [f for f in selected if f != feat]
                    X_test = sm.add_constant(X[test_features])
                    try:
                        model = sm.OLS(y, X_test).fit()
                        if model.aic < worst_aic:
                            worst_aic = model.aic
                            worst_feat = feat
                    except Exception:
                        continue
                if worst_feat:
                    selected.remove(worst_feat)
                    remaining.append(worst_feat)
                    best_aic = worst_aic
                else:
                    break

    # 拟合最终模型
    if selected:
        X_final = sm.add_constant(X[selected])
        final_model = sm.OLS(y, X_final).fit()
        return {
            "selected_features": selected,
            "n_selected": len(selected),
            "aic": final_model.aic,
            "bic": final_model.bic,
            "r2": final_model.rsquared,
            "adj_r2": final_model.rsquared_adj,
            "summary": final_model.summary().as_text(),
        }
    return {"selected_features": [], "n_selected": 0}


# ===========================
# 报告生成
# ===========================
def generate_report(
    file_path,
    target_col,
    data_info,
    eda_results,
    preprocess_info,
    ols_model,
    diagnostics,
    advanced_results,
    output_path="regression_report.md",
):
    """生成 Markdown 分析报告"""

    report = []
    report.append(f"# 多元回归分析报告\n")
    report.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    report.append(f"**数据文件**: `{file_path}`\n")
    report.append(f"**目标变量**: `{target_col}`\n")
    report.append("---\n")

    # 1. 数据概况
    report.append("## 1. 数据概况\n")
    report.append(f"- 样本量: {data_info['shape'][0]} 行")
    report.append(f"- 变量数: {data_info['shape'][1]} 列")
    report.append(f"- 数值型变量: {len(data_info['numeric_cols'])} 个")
    report.append(f"- 分类型变量: {len(data_info['cat_cols'])} 个\n")

    if preprocess_info.get("missing_info"):
        report.append("### 缺失值处理\n")
        report.append("| 变量 | 处理方式 |")
        report.append("|------|---------|")
        for col, action in preprocess_info["missing_info"].items():
            report.append(f"| {col} | {action} |")
        report.append("")

    # 2. 探索性分析
    report.append("## 2. 探索性数据分析\n")
    report.append("### 描述性统计\n")
    report.append(eda_results["describe"].to_markdown())
    report.append("")

    if eda_results["high_corr_pairs"]:
        report.append("### 高相关性变量对 (|r| > 0.7)\n")
        report.append("| 变量1 | 变量2 | 相关系数 |")
        report.append("|-------|-------|---------|")
        for c1, c2, r in eda_results["high_corr_pairs"]:
            report.append(f"| {c1} | {c2} | {r:.3f} |")
        report.append("")

    report.append("### 可视化图表\n")
    report.append("- 相关系数热力图: `regression_plots/correlation_heatmap.png`")
    report.append("- 目标变量分布: `regression_plots/target_distribution.png`")
    report.append("- 散点图矩阵: `regression_plots/scatter_matrix.png`")
    report.append("- 箱线图: `regression_plots/boxplots.png`\n")

    # 3. OLS 回归结果
    report.append("## 3. OLS 回归模型\n")
    report.append("```")
    report.append(ols_model.summary().as_text())
    report.append("```\n")

    # 回归方程
    coefs = ols_model.params
    equation_parts = [f"{coefs.iloc[0]:.4f}"]
    for i, name in enumerate(coefs.index[1:], 1):
        sign = "+" if coefs.iloc[i] >= 0 else "-"
        equation_parts.append(f" {sign} {abs(coefs.iloc[i]):.4f}×{name}")
    report.append(f"**回归方程**: {target_col} = {''.join(equation_parts)}\n")

    report.append(f"- **R²** = {ols_model.rsquared:.4f}（模型解释了 {ols_model.rsquared*100:.1f}% 的变异）")
    report.append(f"- **调整 R²** = {ols_model.rsquared_adj:.4f}")
    report.append(f"- **F 统计量** = {ols_model.fvalue:.4f}，p = {ols_model.f_pvalue:.4e}")
    report.append(f"- **AIC** = {ols_model.aic:.2f}")
    report.append(f"- **BIC** = {ols_model.bic:.2f}\n")

    # 显著变量
    sig_vars = [
        (name, coefs[name], ols_model.pvalues[name])
        for name in coefs.index[1:]
        if ols_model.pvalues[name] < 0.05
    ]
    if sig_vars:
        report.append("### 显著变量 (p < 0.05)\n")
        report.append("| 变量 | 系数 | p 值 | 显著性 |")
        report.append("|------|------|------|--------|")
        for name, coef, p in sig_vars:
            stars = "***" if p < 0.001 else ("**" if p < 0.01 else "*")
            report.append(f"| {name} | {coef:.4f} | {p:.4e} | {stars} |")
        report.append("")

    # 4. 模型诊断
    report.append("## 4. 模型诊断\n")
    report.append("| 假设 | 检验方法 | 统计量 | p 值 | 结论 |")
    report.append("|------|---------|--------|------|------|")
    report.append(f"| 无多重共线性 | VIF | max={diagnostics['max_vif']:.2f} | — | {diagnostics['summary']['multicollinearity']} |")
    report.append(f"| 同方差性 | Breusch-Pagan | {diagnostics['bp_stat']:.4f} | {diagnostics['bp_pvalue']:.4f} | {diagnostics['summary']['homoscedasticity']} |")
    report.append(f"| 正态性 | Jarque-Bera | {diagnostics['jb_stat']:.4f} | {diagnostics['jb_pvalue']:.4f} | {diagnostics['summary']['normality']} |")
    report.append(f"| 无自相关 | Durbin-Watson | {diagnostics['durbin_watson']:.4f} | — | {diagnostics['summary']['autocorrelation']} |")
    report.append("")

    report.append("### VIF 详情\n")
    report.append(diagnostics["vif"].to_markdown(index=False))
    report.append("")

    report.append("### 诊断图\n")
    report.append("![诊断面板](regression_plots/diagnostics_panel.png)\n")

    # 5. 高级建模
    if advanced_results:
        report.append("## 5. 高级建模\n")
        report.append("### 模型比较\n")
        report.append("| 模型 | R² | RMSE | MAE | CV R²(mean±std) |")
        report.append("|------|-----|------|-----|-----------------|")

        for name, res in advanced_results.items():
            if isinstance(res, dict) and "r2" in res:
                cv_str = f"{res.get('cv_r2_mean', 0):.4f}±{res.get('cv_r2_std', 0):.4f}" if "cv_r2_mean" in res else "—"
                report.append(
                    f"| {name.title()} | {res['r2']:.4f} | {res.get('rmse', 0):.4f} | {res.get('mae', 0):.4f} | {cv_str} |"
                )
        report.append("")

        if "lasso" in advanced_results and "selected_features" in advanced_results["lasso"]:
            lasso_res = advanced_results["lasso"]
            report.append(f"### Lasso 变量选择（α={lasso_res['alpha']:.4f}）\n")
            report.append(f"保留变量 ({lasso_res['n_selected']}/{len(lasso_res['coefs'])}): {', '.join(lasso_res['selected_features'])}\n")

        if "stepwise" in advanced_results and advanced_results["stepwise"].get("selected_features"):
            sw_res = advanced_results["stepwise"]
            report.append(f"### 逐步回归结果\n")
            report.append(f"选入变量 ({sw_res['n_selected']}): {', '.join(sw_res['selected_features'])}")
            report.append(f"- AIC = {sw_res['aic']:.2f}")
            report.append(f"- R² = {sw_res['r2']:.4f}, Adj.R² = {sw_res['adj_r2']:.4f}\n")

    # 6. 结论
    report.append("## 6. 结论与建议\n")
    n_issues = sum(1 for v in diagnostics["summary"].values() if "❌" in v)
    if n_issues == 0:
        report.append("模型各项假设检验均满足，结果可靠。\n")
    else:
        report.append(f"模型有 {n_issues} 项假设检验未通过，建议：\n")
        if "❌" in diagnostics["summary"]["multicollinearity"]:
            report.append("- **多重共线性**：考虑删除高 VIF 变量或使用 Ridge/Lasso 回归")
        if "❌" in diagnostics["summary"]["homoscedasticity"]:
            report.append("- **异方差**：使用稳健标准误（HC3）或加权最小二乘法（WLS）")
        if "❌" in diagnostics["summary"]["normality"]:
            report.append("- **非正态**：大样本下影响较小，也可尝试变量变换（如对数变换）")
        if "❌" in diagnostics["summary"]["autocorrelation"]:
            report.append("- **自相关**：检查是否为时间序列数据，考虑使用 Newey-West 标准误")
        report.append("")

    report.append("---\n")
    report.append("*本报告由多元回归分析 Skill 自动生成*")

    report_text = "\n".join(report)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report_text)

    return report_text


# ===========================
# 主函数
# ===========================
def main():
    parser = argparse.ArgumentParser(description="多元回归分析工具")
    parser.add_argument("file_path", help="数据文件路径 (CSV/Excel/TSV)")
    parser.add_argument("--target", "-t", required=True, help="目标变量（因变量）名称")
    parser.add_argument("--features", "-f", default=None, help="自变量列表，逗号分隔")
    parser.add_argument(
        "--method",
        "-m",
        default="all",
        choices=["ols", "ridge", "lasso", "stepwise", "all"],
        help="建模方法",
    )
    parser.add_argument("--output", "-o", default="regression_report.md", help="输出报告路径")
    parser.add_argument("--no-plots", action="store_true", help="不生成图表")
    parser.add_argument("--standardize", action="store_true", help="标准化特征")
    parser.add_argument("--test-size", type=float, default=0.0, help="测试集比例 (0-1)")

    args = parser.parse_args()

    features = args.features.split(",") if args.features else None

    print("=" * 60)
    print("多元回归分析")
    print("=" * 60)

    # 阶段 1: 数据加载
    print("\n📊 阶段 1: 数据加载...")
    df = load_data(args.file_path)
    data_info = data_overview(df)
    print(f"  数据维度: {data_info['shape'][0]} 行 × {data_info['shape'][1]} 列")
    print(f"  数值变量: {data_info['numeric_cols']}")
    print(f"  分类变量: {data_info['cat_cols']}")

    if args.target not in df.columns:
        print(f"\n❌ 目标变量 '{args.target}' 不在数据中!")
        print(f"可用列: {df.columns.tolist()}")
        sys.exit(1)

    # 阶段 2: EDA
    print("\n📈 阶段 2: 探索性数据分析...")
    if not args.no_plots:
        eda_results = eda_analysis(df, args.target)
        if eda_results["high_corr_pairs"]:
            print("  ⚠️ 高相关性变量对:")
            for c1, c2, r in eda_results["high_corr_pairs"]:
                print(f"    {c1} ↔ {c2}: r = {r:.3f}")
    else:
        eda_results = {
            "corr_matrix": df.select_dtypes(include=[np.number]).corr(),
            "high_corr_pairs": [],
            "describe": df.describe(),
        }

    # 阶段 3: 预处理
    print("\n🔧 阶段 3: 数据预处理...")
    prep = preprocess_data(
        df, args.target, features, args.standardize, args.test_size
    )
    print(f"  最终样本量: {prep['n_samples']}")
    print(f"  特征数: {len(prep['feature_cols'])}")
    if prep["missing_info"]:
        print("  缺失值处理:")
        for col, action in prep["missing_info"].items():
            print(f"    {col}: {action}")

    # 阶段 4: OLS 回归
    print("\n📐 阶段 4: OLS 回归...")
    ols_model, X_const = fit_ols(prep["X"], prep["y"])
    print(ols_model.summary())

    # 阶段 5: 诊断
    print("\n🔍 阶段 5: 模型诊断...")
    diag = model_diagnostics(ols_model, X_const)
    print("\n诊断总结:")
    for key, val in diag["summary"].items():
        print(f"  {key}: {val}")
    print(f"\nVIF:\n{diag['vif'].to_string(index=False)}")

    # 阶段 6: 高级建模
    advanced = {}
    if args.method != "ols":
        print(f"\n🚀 阶段 6: 高级建模 ({args.method})...")
        advanced = advanced_modeling(
            prep["X"], prep["y"], prep["feature_cols"], args.method
        )
        for name, res in advanced.items():
            if isinstance(res, dict) and "r2" in res:
                print(f"  {name.title()}: R²={res['r2']:.4f}")

    # 阶段 7: 报告
    print(f"\n📝 阶段 7: 生成报告 → {args.output}")
    report = generate_report(
        args.file_path,
        args.target,
        data_info,
        eda_results,
        prep,
        ols_model,
        diag,
        advanced,
        args.output,
    )
    print(f"\n✅ 报告已保存到: {args.output}")
    print(f"📊 图表已保存到: regression_plots/")
    print("=" * 60)


if __name__ == "__main__":
    main()
