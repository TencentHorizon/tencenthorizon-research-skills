#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
命令行交互式问卷数据处理工具
支持：
1. 自定义调研名称
2. 选择问题进行交叉分析
"""

import sys
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import re
from typing import ClassVar, Dict, List, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

# 导入并行交叉分析模块
try:
    from parallel_cross_analysis import ParallelCrossAnalysis
    PARALLEL_ANALYSIS_AVAILABLE = True
    print("✓ 并行交叉分析模块已加载")
except ImportError as e:
    PARALLEL_ANALYSIS_AVAILABLE = False
    print(f"⚠️ 并行交叉分析模块加载失败: {e}")
    print("将使用传统单线程分析方式")


# 封面默认文字（中性默认值，使用者可通过参数覆盖）
DEFAULT_SURVEY_NAME = "问卷调研"
DEFAULT_SAMPLE_DESC = "在线问卷调查"

# 人口学维度档位识别
MAX_DIMENSION_LEVELS = 15        # 维度列不同取值超过这个数（多半是填空题）时，默认不作为交叉维度
MAX_NUMERIC_OPTION_ROWS = 11     # 数值题不同取值超过这个数时，只输出「总体」和「平均分」两行，不逐值列出
DATA_DRIVEN_DIMENSIONS = ('职业', '收入')       # 档位始终取数据里实际出现的取值
DYNAMIC_DIMENSIONS = ('操作系统', '设备型号')    # 档位从数据动态提取（按名称排序，最多 50 个）
MERGED_OTHER_LEVEL = '其他'      # 取值过多又被显式指定时，人数靠后的取值合并成这一档
# 兜底选项：排序时放在最后
FALLBACK_LEVEL_RE = re.compile(
    r'^(其他|其它)|以上(都|均|皆)不|都不是|均不是|不愿|不方便透露|拒绝回答|不清楚|不知道|说不清|保密')


def print_progress(current, total, prefix='', length=40):
    """打印进度条"""
    percent = current / total if total > 0 else 0
    percent_int = int(percent * 100)
    filled = int(length * percent)
    empty = length - filled
    bar = '#' * filled + '-' * empty
    sys.stdout.write(f'\r  {prefix} |{bar}| {percent_int}%')
    sys.stdout.flush()
    if current >= total:
        sys.stdout.write('\n')
        sys.stdout.flush()


def read_excel_with_progress(file_path, sheet_name=0):
    """读取Excel文件并显示进度"""
    from openpyxl import load_workbook
    import time
    
    # 加载文件进度
    for i in range(1, 11):
        print_progress(i, 10, '加载文件    ')
        time.sleep(0.05)
    wb = load_workbook(file_path, read_only=True, data_only=True)
    ws = wb.active if sheet_name == 0 else wb[sheet_name]
    
    # 获取总行数
    total_rows = ws.max_row
    
    # 读取数据
    data = []
    headers = None
    for idx, row in enumerate(ws.iter_rows(values_only=True)):
        if idx == 0:
            headers = list(row)
        else:
            data.append(list(row))
        if idx % 500 == 0 or idx == total_rows - 1:
            print_progress(idx + 1, total_rows, '读取数据    ')
    
    wb.close()
    return pd.DataFrame(data, columns=headers)


class MergedDataProcessor:
    """处理已合并的问卷数据表"""
    
    DIMENSION_CATEGORIES = {
        '职业': [],  # 从数据中识别，见 resolve_dimension_levels
        '收入': [],  # 从数据中识别，见 resolve_dimension_levels
        '性别': ['男', '女'],
        '年龄分组': ['30岁以下', '30-39岁', '40-49岁', '50岁及以上'],
        '学历': ['初中及以下', '高中/中专/技校', '大学专科', '大学本科', '硕士及以上'],
        '城市等级': ['一线城市', '二线城市', '三线城市', '四线城市', '五线城市'],
        '婚姻状况': ['未婚', '已婚', '离异', '丧偶'],
        '操作系统': [],  # 动态生成，从数据中自动提取
        '设备型号': [],  # 动态生成，从数据中自动提取
    }
    
    EDUCATION_MAPPING = {
        'A.初中及以下': '初中及以下', 'B.高中/中专/技校': '高中/中专/技校',
        'C.大学专科': '大学专科', 'D.大学本科': '大学本科', 'E.硕士及以上': '硕士及以上',
        '1': '初中及以下', '2': '高中/中专/技校', '3': '大学专科', '4': '大学本科', '5': '硕士及以上',
        '初中及以下': '初中及以下', '高中/中专/技校': '高中/中专/技校',
        '高中': '高中/中专/技校', '中专': '高中/中专/技校', '技校': '高中/中专/技校',
        '大学专科': '大学专科', '大专': '大学专科',
        '大学本科': '大学本科', '本科': '大学本科',
        '硕士及以上': '硕士及以上', '硕士': '硕士及以上', '博士': '硕士及以上',
    }
    
    GENDER_MAPPING = {
        'A.男': '男', 'B.女': '女',
        '1': '男', '2': '女',  # 数字编码
        '男': '男', '女': '女',  # 已经是目标值
        '男性': '男', '女性': '女',
    }
    MARRIAGE_MAPPING = {
        'A.未婚': '未婚', 'B.已婚': '已婚', 'C.离异': '离异', 'D.丧偶': '丧偶',
        '1': '未婚', '2': '已婚', '3': '离异', '4': '丧偶',
        '未婚': '未婚', '已婚': '已婚', '离异': '离异', '丧偶': '丧偶',
    }
    CITY_LEVEL_MAPPING = {
        '一线城市': '一线城市', '新一线城市': '一线城市', '二线城市': '二线城市',
        '三线城市': '三线城市', '四线城市': '四线城市', '五线城市': '五线城市'
    }
    
    def __init__(self, source_file: str, target_file: str, survey_name: str = None, cross_questions: List[str] = None, custom_filter_rules: List[Dict] = None, question_as_dimension: str = None, questions_as_dimensions: List[List[str]] = None, cross_all_questions: bool = False, age_groups: List[str] = None, use_parallel: bool = True, use_weight: bool = False, weight_col: str = 'weight', enabled_dimensions: List[str] = None, org_name: str = None, logo_path: str = None, sample_desc: str = None, collect_date: str = None, explicit_dimensions: List[str] = None, level_overrides: Dict[str, List[str]] = None):
        self.source_file = Path(source_file)
        self.target_file = Path(target_file)
        self.survey_name = survey_name or DEFAULT_SURVEY_NAME
        # 封面可选信息：机构名、logo 图片路径、投放设计说明、回收时间（均由使用者提供，不传则用中性默认值或不显示）
        self.org_name = (org_name or "").strip()
        self.logo_path = Path(logo_path).expanduser() if logo_path else None
        self.sample_desc = (sample_desc or "").strip() or DEFAULT_SAMPLE_DESC
        self.collect_date = (collect_date or "").strip() or datetime.now().strftime("%Y/%m/%d")
        self.use_parallel = use_parallel and PARALLEL_ANALYSIS_AVAILABLE
        self.cross_questions = cross_questions or []
        self.custom_filter_rules = custom_filter_rules or []
        self.question_as_dimension = question_as_dimension
        self.questions_as_dimensions = questions_as_dimensions or []
        self.cross_all_questions = cross_all_questions  # 是否将所有题目作为交叉维度
        self.removed_users_count = 0
        self.custom_removed_count = 0
        
        # 启用的人口学交叉维度（None 表示全部启用，保持兼容）
        self.enabled_dimensions = enabled_dimensions or list(self.DIMENSION_CATEGORIES.keys())
        
        # 权重配置
        self.use_weight = use_weight
        self.weight_col = weight_col or 'weight'
        self._weights = None  # 缓存权重列
        
        # 自定义年龄分段
        self.custom_age_groups = age_groups or self.DIMENSION_CATEGORIES['年龄分组']

        # 更新DIMENSION_CATEGORIES
        self.DIMENSION_CATEGORIES = self.DIMENSION_CATEGORIES.copy()
        self.DIMENSION_CATEGORIES['年龄分组'] = self.custom_age_groups

        # 维度档位识别：使用者显式指定的维度（取值过多时也照用）、使用者覆盖的档位
        self.explicit_dimensions = set(explicit_dimensions or [])
        self.level_overrides = dict(level_overrides or {})
        self.level_report = {}       # 维度 -> 档位识别结果（inspect 与 stats 共用）
        self.LEVEL_DISPLAY = {}      # 维度 -> {档位取值: 表头显示文字}（去掉字母/数字前缀）
        self._level_merge = {}       # 维度 -> {原取值: 合并后的取值}
        self.skipped_dimensions = {} # 维度 -> 列名（取值过多、默认不用的维度）
        self.collapsed_numeric_questions = {}  # 只输出总体行和平均分行的数值题 -> 不同取值个数

        # 性能优化：编译正则表达式
        self.multi_choice_detect_pattern = re.compile(r'[;；]')
        
        # 缓存
        self._dimension_masks_cache = None
        self._str_columns_cache = None

    def _get_weights(self, df: pd.DataFrame) -> pd.Series:
        """获取权重列；未启用或不存在时返回1.0"""
        if not self.use_weight:
            return pd.Series([1.0] * len(df), index=df.index)
        if self.weight_col in df.columns:
            weights = pd.to_numeric(df[self.weight_col], errors='coerce').fillna(0.0)
        else:
            print(f"⚠️ 未找到权重列 '{self.weight_col}'，将使用等权重1.0")
            weights = pd.Series([1.0] * len(df), index=df.index)
        return weights
    
    def _w_sum(self, mask: pd.Series, weights: pd.Series) -> float:
        """加权求和：mask为True的位置的权重之和"""
        return (mask * weights).sum()
    
    def _w_mean(self, values: pd.Series, weights: pd.Series) -> float:
        """加权平均值"""
        valid = values.notna() & weights.notna() & (weights > 0)
        if valid.sum() == 0:
            return 0.0
        return (values[valid] * weights[valid]).sum() / weights[valid].sum()

    def _create_dimension_mask(self, df: pd.DataFrame, dim_col: str, category: str, dim_name: str) -> pd.Series:
        """创建维度掩码，处理各种数据格式 (与ParallelCrossAnalysis保持同步)"""
        if dim_col not in df.columns:
            return pd.Series([False] * len(df), index=df.index)
        
        # 1. 直接匹配
        mask = df[dim_col] == category
        
        # 2. 如果没有匹配到，尝试模糊匹配（处理带前缀的情况，如"A.男"）
        if not mask.any():
            # 将列转换为字符串并检查是否包含类别文本
            mask = df[dim_col].astype(str).str.contains(re.escape(str(category)), na=False)

        return mask
    
    def find_attention_check_questions(self, df: pd.DataFrame) -> Dict[str, str]:
        """
        查找专注度检验题目
        返回: {题目列名: 正确答案}
        """
        attention_questions = {}
        
        # 匹配模式：检验专注度、认真阅读等关键词
        patterns = [
            r'检验.*专注度.*请.*选择.*第([一二三四五六七八九十\d]+)个选项',
            r'认真阅读.*请.*选择.*第([一二三四五六七八九十\d]+)个选项',
            r'本题请.*选择.*第([一二三四五六七八九十\d]+)个选项',
        ]
        
        # 数字映射
        num_map = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, 
                   '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
        
        for col in df.columns:
            col_str = str(col)
            for pattern in patterns:
                match = re.search(pattern, col_str)
                if match:
                    num_str = match.group(1)
                    # 转换数字
                    if num_str in num_map:
                        correct_num = num_map[num_str]
                    else:
                        try:
                            correct_num = int(num_str)
                        except:
                            continue
                    
                    # 获取该列的选项，找到第N个选项
                    options = df[col].dropna().unique()
                    # 按字母排序（A, B, C, D...）
                    sorted_options = sorted([str(o) for o in options if pd.notna(o)])
                    
                    if correct_num <= len(sorted_options):
                        correct_answer = sorted_options[correct_num - 1]
                        attention_questions[col] = correct_answer
                        print(f"  发现专注度检验题: {col_str[:50]}...")
                        print(f"    正确答案应为第{correct_num}个选项: {correct_answer}")
                    break
        
        return attention_questions
    
    def filter_attention_check_users(self, df: pd.DataFrame, attention_questions: Dict[str, str]) -> pd.DataFrame:
        """
        剔除专注度检验不通过的用户
        """
        if not attention_questions:
            return df
        
        original_count = len(df)
        mask = pd.Series([True] * len(df), index=df.index)
        
        for col, correct_answer in attention_questions.items():
            # 用户的回答需要包含正确答案（考虑多选情况）
            col_mask = df[col].astype(str).str.contains(re.escape(str(correct_answer)), na=False)
            mask = mask & col_mask
        
        df_filtered = df[mask].copy()
        self.removed_users_count = original_count - len(df_filtered)
        
        print(f"\n  专注度检验结果:")
        print(f"    原始用户数: {original_count}")
        print(f"    剔除异常用户: {self.removed_users_count}")
        print(f"    有效用户数: {len(df_filtered)}")
        
        return df_filtered
    
    def apply_custom_filter_rules(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        应用自定义剔除规则（支持AND/OR组合条件）
        规则格式: {'logic': 'AND/OR/SINGLE', 'conditions': [条件列表]}
        """
        if not self.custom_filter_rules:
            return df
        
        original_count = len(df)
        
        def evaluate_condition(df, cond):
            """评估单个条件，返回布尔掩码"""
            col = cond['column']
            operator = cond['operator']
            value = cond['value']
            
            if col not in df.columns:
                print(f"  警告: 列不存在，跳过该条件")
                return pd.Series([True] * len(df), index=df.index)
            
            # == (剔除): 删除匹配用户 → 保留不匹配的
            # != (只保留): 保留匹配用户 → 删除不匹配的
            if operator == '==':
                return df[col].astype(str) != str(value)
            elif operator == '!=':
                return df[col].astype(str) == str(value)
            return pd.Series([True] * len(df), index=df.index)
        
        for rule_group in self.custom_filter_rules:
            logic = rule_group['logic']
            conditions = rule_group['conditions']
            
            before_count = len(df)
            
            if logic == 'SINGLE' or len(conditions) == 1:
                # 单条件
                cond = conditions[0]
                mask = evaluate_condition(df, cond)
                df = df[mask].copy()
                desc = f"第{cond.get('q_idx', '?')}题 {cond['operator']} {cond['value']}"
            elif logic == 'AND':
                # AND: 所有条件都满足
                mask = pd.Series([True] * len(df), index=df.index)
                for cond in conditions:
                    mask = mask & evaluate_condition(df, cond)
                df = df[mask].copy()
                desc_parts = [f"第{c.get('q_idx', '?')}题{c['operator']}{c['value']}" for c in conditions]
                desc = ' AND '.join(desc_parts)
            elif logic == 'OR':
                # OR: 任一条件满足
                mask = pd.Series([False] * len(df), index=df.index)
                for cond in conditions:
                    mask = mask | evaluate_condition(df, cond)
                df = df[mask].copy()
                desc_parts = [f"第{c.get('q_idx', '?')}题{c['operator']}{c['value']}" for c in conditions]
                desc = ' OR '.join(desc_parts)
            
            removed = before_count - len(df)
            if removed > 0:
                print(f"    规则: {desc} -> 剔除 {removed} 人")
        
        self.custom_removed_count = original_count - len(df)
        
        if self.custom_removed_count > 0:
            print(f"\n  自定义规则剔除结果:")
            print(f"    剔除用户数: {self.custom_removed_count}")
            print(f"    剩余用户数: {len(df)}")
        
        return df
    
    def load_data(self) -> pd.DataFrame:
        df = read_excel_with_progress(self.source_file)
        print(f"  读取完成: {len(df)} 行, {len(df.columns)} 列")
        return df
    
    # 每个维度的搜索关键词（支持别名，如 "城市级别" 也匹配 "城市等级"）
    _DIM_KEYWORDS: ClassVar[Dict[str, List[str]]] = {
        '职业': ['职业'],
        '性别': ['性别'],
        '学历': ['学历'],
        '婚姻状况': ['婚姻状况', '婚姻'],
        '年龄分组': ['年龄分组', '年龄分段'],
        '城市等级': ['城市等级', '城市分级', '城市级别'],
        '操作系统': ['操作系统'],
        '设备型号': ['设备型号'],
    }
    
    def find_dimension_columns(self, df: pd.DataFrame, enabled_dimensions: List[str] = None) -> Dict[str, str]:
        # 使用实例配置或传入的启用维度列表；None 表示全部启用（兼容旧行为）
        if enabled_dimensions is None:
            enabled_dimensions = self.enabled_dimensions
        enabled_set = set(enabled_dimensions)
        
        dimension_cols = {}
        
        # 第一轮：精确列名匹配（优先无编号的干净列名）
        exact_mapping = {
            '职业': '职业',
            '性别': '性别',
            '学历': '学历',
            '婚姻状况': '婚姻状况',
            '年龄分组': '年龄分段',
            '收入': '月收入',
            '城市等级': '城市分级',
            '操作系统': '操作系统',
            '设备型号': '设备型号',
        }
        for dim, col_name in exact_mapping.items():
            if dim not in enabled_set:
                continue
            if col_name in df.columns:
                dimension_cols[dim] = col_name
        
        # 第二轮：别名精确列名匹配（如 "城市级别" 整列名）
        aliased_mapping = {
            '城市等级': '城市级别',
            '年龄分组': '年龄分组',
        }
        for dim, alias in aliased_mapping.items():
            if dim not in enabled_set:
                continue
            if dim not in dimension_cols and alias in df.columns:
                dimension_cols[dim] = alias
                print(f"  使用别名匹配维度: {dim} -> {alias}")
        
        # 第三轮：关键词模糊匹配（优先无题号前缀的列，避免误匹配普通题目）
        still_missing = [d for d in self._DIM_KEYWORDS if d not in dimension_cols and d in enabled_set]
        if still_missing:
            for col in df.columns:
                col_str = str(col)
                # 先跳过带题号前缀的列，优先用无编号列
                if re.match(r'^(\d+|[Qq]\d+|第\d+)[\.、题]', col_str):
                    continue
                for dim in still_missing:
                    if dim in dimension_cols:
                        continue
                    for kw in self._DIM_KEYWORDS[dim]:
                        if kw in col_str:
                            dimension_cols[dim] = col
                            break
        
        # 第四轮：从带编号的列中补漏（如 "46.城市级别" 匹配到 "城市等级"）
        for dim in still_missing:
            if dim in dimension_cols:
                continue
            for col in df.columns:
                col_str = str(col)
                for kw in self._DIM_KEYWORDS[dim]:
                    if kw in col_str:
                        dimension_cols[dim] = col
                        print(f"  从编号列中匹配维度: {dim} -> {col} (关键词={kw})")
                        break
                if dim in dimension_cols:
                    break
        
        return dimension_cols
    
    def find_question_columns(self, df: pd.DataFrame, dimension_cols: Dict[str, str]) -> List[str]:
        """识别问题列：人口学维度列本身若是题目（如5.营业收入），保留为题目。"""
        # 精确排除的人口学维度列（不作为题目）
        exact_dim_exclude = set(dimension_cols.values())
        # 精确排除已知的维度/位置/原始人口列（仅精确匹配，避免子串误杀题目列）
        exact_dim_exclude.update({
            '城乡', '行业', '月收入',
            '城市', '地区', '年龄',    # 从exclude_substrings移至此（精确匹配，避免误杀如Q48.城市）
            '省份', '地理位置省', '地理位置市'
        })

        # 子串排除的非题目列（仅用于系统/元数据列，这些词几乎不可能出现在题目中）
        exclude_substrings = [
            'openid', 'ID', 'Unnamed', '提交答卷时间', '答题时长（秒）',
            '编号', '开始答题时间', '结束答题时间', '答题时长', '序号', 'weight',
        ]

        question_cols = []
        # 构建人口学维度列名集合（精确匹配列名，而非关键词模糊匹配）
        _demographic_dim_names = {'性别', '年龄分组', '年龄分段', '学历', '城市等级', '婚姻状况', '操作系统', '设备型号'}
        _demographic_cols = set()
        for dim_name in _demographic_dim_names:
            if dim_name in dimension_cols:
                _demographic_cols.add(dimension_cols[dim_name])
        for col in df.columns:
            col_str = str(col)
            # 精确排除：维度列本身是题目（以题号开头）且非人口学维度时，保留为题
            # 人口学维度（如"41.性别"）仅作维度，不作为独立题目统计
            if col_str in exact_dim_exclude:
                if re.match(r'^\d+[\.、]', col_str) and col_str not in _demographic_cols:
                    question_cols.append(col)
                continue
            # 子串排除
            if any(exc in col_str for exc in exclude_substrings):
                continue
            if not col_str.startswith('Unnamed'):
                question_cols.append(col)
        return question_cols
    
    def standardize_dimension_values(self, df: pd.DataFrame, dimension_cols: Dict[str, str]) -> pd.DataFrame:
        df = df.copy()
        mappings = {
            '学历': self.EDUCATION_MAPPING, '性别': self.GENDER_MAPPING,
            '婚姻状况': self.MARRIAGE_MAPPING, '城市等级': self.CITY_LEVEL_MAPPING
        }
        for dim_name, col_name in dimension_cols.items():
            if dim_name in mappings and col_name in df.columns:
                before_sample = df[col_name].dropna().head(3).tolist()
                df[col_name] = df[col_name].map(
                    lambda x: mappings[dim_name].get(str(x), str(x)) if pd.notna(x) else x
                )
                after_sample = df[col_name].dropna().head(3).tolist()
                print(f"    标准化维度: {dim_name} (列={col_name}) {before_sample} -> {after_sample}")
            elif col_name not in df.columns:
                print(f"    ⚠️ 维度列 {col_name} 不存在于数据中，跳过标准化")
        
        # 处理年龄分段
        # 如果用户自定义了年龄分段，需要从原始年龄列重新计算
        if '年龄分组' in dimension_cols:
            age_col = dimension_cols['年龄分组']  # 这是年龄分段列
            # 检查是否有原始的数值年龄列
            if '年龄' in df.columns and age_col != '年龄':
                # 使用原始年龄列重新计算分段
                age_ranges = self._parse_age_groups(self.custom_age_groups)
                df[age_col] = df['年龄'].apply(lambda x: self._age_to_group(x, age_ranges))
            elif age_col in df.columns:
                # 如果只有年龄分段列，尝试转换（可能不成功）
                age_ranges = self._parse_age_groups(self.custom_age_groups)
                # 检查现有数据是否已经是分段格式
                sample_val = df[age_col].dropna().iloc[0] if len(df[age_col].dropna()) > 0 else None
                if sample_val and isinstance(sample_val, (int, float)):
                    # 是数值，可以转换
                    df[age_col] = df[age_col].apply(lambda x: self._age_to_group(x, age_ranges))
                elif sample_val and '岁' in str(sample_val):
                    # 已经是分段格式，如果自定义分段与默认不同，需要特殊处理
                    if self.custom_age_groups != ['30岁以下', '30-39岁', '40-49岁', '50岁及以上']:
                        print(f"  Warning: Age column is already segmented, cannot convert to custom segments")
                        print(f"     请确保数据中有原始数值年龄列，或使用默认年龄分段")

        return df
    
    def _parse_age_groups(self, groups: List[str]) -> List[tuple]:
        """解析年龄分段为区间列表"""
        result = []
        for g in groups:
            g = g.strip()
            if '以下' in g:
                match = re.search(r'(\d+)', g)
                if match:
                    result.append((0, int(match.group(1)), g))
            elif '及以上' in g or '以上' in g:
                match = re.search(r'(\d+)', g)
                if match:
                    result.append((int(match.group(1)), 999, g))
            elif '-' in g:
                match = re.search(r'(\d+)\s*[-—]\s*(\d+)', g)
                if match:
                    result.append((int(match.group(1)), int(match.group(2)) + 1, g))
        return result
    
    def _age_to_group(self, age, ranges: List[tuple]) -> str:
        """将年龄数值转换为分段"""
        if pd.isna(age):
            return None
        try:
            age = int(age)
            for min_val, max_val, label in ranges:
                if min_val <= age < max_val:
                    return label
        except:
            # 如果已经是分段字符串，直接返回
            return str(age) if age else None
        return None
    
    # ------------------------------------------------------------------ 维度档位识别
    @staticmethod
    def _level_text(value) -> str:
        """取值转成文字，整数值的浮点数去掉 .0"""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value).strip()

    @staticmethod
    def _parse_level_prefix(text: str):
        """解析选项前缀，返回 (前缀类型, 序号, 去掉前缀的文字)，没有前缀时返回 None。
        支持字母前缀（A. B、 C)）、数字前缀（1. 2、 3)，点号后紧跟数字时按小数处理，不算前缀）、圈码前缀（①②③）。"""
        s = str(text).strip()
        m = re.match(r'^([A-Za-z])(?:\s*[.．、)）:：]\s*|\s+)(\S.*)$', s)
        if m:
            return ('letter', ord(m.group(1).upper()) - ord('A'), m.group(2).strip())
        m = re.match(r'^(\d{1,2})\s*(?:[.．](?!\d)|[、)）:：])\s*(\S.*)$', s)
        if m:
            return ('number', int(m.group(1)), m.group(2).strip())
        m = re.match(r'^([①-⑳])\s*[.．、)）:：]?\s*(\S.*)$', s)
        if m:
            return ('circled', ord(m.group(1)) - 0x2460, m.group(2).strip())
        return None

    @staticmethod
    def _is_fallback_level(text: str) -> bool:
        """其他、以上都不是、不愿透露这类兜底选项"""
        return bool(FALLBACK_LEVEL_RE.search(str(text).strip()))

    @staticmethod
    def _first_amount(text) -> Optional[float]:
        """文字里第一个数字（识别 万/千/k 单位，如「5千-1万」取 5000，「1-3万」取 10000），没有数字返回 None"""
        s = re.sub(r'(?<=\d)[,，](?=\d{3})', '', str(text))
        m = re.search(r'(\d+(?:\.\d+)?)\s*([万千wWkK]?)', s)
        if not m:
            return None
        unit = m.group(2)
        if not unit:
            m2 = re.match(r'\s*[-~～至到]\s*\d+(?:\.\d+)?\s*([万千wWkK])', s[m.end():])
            if m2:
                unit = m2.group(1)
        value = float(m.group(1))
        if unit in ('万', 'w', 'W'):
            value *= 10000
        elif unit in ('千', 'k', 'K'):
            value *= 1000
        return value

    @staticmethod
    def _bound_rank(text) -> int:
        """同一金额下，「以下」排前，区间居中，「以上」排后"""
        s = str(text)
        if re.search(r'以下|以内|不到|不足|低于|少于|未满', s):
            return 0
        if re.search(r'以上|超过|高于|多于', s):
            return 2
        return 1

    def _sort_levels(self, labels: List[str], label_counts: Dict[str, int],
                     prefix_rank: Optional[Dict[str, int]]) -> Tuple[List[str], str]:
        """档位排序：有前缀按前缀，带数字（金额）按第一个数字，否则按人数从多到少。兜底选项始终排最后。
        返回 (排好的档位, 排序依据 prefix/number/count)"""
        fallback = [l for l in labels if self._is_fallback_level(l)]
        main = [l for l in labels if l not in fallback]
        if prefix_rank is not None:
            main.sort(key=lambda l: (prefix_rank.get(l, 10 ** 6), -label_counts[l], l))
            mode = 'prefix'
        else:
            amounts = {l: self._first_amount(l) for l in main}
            with_number = [l for l in main if amounts[l] is not None]
            if len(with_number) >= 2 and len(with_number) * 2 >= len(main):
                # 不带数字的取值（如「无收入」）排在带数字的前面
                main.sort(key=lambda l: (0, -label_counts[l], 0, l) if amounts[l] is None
                          else (1, amounts[l], self._bound_rank(l), l))
                mode = 'number'
            else:
                main.sort(key=lambda l: (-label_counts[l], l))
                mode = 'count'
        fallback.sort(key=lambda l: (-label_counts[l], l))
        return main + fallback, mode

    def _standard_levels_match(self, df: pd.DataFrame, col: str, dim_name: str) -> bool:
        """标准档位在数据里是否至少匹配上一个"""
        return any(self._create_dimension_mask(df, col, cat, dim_name).any()
                   for cat in self.DIMENSION_CATEGORIES.get(dim_name, []))

    def _level_display(self, dim_name: str, category) -> str:
        """档位在表头、封面、分布行里显示的文字（数据识别的档位去掉前缀）"""
        return self.LEVEL_DISPLAY.get(dim_name, {}).get(category, category)

    @staticmethod
    def _apply_level_merge(series: pd.Series, merge: Dict) -> pd.Series:
        s = series.astype(object)
        hit = s.isin(list(merge.keys()))
        s.loc[hit] = s.loc[hit].map(merge)
        return s

    def apply_level_merges(self, df: pd.DataFrame, dimension_cols: Dict[str, str]) -> pd.DataFrame:
        """把档位识别时的取值合并（同名合并、取值过多合并为「其他」）应用到另一份数据（封面用）"""
        if not self._level_merge:
            return df
        df = df.copy()
        for dim_name, merge in self._level_merge.items():
            col = dimension_cols.get(dim_name)
            if col in df.columns:
                df[col] = self._apply_level_merge(df[col], merge)
        return df

    def resolve_dimension_levels(self, df: pd.DataFrame, dimension_cols: Dict[str, str]):
        """确定每个人口学维度的档位，结果写入 DIMENSION_CATEGORIES 和 level_report。
        - 职业、收入：取数据里实际出现的取值
        - 性别、学历、城市等级、婚姻状况、年龄分组：用标准档位，一个都匹配不上时改用数据里的实际取值
        - 操作系统、设备型号：沿用动态提取的档位
        - 使用者用 level_overrides 覆盖的维度：按覆盖的档位和顺序
        - 数据识别的维度取值超过 MAX_DIMENSION_LEVELS 个：默认不作为维度，显式指定时保留人数最多的几档，其余合并为「其他」
        返回 (df, dimension_cols)，df 里只有需要合并取值的维度列会被改写。"""
        dimension_cols = dict(dimension_cols)
        for dim_name, col in list(dimension_cols.items()):
            if col not in df.columns:
                continue
            raw_counts = {}
            for value, n in df[col].dropna().value_counts().items():
                if self._level_text(value) != '':
                    raw_counts[value] = int(n)
            info = {'col': str(col), 'distinct': len(raw_counts)}
            notes = []
            override = self.level_overrides.get(dim_name)
            if not raw_counts:
                info.update(source='empty', used=False, levels=[], notes=['该列没有有效取值，不作为维度'])
                self.level_report[dim_name] = info
                del dimension_cols[dim_name]
                continue

            if not override and dim_name in DYNAMIC_DIMENSIONS:
                source = 'dynamic'
            elif not override and dim_name not in DATA_DRIVEN_DIMENSIONS and \
                    self._standard_levels_match(df, col, dim_name):
                source = 'standard'
            else:
                source = None

            if source:
                levels = list(self.DIMENSION_CATEGORIES.get(dim_name, []))
            else:
                if not override and dim_name not in DATA_DRIVEN_DIMENSIONS:
                    source = 'data_fallback'
                    notes.append(f"标准档位（{'、'.join(map(str, self.DIMENSION_CATEGORIES.get(dim_name, [])))}）"
                                 f"在数据里一个都匹配不上，改用数据里的实际取值")
                else:
                    source = 'data'
                texts = {r: self._level_text(r) for r in raw_counts}
                parsed = {r: self._parse_level_prefix(texts[r]) for r in raw_counts}
                non_fallback = [r for r in raw_counts
                                if not self._is_fallback_level(parsed[r][2] if parsed[r] else texts[r])]
                kinds = {parsed[r][0] for r in non_fallback if parsed[r]}
                indexes = [parsed[r][1] for r in non_fallback if parsed[r]]
                prefixed = bool(non_fallback) and all(parsed[r] for r in non_fallback) and \
                    len(kinds) == 1 and len(set(indexes)) == len(indexes)
                kind = next(iter(kinds)) if prefixed else None
                label_of, prefix_rank = {}, {}
                for r in raw_counts:
                    p = parsed[r]
                    if prefixed and p and p[0] == kind:
                        label_of[r] = p[2]
                        prefix_rank[p[2]] = min(prefix_rank.get(p[2], p[1]), p[1])
                    else:
                        label_of[r] = texts[r]
                # 去掉前缀后同名的取值合并为一档
                groups = {}
                for r in sorted(raw_counts, key=lambda r: (-raw_counts[r], texts[r])):
                    groups.setdefault(label_of[r], []).append(r)
                merge, cat_of, label_counts = {}, {}, {}
                for label, raws in groups.items():
                    cat_of[label] = raws[0]
                    label_counts[label] = sum(raw_counts[r] for r in raws)
                    for r in raws[1:]:
                        merge[r] = raws[0]
                ordered, mode = self._sort_levels(list(groups), label_counts, prefix_rank if prefixed else None)
                info['order'] = mode

                if override:
                    matched, unmatched = [], []
                    for item in override:
                        key = str(item).strip()
                        hit = key if key in groups else None
                        if hit is None:
                            hit = next((label_of[r] for r in raw_counts if texts[r] == key), None)
                        if hit is None:
                            p = self._parse_level_prefix(key)
                            if p and p[2] in groups:
                                hit = p[2]
                        if hit is None:
                            unmatched.append(key)
                        elif hit not in matched:
                            matched.append(hit)
                    if unmatched:
                        info['override_unmatched'] = unmatched
                        notes.append(f"覆盖的档位在数据里找不到，已忽略：{'、'.join(unmatched)}")
                    if matched:
                        source = 'override'
                        ordered = matched
                    else:
                        notes.append('覆盖的档位一个都找不到，改用自动识别的档位')
                        override = None

                if not override and len(ordered) > MAX_DIMENSION_LEVELS:
                    info['too_many'] = True
                    if dim_name not in self.explicit_dimensions:
                        notes.append(f"取值过多（{len(ordered)} 个，超过 {MAX_DIMENSION_LEVELS} 个），多半是填空题，"
                                     f"默认不作为维度。显式指定该维度时才使用，人数靠后的取值合并为「{MERGED_OTHER_LEVEL}」")
                        top = sorted(ordered, key=lambda l: (-label_counts[l], l))[:20]
                        info.update(source=source, used=False, notes=notes,
                                    levels=[{'level': l, 'n': label_counts[l]} for l in top],
                                    levels_truncated=len(ordered) > len(top))
                        self.level_report[dim_name] = info
                        self.skipped_dimensions[dim_name] = col
                        del dimension_cols[dim_name]
                        continue
                    main = [l for l in ordered if not self._is_fallback_level(l)]
                    keep = set(sorted(main, key=lambda l: (-label_counts[l], l))[:MAX_DIMENSION_LEVELS - 1])
                    rest = [l for l in groups if l not in keep]
                    for l in rest:
                        for r in groups[l]:
                            merge[r] = MERGED_OTHER_LEVEL
                    ordered = [l for l in ordered if l in keep] + [MERGED_OTHER_LEVEL]
                    cat_of[MERGED_OTHER_LEVEL] = MERGED_OTHER_LEVEL
                    info['merged_values'] = len(rest)
                    notes.append(f"取值过多（{len(groups)} 个），按显式指定使用，保留人数最多的 {len(keep)} 档，"
                                 f"其余 {len(rest)} 个取值合并为「{MERGED_OTHER_LEVEL}」")

                levels = [cat_of[l] for l in ordered]
                self.LEVEL_DISPLAY[dim_name] = {cat_of[l]: l for l in ordered}
                if merge:
                    self._level_merge[dim_name] = merge
                    df[col] = self._apply_level_merge(df[col], merge)

            self.DIMENSION_CATEGORIES[dim_name] = levels
            # 各档人数（不加权）与未归入任何档位的人数
            level_rows = []
            any_mask = pd.Series(False, index=df.index)
            for cat in levels:
                mask = self._create_dimension_mask(df, col, cat, dim_name)
                any_mask = any_mask | mask
                level_rows.append({'level': self._level_text(self._level_display(dim_name, cat)), 'n': int(mask.sum())})
            valid = df[col].notna() & (df[col].astype(str).str.strip() != '')
            unmatched_mask = valid & ~any_mask
            info.update(source=source, used=True, levels=level_rows, unmatched_n=int(unmatched_mask.sum()))
            if unmatched_mask.any():
                vc = df.loc[unmatched_mask, col].value_counts().head(10)
                info['unmatched_values'] = {self._level_text(k): int(v) for k, v in vc.items()}
            if notes:
                info['notes'] = notes
            self.level_report[dim_name] = info
            print(f"  维度档位: {dim_name}（{source}）-> {[r['level'] for r in level_rows]}")
        return df, dimension_cols

    def prepare_dimensions(self, df: pd.DataFrame):
        """识别维度列、统一取值、确定各维度档位。process() 与 stats_pipeline 的体检共用。
        返回 (df, dimension_cols, all_dimension_cols)。all_dimension_cols 含因取值过多被跳过的维度，用于把它们排除在题目之外。"""
        dimension_cols = self.find_dimension_columns(df)

        # 动态生成操作系统和设备型号的类别列表
        for dim_name in DYNAMIC_DIMENSIONS:
            if dim_name in dimension_cols:
                col = dimension_cols[dim_name]
                unique_vals = df[col].dropna().unique()
                # 过滤掉空值和过长的值
                clean_vals = sorted([
                    str(v) for v in unique_vals
                    if pd.notna(v) and str(v).strip() and len(str(v)) <= 50
                ])
                # 限制类别数量（太多类别会导致报告膨胀）
                if len(clean_vals) > 50:
                    # 取出现频率最高的前50个
                    val_counts = df[col].dropna().value_counts()
                    clean_vals = [str(v) for v in val_counts.head(50).index.tolist()]
                self.DIMENSION_CATEGORIES[dim_name] = clean_vals
                print(f"  动态类别: {dim_name} -> {len(clean_vals)} 种 ({clean_vals[:5]}{'...' if len(clean_vals) > 5 else ''})")

        print(f"  找到维度列: {list(dimension_cols.keys())}")
        df = self.standardize_dimension_values(df, dimension_cols)
        all_dimension_cols = dict(dimension_cols)
        df, dimension_cols = self.resolve_dimension_levels(df, dimension_cols)
        return df, dimension_cols, all_dimension_cols

    def numeric_question_summary(self, df: pd.DataFrame, question_cols: List[str]) -> List[Dict]:
        """数值题（选项全是数字、至少 3 个取值）的不同取值个数，以及是否只输出总体行和平均分行"""
        out = []
        for col in question_cols:
            options, _ = self._extract_options(df[col].dropna())
            if options and self._is_numeric_scale_question(options):
                out.append({'col': str(col), 'distinct': len(options),
                            'summary_only': len(options) > MAX_NUMERIC_OPTION_ROWS})
        return out

    def _collapse_numeric_question_rows(self, rows: List[Dict]) -> List[Dict]:
        """数值题不同取值超过 MAX_NUMERIC_OPTION_ROWS 个时，只保留「总体」和「平均分」两行"""
        by_question = {}
        for r in rows:
            by_question.setdefault(r.get('问题内容'), []).append(r)
        drop = set()
        for question, rs in by_question.items():
            if not any(r.get('问题选项') == '平均分' for r in rs):
                continue
            option_rows = [r for r in rs if r.get('问题选项') not in ('总体', '平均分')]
            if len(option_rows) > MAX_NUMERIC_OPTION_ROWS:
                drop.update(id(r) for r in option_rows)
                self.collapsed_numeric_questions[str(question)] = len(option_rows)
        if drop:
            print(f"  数值题取值超过 {MAX_NUMERIC_OPTION_ROWS} 个，只保留总体行和平均分行: "
                  f"{list(self.collapsed_numeric_questions)}")
        return [r for r in rows if id(r) not in drop]

    def _is_numeric_scale_question(self, options) -> bool:
        """判断是否为数值打分题（选项都是数字）"""
        if len(options) == 0:
            return False
        
        numeric_count = 0
        for v in options:
            v_str = str(v).strip()
            # 匹配纯数字、带小数点的数字、或带"分"的格式
            if re.match(r'^[\d]+\.?[\d]*[分]?$', v_str):
                numeric_count += 1
        
        # 如果所有选项都是数值格式，且选项数量>=3（排除是/否这类）
        return numeric_count == len(options) and len(options) >= 3
    
    def _extract_numeric_value(self, value) -> Optional[float]:
        """从值中提取数值"""
        if pd.isna(value):
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            # 尝试从字符串中提取数字
            str_val = str(value)
            match = re.search(r'-?\d+\.?\d*', str_val)
            if match:
                return float(match.group())
            return None
    
    def _extract_letter_prefix(self, option) -> Optional[str]:
        """从选项文本中提取字母前缀，如 'A.北京' -> 'A'，'B、上海' -> 'B'"""
        if pd.isna(option):
            return None
        s = str(option).strip()
        match = re.match(r'^([A-Za-z])[\s.．、]*', s)
        if match:
            return match.group(1).upper()
        return None
    
    def _letter_to_index(self, letter: str) -> Optional[int]:
        """字母转下标，A->0, B->1"""
        if not letter or len(letter) != 1:
            return None
        letter = letter.upper()
        if 'A' <= letter <= 'Z':
            return ord(letter) - ord('A')
        return None
    
    def _index_to_letter(self, index: int) -> Optional[str]:
        """下标转字母，0->A, 1->B"""
        if 0 <= index <= 25:
            return chr(ord('A') + index)
        return None
    
    def _is_letter_prefixed_options(self, options: List[str]) -> bool:
        """判断所有选项是否都带有字母前缀"""
        if not options:
            return False
        return all(self._extract_letter_prefix(opt) is not None for opt in options)
    
    def _sort_and_fill_letter_options(self, options: List[str]) -> List[str]:
        """对字母前缀选项排序，并填充 A~max 之间的缺失字母（人数为0也显示）"""
        if not options:
            return []
        
        letter_map = {}
        non_letter_options = []  # 没有字母前缀的选项（如纯"其它"）
        for opt in options:
            letter = self._extract_letter_prefix(opt)
            if letter is not None:
                letter_map[letter] = opt
            else:
                non_letter_options.append(opt)
        
        if not letter_map:
            return sorted(options)
        
        max_letter = max(letter_map.keys())
        max_idx = self._letter_to_index(max_letter)
        if max_idx is None:
            return sorted(options)
        
        # 从现有选项推断分隔格式（'.' / '．' / '、'）
        sample_opt = list(letter_map.values())[0]
        if '．' in sample_opt:
            placeholder = '{letter}．'
        elif '、' in sample_opt:
            placeholder = '{letter}、'
        else:
            placeholder = '{letter}.'
        
        result = []
        other_options = []
        for i in range(max_idx + 1):
            letter = self._index_to_letter(i)
            if letter in letter_map:
                opt = letter_map[letter]
                if self._is_other_option(self._strip_letter_prefix_from_option(opt)):
                    other_options.append(opt)
                else:
                    result.append(opt)
            else:
                result.append(placeholder.format(letter=letter))
        result.extend(other_options)
        # 没有字母前缀的选项（如纯文本"其它"）追加到末尾
        result.extend(non_letter_options)
        return result
    
    def _strip_letter_prefix_from_option(self, option) -> str:
        """去掉选项文本开头的字母前缀，如 'A.北京' -> '北京'（必须有分隔符，避免误匹配'AI'等）"""
        if pd.isna(option):
            return option
        s = str(option).strip()
        match = re.match(r'^([A-Za-z])[\s.．、]+\s*(.*)$', s)
        if match:
            return match.group(2).strip()
        return s
    
    def _is_other_option(self, text: str) -> bool:
        """判断文本是否为'其它'/'其他'类选项（含'其它（请注明）'等）"""
        text = str(text).strip()
        return bool(re.match(r'^(其它|其他)([（(].*?[）)])?$', text))
    
    def _sort_options_with_other_last(self, options: List[str]) -> List[str]:
        """排序选项，将'其它'/'其他'（含'其它（请注明）'等）放在最后"""
        def sort_key(opt):
            text = self._strip_letter_prefix_from_option(str(opt).strip())
            if self._is_other_option(text):
                return (1, text)
            return (0, text)
        return sorted(options, key=sort_key)
    
    def _extract_option_name_from_col(self, col_name: str) -> str:
        """从矩阵题列名中提取选项名称（':' 或 '：' 后的部分）"""
        if '：' in col_name:
            return col_name.split('：', 1)[-1].strip()
        elif ':' in col_name:
            return col_name.split(':', 1)[-1].strip()
        return col_name
    
    def _sort_matrix_sub_cols(self, sub_cols: List[str]) -> List[str]:
        """对矩阵题的子列排序，确保'其它'/'其他'选项在最后"""
        def sort_key(col):
            opt_name = self._extract_option_name_from_col(col)
            if self._is_other_option(opt_name):
                return (1, opt_name)
            return (0, opt_name)
        return sorted(sub_cols, key=sort_key)
    
    @staticmethod
    def _protect_thousand_commas(text: str) -> str:
        """保护数字中的千位分隔逗号（如 $130,000），避免被误当作多选分隔符"""
        if pd.isna(text):
            return text
        s = str(text)
        # 匹配数字之间的逗号：前面是数字，后面是3位数字（可能再跟逗号或词边界）
        # 例如: $130,000 中的逗号, 1,000,000 中的两个逗号
        pattern = r'(?<=\d),(?=\d{3}(?:,|\b))'
        while re.search(pattern, s):
            s = re.sub(pattern, '__THOUSAND_COMMA__', s)
        return s
    
    @staticmethod
    def _restore_thousand_commas(text: str) -> str:
        """还原被保护的千位分隔逗号"""
        if pd.isna(text):
            return text
        return str(text).replace('__THOUSAND_COMMA__', ',')
    
    def _is_true_multi_choice(self, values: pd.Series) -> bool:
        """判断是否为真正的多选题（值内包含分隔符且分隔后是多个独立选项）"""
        if values.empty:
            return False
        
        # 先保护千位逗号，再检查是否还有真正的多选分隔符
        protected_values = values.apply(
            lambda x: self._protect_thousand_commas(x) if pd.notna(x) else x
        )
        has_delimiter = protected_values.astype(str).str.contains(r'[;；]', regex=True).any()
        if not has_delimiter:
            return False
        
        # 如果存在字母前缀选项，检查是否有值包含多个带字母前缀的部分
        sample_values = [str(v) for v in values.dropna().unique() if pd.notna(v)]
        has_letter_prefix = all(self._extract_letter_prefix(v) is not None for v in sample_values) if sample_values else False
        
        if has_letter_prefix:
            multi_choice_count = 0
            for val in protected_values.dropna():
                s = str(val)
                if not re.search(r'[;；]', s):
                    continue
                parts = [p.strip() for p in re.split(r'[;；]', s) if p.strip()]
                letter_parts = [p for p in parts if self._extract_letter_prefix(p) is not None]
                if len(letter_parts) >= 2:
                    multi_choice_count += 1
            # 只要有至少一个值包含多个带字母前缀的选项，就视为多选
            return multi_choice_count > 0
        
        # 非字母前缀的保守判断：多个值包含分隔符才视为多选
        delimiter_values = protected_values[protected_values.astype(str).str.contains(r'[;；]', regex=True)]
        if len(delimiter_values) < 2:
            return False
        
        # 区分自然语言逗号和真正的多选分隔符
        # 真正的多选: 拆分后的子选项会在不同用户的值之间重叠
        #   例: "北京, 上海" vs "北京, 广州" → "北京" 同时出现在两个值中
        # 自然语言逗号: 每个选项文本的句子片段各不相同，不会重叠
        #   例: "一般，虽然便宜，但经常不够好用" → 各句片段都是独特的
        parts_by_value = []
        for v in delimiter_values.head(min(10, len(delimiter_values))):
            parts = [p.strip() for p in re.split(r'[;；]', v) if p.strip()]
            if parts:
                parts_by_value.append(set(parts))
        
        if len(parts_by_value) < 2:
            return False
        
        # 统计每个子选项在不同值中出现的次数
        part_count = {}
        for part_set in parts_by_value:
            for p in part_set:
                part_count[p] = part_count.get(p, 0) + 1
        
        # 至少2个子选项在多个不同值中出现 → 真正的多选
        shared_parts = sum(1 for cnt in part_count.values() if cnt >= 2)
        return shared_parts >= 2
    
    def _extract_options(self, values: pd.Series) -> Tuple[List[str], bool]:
        """从列值中提取完整选项列表并排序，返回 (options, is_multiple)"""
        if values.empty:
            return [], False
        
        all_unique = [str(o) for o in values.unique() if pd.notna(o)]
        is_multiple = self._is_true_multi_choice(values)
        
        if is_multiple:
            options = set()
            for val in values:
                if pd.notna(val):
                    # 先保护千位逗号，再按多选分隔符拆分，最后还原千位逗号
                    protected = self._protect_thousand_commas(str(val))
                    parts = [p.strip() for p in re.split(r'[;；]', protected) if p.strip()]
                    parts = [self._restore_thousand_commas(p) for p in parts]
                    # 字母前缀选项只保留带字母前缀的部分，但保留"其它/其他"选项
                    if self._is_letter_prefixed_options(all_unique):
                        parts = [p for p in parts if self._extract_letter_prefix(p) is not None or self._is_other_option(p)]
                    options.update(parts)
            options = list(options)
        else:
            options = all_unique
        
        # 检测打分题（数字选项）
        is_numeric_scale = self._is_numeric_scale_question(options)
        if is_numeric_scale:
            options = sorted(options, key=lambda x: self._extract_numeric_value(x) or 0, reverse=True)
            options = [int(self._extract_numeric_value(opt)) for opt in options]
            return options, is_multiple
        
        # 字母前缀选项：排序并填充缺失字母
        if self._is_letter_prefixed_options(options):
            options = self._sort_and_fill_letter_options(options)
        else:
            options = self._sort_options_with_other_last(options)
        
        return options, is_multiple
    
    def calculate_statistics(self, df: pd.DataFrame, question_col: str, dimension_cols: Dict[str, str]) -> List[Dict]:
        results = []
        all_values = df[question_col].dropna()
        weights = self._get_weights(df)
        
        options, is_multiple = self._extract_options(all_values)
        if not options:
            return results
        
        is_numeric_scale = self._is_numeric_scale_question(options)
        
        # 计算有效回答权重（非空值），总体行使用有效回答权重
        valid_count = self._w_sum(df[question_col].notna(), weights)
        
        # 总体行
        total_row = {
            '问题内容': question_col, '问题选项': '总体',
            '整体人群 - 回答人数': valid_count, '整体人群 - 百分比': 1.0
        }
        # 添加各维度总体（显示权重：该分类下回答了本题的有效权重）
        for dim_name, dim_col in dimension_cols.items():
            if dim_col not in df.columns:
                continue
            if dim_col == question_col:
                continue
            for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                # 使用该分类下回答本题的有效权重（去除缺失值）
                dim_count = self._w_sum(dim_mask & df[question_col].notna(), weights)
                total_row[f'{dim_name} - {category}'] = dim_count
        results.append(total_row)
        
        # 存储各选项的百分比（用于计算平均分）
        option_percentages = {}
        
        # 各选项行
        for option in options:
            if is_numeric_scale:
                # 打分题：匹配数值（支持原始数据中的浮点数如10.0）
                option_mask = df[question_col].apply(lambda x: self._extract_numeric_value(x) == option if pd.notna(x) else False)
            elif is_multiple:
                option_mask = df[question_col].astype(str).str.contains(re.escape(str(option)), na=False)
            else:
                option_mask = df[question_col].astype(str) == str(option)
            
            option_count = self._w_sum(option_mask, weights)
            # 使用有效回答权重计算百分比，确保加起来等于100%
            option_pct = option_count / valid_count if valid_count > 0 else 0
            option_percentages[option] = option_pct
            
            option_row = {
                '问题内容': question_col, '问题选项': option,
                '整体人群 - 回答人数': option_count, '整体人群 - 百分比': option_pct
            }
            # 各维度统计
            for dim_name, dim_col in dimension_cols.items():
                if dim_col not in df.columns:
                    continue
                if dim_col == question_col:
                    continue
                for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                    # 创建维度掩码，考虑可能的数据格式变化
                    dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                    
                    # 该维度下的有效回答权重
                    dim_valid = self._w_sum(dim_mask & df[question_col].notna(), weights)
                    dim_option_count = self._w_sum(option_mask & dim_mask, weights)
                    dim_pct = dim_option_count / dim_valid if dim_valid > 0 else 0
                    option_row[f'{dim_name} - {category}'] = dim_pct
            results.append(option_row)
        
        # 如果是打分题，计算平均分并插入到总体行后面
        if is_numeric_scale:
            avg_score = sum(
                opt * pct for opt, pct in option_percentages.items()
            )
            avg_row = {
                '问题内容': question_col, '问题选项': '平均分',
                '整体人群 - 回答人数': '', '整体人群 - 百分比': round(avg_score, 2)
            }
            # 计算各维度的平均分
            for dim_name, dim_col in dimension_cols.items():
                if dim_col not in df.columns:
                    continue
                if dim_col == question_col:
                    continue
                for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                    dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                    dim_valid = self._w_sum(dim_mask & df[question_col].notna(), weights)
                    if dim_valid > 0:
                        dim_avg = 0
                        for option in options:
                            option_mask = df[question_col].apply(lambda x: self._extract_numeric_value(x) == option if pd.notna(x) else False)
                            dim_option_count = self._w_sum(option_mask & dim_mask, weights)
                            dim_pct = dim_option_count / dim_valid
                            dim_avg += option * dim_pct
                        avg_row[f'{dim_name} - {category}'] = round(dim_avg, 2)
                    else:
                        avg_row[f'{dim_name} - {category}'] = 0.0
            # 插入到总体行后面（索引1的位置）
            results.insert(1, avg_row)
        
        return results
    
    def calculate_statistics_option_matrix(self, df: pd.DataFrame, question_title: str,
                                           sub_cols: List[str], dimension_cols: Dict[str, str]) -> List[Dict]:
        """处理选项矩阵题（多列同题号，各子列共享同一套字母前缀选项，如多维度打分/评价）。
        
        与普通单列统计的区别：
        - 汇总所有子列的完整选项集合，确保选择人数为0的选项也展示
        - 对子列排序，确保'其它'/'其他'选项位于整套题末尾
        """
        results = []
        weights = self._get_weights(df)
        # 排序子列：确保'其它'/'其他'选项在最后
        sub_cols = self._sort_matrix_sub_cols(sub_cols)
        
        # 汇总所有子列中出现过的选项，按字母前缀排序
        all_options = {}  # prefix -> (full_text, stripped_text)
        for col in sub_cols:
            for v in df[col].dropna():
                v_str = str(v).strip()
                m = re.match(r'^([A-Za-z])[\s.．、]+\s*(.*)$', v_str)
                if m:
                    prefix = m.group(1).upper()
                    all_options[prefix] = (v_str, m.group(2).strip())
        
        sorted_prefixes = sorted(all_options.keys())
        option_stripped = [all_options[p][1] for p in sorted_prefixes]
        option_full = {p: all_options[p][0] for p in sorted_prefixes}
        
        # 逐子列统计，每个子列使用完整选项集合
        for sub_col in sub_cols:
            sub_values = df[sub_col].dropna()
            sub_valid = self._w_sum(df[sub_col].notna(), weights)
            
            # 总体行
            total_row = {
                '问题内容': sub_col, '问题选项': '总体',
                '整体人群 - 回答人数': sub_valid, '整体人群 - 百分比': 1.0
            }
            for dim_name, dim_col in dimension_cols.items():
                if dim_col not in df.columns:
                    continue
                if dim_col in sub_cols:
                    continue
                for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                    dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                    dim_count = self._w_sum(dim_mask & df[sub_col].notna(), weights)
                    total_row[f'{dim_name} - {category}'] = dim_count
            results.append(total_row)
            
            # 各选项行（使用完整选项集合，包括选择人数为0的选项）
            for idx, prefix in enumerate(sorted_prefixes):
                stripped = option_stripped[idx]
                full = option_full[prefix]
                
                option_mask = df[sub_col].apply(
                    lambda x: (str(x).strip() == full or 
                              self._strip_letter_prefix_from_option(x) == stripped) if pd.notna(x) else False
                )
                option_count = self._w_sum(option_mask, weights)
                option_pct = option_count / sub_valid if sub_valid > 0 else 0
                
                option_row = {
                    '问题内容': sub_col, '问题选项': stripped,
                    '整体人群 - 回答人数': option_count, '整体人群 - 百分比': option_pct
                }
                for dim_name, dim_col in dimension_cols.items():
                    if dim_col not in df.columns:
                        continue
                    if dim_col in sub_cols:
                        continue
                    for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                        dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                        dim_valid = self._w_sum(dim_mask & df[sub_col].notna(), weights)
                        dim_option_count = self._w_sum(option_mask & dim_mask, weights)
                        dim_pct = dim_option_count / dim_valid if dim_valid > 0 else 0
                        option_row[f'{dim_name} - {category}'] = dim_pct
                results.append(option_row)
        
        return results
    
    def calculate_statistics_option_matrix_with_dim(self, df: pd.DataFrame, question_title: str,
                                                     sub_cols: List[str], dimension_cols: Dict[str, str],
                                                     questions_as_dim_list: List[tuple],
                                                     dimension_masks: Dict[str, pd.Series] = None) -> List[Dict]:
        """处理选项矩阵题，支持问题维度交叉分析。"""
        results = []
        weights = self._get_weights(df)
        # 排序子列：确保'其它'/'其他'选项在最后
        sub_cols = self._sort_matrix_sub_cols(sub_cols)
        
        # 汇总所有子列中出现过的选项，按字母前缀排序
        all_options = {}
        for col in sub_cols:
            for v in df[col].dropna():
                v_str = str(v).strip()
                m = re.match(r'^([A-Za-z])[\s.．、]+\s*(.*)$', v_str)
                if m:
                    prefix = m.group(1).upper()
                    all_options[prefix] = (v_str, m.group(2).strip())
        
        sorted_prefixes = sorted(all_options.keys())
        option_stripped = [all_options[p][1] for p in sorted_prefixes]
        option_full = {p: all_options[p][0] for p in sorted_prefixes}
        
        # 预处理问题维度信息
        dim_infos = []
        for question_dim_col, question_dim_options in questions_as_dim_list:
            is_multi_choice_matrix = question_dim_col.startswith('__MULTI_CHOICE__')
            is_score_matrix = question_dim_col.startswith('__SCORE_MATRIX__')
            question_dim_title = ""
            
            if is_score_matrix:
                parts = question_dim_col.replace('__SCORE_MATRIX__', '').split('|||TITLE|||')
                if len(parts) > 1:
                    question_dim_title = parts[1]
            elif is_multi_choice_matrix:
                parts = question_dim_col.replace('__MULTI_CHOICE__', '').split('|||TITLE|||')
                if len(parts) > 1:
                    question_dim_title = parts[1]
            else:
                question_dim_title = question_dim_col
            
            dim_infos.append({
                'dim_col': question_dim_col,
                'dim_options': question_dim_options,
                'question_title': question_dim_title
            })
        
        # 逐子列统计
        for sub_col in sub_cols:
            sub_values = df[sub_col].dropna()
            sub_valid = self._w_sum(df[sub_col].notna(), weights)
            
            # 总体行
            total_row = {
                '问题内容': sub_col, '问题选项': '总体',
                '整体人群 - 回答人数': sub_valid, '整体人群 - 百分比': 1.0
            }
            # 人口维度
            for dim_name, dim_col in dimension_cols.items():
                if dim_col not in df.columns or dim_col in sub_cols:
                    continue
                for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                    if dimension_masks:
                        key = f'dim_{dim_name}_{category}'
                        dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    else:
                        dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                    dim_count = self._w_sum(dim_mask & df[sub_col].notna(), weights)
                    total_row[f'{dim_name} - {category}'] = dim_count
            
            # 问题维度
            for dim_info in dim_infos:
                question_dim_col = dim_info['dim_col']
                question_dim_options = dim_info['dim_options']
                q_dim_title = dim_info['question_title']
                for q_opt in question_dim_options:
                    if dimension_masks:
                        key = f'qdim_{question_dim_col}_{q_opt}'
                        q_dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                        # 总体行显示该子群中实际回答该子列的权重
                        q_dim_count = self._w_sum(q_dim_mask & df[sub_col].notna(), weights)
                    else:
                        q_dim_count = 0
                    total_row[f'{q_dim_title} - {q_opt}'] = q_dim_count
            
            results.append(total_row)
            
            # 各选项行（使用完整选项集合，包括选择人数为0的选项）
            for idx, prefix in enumerate(sorted_prefixes):
                stripped = option_stripped[idx]
                full = option_full[prefix]
                
                option_mask = df[sub_col].apply(
                    lambda x: (str(x).strip() == full or 
                              self._strip_letter_prefix_from_option(x) == stripped) if pd.notna(x) else False
                )
                option_count = self._w_sum(option_mask, weights)
                option_pct = option_count / sub_valid if sub_valid > 0 else 0
                
                option_row = {
                    '问题内容': sub_col, '问题选项': stripped,
                    '整体人群 - 回答人数': option_count, '整体人群 - 百分比': option_pct
                }
                # 人口维度
                for dim_name, dim_col in dimension_cols.items():
                    if dim_col not in df.columns or dim_col in sub_cols:
                        continue
                    for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                        if dimension_masks:
                            key = f'dim_{dim_name}_{category}'
                            dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                        else:
                            dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                        dim_valid = self._w_sum(dim_mask & df[sub_col].notna(), weights)
                        dim_option_count = self._w_sum(option_mask & dim_mask, weights)
                        dim_pct = dim_option_count / dim_valid if dim_valid > 0 else 0
                        option_row[f'{dim_name} - {category}'] = dim_pct
                
                # 问题维度
                for dim_info in dim_infos:
                    question_dim_col = dim_info['dim_col']
                    question_dim_options = dim_info['dim_options']
                    q_dim_title = dim_info['question_title']
                    for q_opt in question_dim_options:
                        if dimension_masks:
                            key = f'qdim_{question_dim_col}_{q_opt}'
                            q_dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                        else:
                            q_dim_mask = pd.Series([False] * len(df))
                        # 使用该子群中实际回答了该子列的权重作为分母
                        q_dim_valid = self._w_sum(q_dim_mask & df[sub_col].notna(), weights)
                        q_dim_option_count = self._w_sum(option_mask & q_dim_mask, weights)
                        q_dim_pct = q_dim_option_count / q_dim_valid if q_dim_valid > 0 else 0
                        option_row[f'{q_dim_title} - {q_opt}'] = q_dim_pct
                
                results.append(option_row)
        
        return results
    
    def precompute_dimension_masks(self, df: pd.DataFrame, dimension_cols: Dict[str, str], 
                                    questions_as_dim_list: List[tuple]) -> Dict[str, pd.Series]:
        """预计算所有维度的mask，避免重复计算（性能优化）"""
        dimension_masks = {}
        
        # 人口维度mask
        for dim_name, dim_col in dimension_cols.items():
            dim_cats = self.DIMENSION_CATEGORIES.get(dim_name, [])
            print(f"    计算维度mask: {dim_name} (列={dim_col})，分类={dim_cats}")
            if dim_col not in df.columns:
                print(f"      ⚠️ 列 {dim_col} 不存在于df中！")
                for category in dim_cats:
                    key = f'dim_{dim_name}_{category}'
                    dimension_masks[key] = pd.Series([False] * len(df))
                continue
            # 打印列的前5个非空值用于调试
            sample_vals = df[dim_col].dropna().head(5).tolist()
            print(f"      列前5个值: {sample_vals}")
            for category in dim_cats:
                key = f'dim_{dim_name}_{category}'
                mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                dimension_masks[key] = mask
                print(f"      {category}: {mask.sum()} 行匹配")
        
        # 问题维度mask
        total_dim_cols = len(questions_as_dim_list)
        for i, (dim_col, dim_options) in enumerate(questions_as_dim_list):
            is_multi_choice_matrix = dim_col.startswith('__MULTI_CHOICE__')
            is_score_matrix = dim_col.startswith('__SCORE_MATRIX__')
            
            if is_score_matrix:
                parts = dim_col.replace('__SCORE_MATRIX__', '').split('|||TITLE|||')
                matrix_cols = parts[0].split('|||')
                for q_opt in dim_options:
                    key = f'qdim_{dim_col}_{q_opt}'
                    score_mask = pd.Series([False] * len(df))
                    for col in matrix_cols:
                        if col in df.columns:
                            col_mask = df[col].apply(lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False)
                            score_mask = score_mask | col_mask
                    dimension_masks[key] = score_mask
            elif is_multi_choice_matrix:
                parts = dim_col.replace('__MULTI_CHOICE__', '').split('|||TITLE|||')
                matrix_cols = parts[0].split('|||')
                for q_opt in dim_options:
                    key = f'qdim_{dim_col}_{q_opt}'
                    opt_col = None
                    for col in matrix_cols:
                        if col.endswith(str(q_opt)) or str(q_opt) in col:
                            opt_col = col
                            break
                    if opt_col and opt_col in df.columns:
                        col_values = df[opt_col].astype(str)
                        dimension_masks[key] = (df[opt_col].notna()) & (~col_values.isin(['', 'nan', 'None', '否', '无']))
                    else:
                        dimension_masks[key] = pd.Series([False] * len(df))
            else:
                is_multi_choice = self._is_true_multi_choice(df[dim_col].dropna())
                is_score = all(str(opt).replace('.', '').replace('-', '').isdigit() for opt in dim_options if opt)
                
                for q_opt in dim_options:
                    key = f'qdim_{dim_col}_{q_opt}'
                    if is_multi_choice:
                        dimension_masks[key] = df[dim_col].astype(str).str.contains(re.escape(str(q_opt)), na=False)
                    elif is_score:
                        dimension_masks[key] = df[dim_col].apply(lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False)
                    else:
                        dimension_masks[key] = df[dim_col].astype(str) == str(q_opt)
            
            if (i + 1) % 1 == 0 or (i + 1) == total_dim_cols:
                print_progress(i + 1, total_dim_cols, prefix='Pre-computing   ')
        
        return dimension_masks
    
    def calculate_statistics_multi_choice_matrix(self, df: pd.DataFrame, question_title: str, 
                                                   sub_cols: List[str], dimension_cols: Dict[str, str]) -> List[Dict]:
        """处理多选矩阵题（同一题号的多个子列合并显示）
        
        Args:
            df: 数据框
            question_title: 题目主干（如 "2.以下不同领域的话题，你在网络上都会关注哪些？"）
            sub_cols: 子列列表（如 ["2. xxx：时事资讯...", "2. xxx：财经评论..."]）
            dimension_cols: 维度列
        
        Returns:
            统计结果列表
        """
        results = []
        weights = self._get_weights(df)
        # 排序子列：确保"其它"/"其他"选项在最后
        sub_cols = self._sort_matrix_sub_cols(sub_cols)
        # 多选矩阵题的有效回答人数：至少回答了一个子列的权重
        sub_data = df[sub_cols]
        sub_valid_mask = sub_data.notna().any(axis=1)
        valid_count = self._w_sum(sub_valid_mask, weights)
        total_count = len(df)
        
        # 总体行
        total_row = {
            '问题内容': question_title, '问题选项': '总体',
            '整体人群 - 回答人数': valid_count, '整体人群 - 百分比': 1.0
        }
        # 添加各维度总体（显示权重：该分类下回答了本题的有效权重）
        for dim_name, dim_col in dimension_cols.items():
            if dim_col not in df.columns:
                continue
            if dim_col in sub_cols:
                continue
            for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                dim_count = self._w_sum(dim_mask & sub_valid_mask, weights)
                total_row[f'{dim_name} - {category}'] = dim_count
        results.append(total_row)
        
        # 各选项行（每个子列作为一个选项）
        for sub_col in sub_cols:
            # 提取选项名称（冒号后面的部分）
            option_name = self._extract_option_name_from_col(sub_col)
            
            # 统计选择了该选项的权重（非空值且不为"否"/"无"等表示选择了）
            col_values = df[sub_col].astype(str)
            option_mask = df[sub_col].notna() & (~col_values.isin(['', 'nan', 'None', '否', '无']))
            option_count = self._w_sum(option_mask, weights)
            option_pct = option_count / valid_count if valid_count > 0 else 0
            
            option_row = {
                '问题内容': question_title, '问题选项': option_name,
                '整体人群 - 回答人数': option_count, '整体人群 - 百分比': option_pct
            }
            
            # 各维度统计
            for dim_name, dim_col in dimension_cols.items():
                if dim_col in sub_cols:
                    continue
                for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                    dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                    # 使用该子群中实际回答该多选题的权重作为分母
                    dim_valid = self._w_sum(dim_mask & sub_valid_mask, weights)
                    dim_option_count = self._w_sum(option_mask & dim_mask, weights)
                    dim_pct = dim_option_count / dim_valid if dim_valid > 0 else 0
                    option_row[f'{dim_name} - {category}'] = dim_pct
            
            results.append(option_row)
        
        return results
    
    def calculate_statistics_multi_choice_matrix_with_dim(self, df: pd.DataFrame, question_title: str,
                                                           sub_cols: List[str], dimension_cols: Dict[str, str],
                                                           questions_as_dim_list: List[tuple],
                                                           dimension_masks: Dict[str, pd.Series] = None) -> List[Dict]:
        """处理多选矩阵题，支持问题维度交叉分析"""
        results = []
        weights = self._get_weights(df)
        # 排序子列：确保"其它"/"其他"选项在最后
        sub_cols = self._sort_matrix_sub_cols(sub_cols)
        # 多选矩阵题的有效回答人数：至少回答了一个子列的权重
        sub_data = df[sub_cols]
        sub_valid_mask = sub_data.notna().any(axis=1)
        valid_count = self._w_sum(sub_valid_mask, weights)
        total_count = len(df)
        
        # 预处理问题维度信息
        dim_infos = []
        for question_dim_col, question_dim_options in questions_as_dim_list:
            is_multi_choice_matrix = question_dim_col.startswith('__MULTI_CHOICE__')
            is_score_matrix = question_dim_col.startswith('__SCORE_MATRIX__')
            question_dim_title = ""
            
            if is_score_matrix:
                parts = question_dim_col.replace('__SCORE_MATRIX__', '').split('|||TITLE|||')
                if len(parts) > 1:
                    question_dim_title = parts[1]
            elif is_multi_choice_matrix:
                parts = question_dim_col.replace('__MULTI_CHOICE__', '').split('|||TITLE|||')
                if len(parts) > 1:
                    question_dim_title = parts[1]
            else:
                question_dim_title = question_dim_col
            
            dim_infos.append({
                'dim_col': question_dim_col,
                'dim_options': question_dim_options,
                'question_title': question_dim_title
            })
        
        # 总体行
        total_row = {
            '问题内容': question_title, '问题选项': '总体',
            '整体人群 - 回答人数': valid_count, '整体人群 - 百分比': 1.0
        }
        # 人口维度（显示权重：该分类下回答了本题的有效权重）
        for dim_name, dim_col in dimension_cols.items():
            if dim_col in sub_cols:
                continue
            for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                if dimension_masks:
                    key = f'dim_{dim_name}_{category}'
                    dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    dim_count = self._w_sum(dim_mask & sub_valid_mask, weights)
                else:
                    dim_mask = df[dim_col] == category
                    dim_count = self._w_sum(dim_mask & sub_valid_mask, weights)
                total_row[f'{dim_name} - {category}'] = dim_count
        
        # 问题维度
        for dim_info in dim_infos:
            question_dim_col = dim_info['dim_col']
            question_dim_options = dim_info['dim_options']
            question_dim_title = dim_info['question_title']
            
            for q_opt in question_dim_options:
                if dimension_masks:
                    key = f'qdim_{question_dim_col}_{q_opt}'
                    q_dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    # 总体行显示该子群中实际回答本题的权重
                    q_dim_count = self._w_sum(q_dim_mask & sub_valid_mask, weights)
                else:
                    q_dim_count = 0
                total_row[f'{question_dim_title} - {q_opt}'] = q_dim_count
        
        results.append(total_row)
        
        # 各选项行
        for sub_col in sub_cols:
            option_name = self._extract_option_name_from_col(sub_col)
            
            col_values = df[sub_col].astype(str)
            option_mask = df[sub_col].notna() & (~col_values.isin(['', 'nan', 'None', '否', '无']))
            option_count = self._w_sum(option_mask, weights)
            option_pct = option_count / valid_count if valid_count > 0 else 0
            
            option_row = {
                '问题内容': question_title, '问题选项': option_name,
                '整体人群 - 回答人数': option_count, '整体人群 - 百分比': option_pct
            }
            
            # 人口维度
            for dim_name, dim_col in dimension_cols.items():
                if dim_col in sub_cols:
                    continue
                for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                    if dimension_masks:
                        key = f'dim_{dim_name}_{category}'
                        dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    else:
                        dim_mask = df[dim_col] == category
                    # 使用该子群中实际回答该多选题的权重作为分母
                    dim_valid = self._w_sum(dim_mask & sub_valid_mask, weights)
                    dim_option_count = self._w_sum(option_mask & dim_mask, weights)
                    dim_pct = dim_option_count / dim_valid if dim_valid > 0 else 0
                    option_row[f'{dim_name} - {category}'] = dim_pct
            
            # 问题维度
            for dim_info in dim_infos:
                question_dim_col = dim_info['dim_col']
                question_dim_options = dim_info['dim_options']
                question_dim_title = dim_info['question_title']
                
                for q_opt in question_dim_options:
                    if dimension_masks:
                        key = f'qdim_{question_dim_col}_{q_opt}'
                        q_dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    else:
                        q_dim_mask = pd.Series([False] * len(df))
                    # 使用该子群中实际回答该多选题的权重作为分母
                    q_dim_valid = self._w_sum(q_dim_mask & sub_valid_mask, weights)
                    q_dim_option_count = self._w_sum(option_mask & q_dim_mask, weights)
                    q_dim_pct = q_dim_option_count / q_dim_valid if q_dim_valid > 0 else 0
                    option_row[f'{question_dim_title} - {q_opt}'] = q_dim_pct
            
            results.append(option_row)
        
        return results
    
    def calculate_statistics_with_question_dimension(self, df: pd.DataFrame, question_col: str, 
                                                      dimension_cols: Dict[str, str], 
                                                      questions_as_dim_list: List[tuple],
                                                      dimension_masks: Dict[str, pd.Series] = None) -> List[Dict]:
        """计算统计数据，包括将问题作为维度的交叉分析（支持多个问题维度）"""
        results = []
        weights = self._get_weights(df)
        all_values = df[question_col].dropna()
        
        options, is_multiple = self._extract_options(all_values)
        if not options:
            return results
        
        # 检测是否为打分题
        is_numeric_scale = self._is_numeric_scale_question(options)
        
        # 计算有效回答权重（非空值），总体行使用有效回答权重
        valid_count = self._w_sum(df[question_col].notna(), weights)
        
        # 预处理所有问题维度的信息
        dim_infos = []
        for question_dim_col, question_dim_options in questions_as_dim_list:
            is_multi_choice_matrix = question_dim_col.startswith('__MULTI_CHOICE__')
            is_score_matrix = question_dim_col.startswith('__SCORE_MATRIX__')
            question_title = ""
            matrix_cols = []
            q_dim_is_multiple = False
            q_dim_is_score = False
            
            if is_score_matrix:
                parts = question_dim_col.replace('__SCORE_MATRIX__', '').split('|||TITLE|||')
                matrix_cols_str = parts[0]
                if len(parts) > 1:
                    question_title = parts[1]
                matrix_cols = matrix_cols_str.split('|||')
                q_dim_is_score = True
            elif is_multi_choice_matrix:
                parts = question_dim_col.replace('__MULTI_CHOICE__', '').split('|||TITLE|||')
                matrix_cols_str = parts[0]
                if len(parts) > 1:
                    question_title = parts[1]
                matrix_cols = matrix_cols_str.split('|||')
            else:
                q_dim_values = df[question_dim_col].dropna()
                q_dim_is_multiple = self._is_true_multi_choice(q_dim_values)
                q_dim_is_score = all(str(opt).replace('.', '').replace('-', '').isdigit() for opt in question_dim_options if opt)
                question_title = question_dim_col
            
            dim_infos.append({
                'dim_col': question_dim_col,
                'dim_options': question_dim_options,
                'is_matrix': is_multi_choice_matrix,
                'is_score_matrix': is_score_matrix,
                'matrix_cols': matrix_cols,
                'question_title': question_title,
                'is_multiple': q_dim_is_multiple,
                'is_score': q_dim_is_score
            })
        
        # 总体行
        total_row = {
            '问题内容': question_col, '问题选项': '总体',
            '整体人群 - 回答人数': valid_count, '整体人群 - 百分比': 1.0
        }
        # 人口维度 - 总体行显示权重（该分类下回答本题的有效权重）
        for dim_name, dim_col in dimension_cols.items():
            if dim_col == question_col:
                continue
            for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                if dimension_masks:
                    key = f'dim_{dim_name}_{category}'
                    dim_mask = dimension_masks[key]
                    dim_count = self._w_sum(dim_mask & df[question_col].notna(), weights)
                else:
                    dim_mask = df[dim_col] == category
                    dim_count = self._w_sum(dim_mask & df[question_col].notna(), weights)
                total_row[f'{dim_name} - {category}'] = dim_count
        
        # 所有问题维度 - 总体行显示权重
        for dim_info in dim_infos:
            question_dim_col = dim_info['dim_col']
            question_dim_options = dim_info['dim_options']
            question_title = dim_info['question_title']
            is_multi_choice_matrix = dim_info['is_matrix']
            is_score_matrix = dim_info['is_score_matrix']
            matrix_cols = dim_info['matrix_cols']
            q_dim_is_multiple = dim_info['is_multiple']
            q_dim_is_score = dim_info['is_score']
            
            for q_opt in question_dim_options:
                if dimension_masks:
                    key = f'qdim_{question_dim_col}_{q_opt}'
                    q_dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    # 总体行显示该子群中实际回答本题的权重
                    q_dim_count = self._w_sum(q_dim_mask & df[question_col].notna(), weights)
                else:
                    if is_score_matrix:
                        score_mask = pd.Series([False] * len(df))
                        for col in matrix_cols:
                            if col in df.columns:
                                col_mask = df[col].apply(
                                    lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                                )
                                score_mask = score_mask | col_mask
                        # 总体行显示该子群中实际回答本题的权重
                        q_dim_count = self._w_sum(score_mask & df[question_col].notna(), weights)
                    elif is_multi_choice_matrix:
                        opt_col = None
                        for col in matrix_cols:
                            if col.endswith(str(q_opt)) or str(q_opt) in col:
                                opt_col = col
                                break
                        if opt_col and opt_col in df.columns:
                            # 总体行显示该子群中实际回答本题的权重
                            q_dim_count = self._w_sum(df[opt_col].notna() & df[question_col].notna(), weights)
                        else:
                            q_dim_count = 0
                    elif q_dim_is_multiple:
                        q_dim_mask = df[question_dim_col].astype(str).str.contains(re.escape(str(q_opt)), na=False)
                        # 总体行显示该子群中实际回答本题的权重
                        q_dim_count = self._w_sum(q_dim_mask & df[question_col].notna(), weights)
                    elif q_dim_is_score:
                        q_dim_mask = df[question_dim_col].apply(
                            lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                        )
                        # 总体行显示该子群中实际回答本题的权重
                        q_dim_count = self._w_sum(q_dim_mask & df[question_col].notna(), weights)
                    else:
                        q_dim_mask = (df[question_dim_col].astype(str) == str(q_opt))
                        # 总体行显示该子群中实际回答本题的权重
                        q_dim_count = self._w_sum(q_dim_mask & df[question_col].notna(), weights)
                total_row[f'{question_title} - {q_opt}'] = q_dim_count
        results.append(total_row)
        
        # 存储各选项的百分比（用于计算平均分）
        option_percentages = {}
        
        # 选项行
        for option in options:
            if is_numeric_scale:
                option_mask = df[question_col].apply(lambda x: self._extract_numeric_value(x) == option if pd.notna(x) else False)
            elif is_multiple:
                option_mask = df[question_col].astype(str).str.contains(re.escape(str(option)), na=False)
            else:
                option_mask = df[question_col].astype(str) == str(option)
            
            option_count = self._w_sum(option_mask, weights)
            option_pct = option_count / valid_count if valid_count > 0 else 0
            option_percentages[option] = option_pct
            
            option_row = {
                '问题内容': question_col, '问题选项': option,
                '整体人群 - 回答人数': option_count, '整体人群 - 百分比': option_pct
            }
            # 人口维度（使用预计算mask）
            for dim_name, dim_col in dimension_cols.items():
                if dim_col == question_col:
                    continue
                for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                    if dimension_masks:
                        key = f'dim_{dim_name}_{category}'
                        dim_mask = dimension_masks[key]
                    else:
                        dim_mask = df[dim_col] == category
                    dim_valid = self._w_sum(dim_mask & df[question_col].notna(), weights)
                    dim_option_count = self._w_sum(option_mask & dim_mask, weights)
                    dim_pct = dim_option_count / dim_valid if dim_valid > 0 else 0
                    option_row[f'{dim_name} - {category}'] = dim_pct
            
            # 所有问题维度（使用预计算mask）
            for dim_info in dim_infos:
                question_dim_col = dim_info['dim_col']
                question_dim_options = dim_info['dim_options']
                question_title = dim_info['question_title']
                is_multi_choice_matrix = dim_info['is_matrix']
                is_score_matrix = dim_info['is_score_matrix']
                matrix_cols = dim_info['matrix_cols']
                q_dim_is_multiple = dim_info['is_multiple']
                q_dim_is_score = dim_info['is_score']
                
                for q_opt in question_dim_options:
                    if dimension_masks:
                        key = f'qdim_{question_dim_col}_{q_opt}'
                        q_dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    else:
                        if is_score_matrix:
                            q_dim_mask = pd.Series([False] * len(df))
                            for col in matrix_cols:
                                if col in df.columns:
                                    col_mask = df[col].apply(
                                        lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                                    )
                                    q_dim_mask = q_dim_mask | col_mask
                        elif is_multi_choice_matrix:
                            opt_col = None
                            for col in matrix_cols:
                                if col.endswith(str(q_opt)) or str(q_opt) in col:
                                    opt_col = col
                                    break
                            if opt_col and opt_col in df.columns:
                                q_dim_mask = df[opt_col].notna()
                            else:
                                q_dim_mask = pd.Series([False] * len(df))
                        elif q_dim_is_multiple:
                            q_dim_mask = df[question_dim_col].astype(str).str.contains(re.escape(str(q_opt)), na=False)
                        elif q_dim_is_score:
                            q_dim_mask = df[question_dim_col].apply(
                                lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                            )
                        else:
                            q_dim_mask = df[question_dim_col].astype(str) == str(q_opt)
                    
                    q_dim_valid = self._w_sum(q_dim_mask & df[question_col].notna(), weights)
                    q_dim_option_count = self._w_sum(option_mask & q_dim_mask, weights)
                    q_dim_pct = q_dim_option_count / q_dim_valid if q_dim_valid > 0 else 0
                    option_row[f'{question_title} - {q_opt}'] = q_dim_pct
            results.append(option_row)
        
        # 如果是打分题，计算平均分并插入到总体行后面
        if is_numeric_scale:
            avg_score = sum(opt * pct for opt, pct in option_percentages.items())
            avg_row = {
                '问题内容': question_col, '问题选项': '平均分',
                '整体人群 - 回答人数': '', '整体人群 - 百分比': round(avg_score, 2)
            }
            # 计算各人口维度的平均分
            for dim_name, dim_col in dimension_cols.items():
                if dim_col == question_col:
                    continue
                for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                    dim_mask = df[dim_col] == category
                    dim_valid = self._w_sum(dim_mask & df[question_col].notna(), weights)
                    if dim_valid > 0:
                        dim_avg = 0
                        for option in options:
                            option_mask = df[question_col].apply(lambda x: self._extract_numeric_value(x) == option if pd.notna(x) else False)
                            dim_option_count = self._w_sum(option_mask & dim_mask, weights)
                            dim_pct = dim_option_count / dim_valid
                            dim_avg += option * dim_pct
                        avg_row[f'{dim_name} - {category}'] = round(dim_avg, 2)
                    else:
                        avg_row[f'{dim_name} - {category}'] = 0.0
            
            # 计算所有问题维度的平均分
            for dim_info in dim_infos:
                question_dim_col = dim_info['dim_col']
                question_dim_options = dim_info['dim_options']
                question_title = dim_info['question_title']
                is_multi_choice_matrix = dim_info['is_matrix']
                is_score_matrix = dim_info['is_score_matrix']
                matrix_cols = dim_info['matrix_cols']
                q_dim_is_multiple = dim_info['is_multiple']
                q_dim_is_score = dim_info['is_score']
                
                for q_opt in question_dim_options:
                    if dimension_masks:
                        key = f'qdim_{question_dim_col}_{q_opt}'
                        q_dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    else:
                        if is_score_matrix:
                            q_dim_mask = pd.Series([False] * len(df))
                            for col in matrix_cols:
                                if col in df.columns:
                                    col_mask = df[col].apply(
                                        lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                                    )
                                    q_dim_mask = q_dim_mask | col_mask
                        elif is_multi_choice_matrix:
                            opt_col = None
                            for col in matrix_cols:
                                if col.endswith(str(q_opt)) or str(q_opt) in col:
                                    opt_col = col
                                    break
                            if opt_col and opt_col in df.columns:
                                q_dim_mask = df[opt_col].notna()
                            else:
                                q_dim_mask = pd.Series([False] * len(df))
                        elif q_dim_is_multiple:
                            q_dim_mask = df[question_dim_col].astype(str).str.contains(re.escape(str(q_opt)), na=False)
                        elif q_dim_is_score:
                            q_dim_mask = df[question_dim_col].apply(
                                lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                            )
                        else:
                            q_dim_mask = df[question_dim_col].astype(str) == str(q_opt)
                    
                    q_dim_valid = self._w_sum(q_dim_mask & df[question_col].notna(), weights)
                    if q_dim_valid > 0:
                        q_dim_avg = 0
                        for option in options:
                            option_mask = df[question_col].apply(lambda x: self._extract_numeric_value(x) == option if pd.notna(x) else False)
                            q_dim_option_count = self._w_sum(option_mask & q_dim_mask, weights)
                            q_dim_pct = q_dim_option_count / q_dim_valid
                            q_dim_avg += option * q_dim_pct
                        avg_row[f'{question_title} - {q_opt}'] = round(q_dim_avg, 2)
                    else:
                        avg_row[f'{question_title} - {q_opt}'] = 0.0
            # 插入到总体行后面（索引1的位置）
            results.insert(1, avg_row)
        
        return results
    
    def calculate_cross_analysis(self, df: pd.DataFrame, question_cols: List[str]) -> pd.DataFrame:
        if len(question_cols) < 2:
            return pd.DataFrame()
        
        results = []
        weights = self._get_weights(df)
        
        total_pairs = len(question_cols) * (len(question_cols) - 1) // 2
        pair_idx = 0
        
        for i, q1 in enumerate(question_cols):
            for q2 in question_cols[i+1:]:
                pair_idx += 1
                if pair_idx % 5 == 0 or pair_idx == total_pairs:
                    print_progress(pair_idx, total_pairs, prefix='Cross Analysis  ')
                
                q1_values = df[q1].dropna()
                q1_options, q1_is_multiple = self._extract_options(q1_values)
                
                q2_values = df[q2].dropna()
                q2_options, q2_is_multiple = self._extract_options(q2_values)
                
                # 总体行使用有效回答权重（回答主问题的权重）
                q1_valid_count = self._w_sum(df[q1].notna(), weights)
                total_row = {
                    '主问题': q1, '主问题选项': '总体', '交叉问题': q2,
                    '交叉选项': '总体', '回答人数': q1_valid_count, '百分比': 1.0
                }
                results.append(total_row)
                
                for q1_opt in q1_options:
                    if q1_is_multiple:
                        q1_mask = df[q1].astype(str).str.contains(re.escape(str(q1_opt)), na=False)
                    else:
                        q1_mask = df[q1].astype(str) == str(q1_opt)
                    q1_count = self._w_sum(q1_mask, weights)
                    
                    for q2_opt in q2_options:
                        if q2_is_multiple:
                            q2_mask = df[q2].astype(str).str.contains(re.escape(str(q2_opt)), na=False)
                        else:
                            q2_mask = df[q2].astype(str) == str(q2_opt)
                        
                        cross_count = self._w_sum(q1_mask & q2_mask, weights)
                        cross_pct = cross_count / q1_count if q1_count > 0 else 0
                        
                        results.append({
                            '主问题': q1, '主问题选项': q1_opt, '交叉问题': q2,
                            '交叉选项': q2_opt, '回答人数': cross_count, '百分比': cross_pct
                        })
        return pd.DataFrame(results)
    
    def _get_demographic_distribution_rows(self, df: pd.DataFrame, dimension_cols: Dict[str, str], 
                                            questions_as_dim_list: List[tuple] = None) -> List[Dict]:
        """生成人口学维度的简单频数分布行，追加在统计结果末尾。

        遍历所有人口学维度列，为每个维度生成：
        - 总体行（总回答人数，交叉维度显示人数）
        - 各分类行（人数、百分比以及各交叉维度分类中的占比）
        """
        results = []
        weights = self._get_weights(df)

        def _fill_cross_pct(row: Dict, source_mask: pd.Series, row_col: str) -> None:
            """为当前分类行填充各交叉维度分类中的占比
            分母 = cross_mask中实际回答了当前行变量（row_col）题的人数"""
            for cross_dim, cross_col in dimension_cols.items():
                if cross_col not in df.columns:
                    continue
                for cross_cat in self.DIMENSION_CATEGORIES.get(cross_dim, []):
                    cross_mask = self._create_dimension_mask(df, cross_col, cross_cat, cross_dim)
                    # 分母：cross_mask中实际回答了当前行变量题的权重
                    cross_total = self._w_sum(cross_mask & df[row_col].notna(), weights)
                    cross_count = self._w_sum(source_mask & cross_mask, weights)
                    cross_pct = cross_count / cross_total if cross_total > 0 else 0
                    row[f'{cross_dim} - {cross_cat}'] = cross_pct
            
            # 填充问题维度交叉（分母 = 同时有当前行变量数据的问题选项权重）
            if questions_as_dim_list:
                for dim_col, dim_options in questions_as_dim_list:
                    if dim_col.startswith('__MULTI_CHOICE__'):
                        parts = dim_col.replace('__MULTI_CHOICE__', '').split('|||TITLE|||')
                        matrix_cols_str = parts[0]
                        matrix_cols = matrix_cols_str.split('|||')
                        if len(parts) > 1:
                            question_title = parts[1]
                        else:
                            first_col = matrix_cols[0]
                            question_title = first_col.split(':')[0] if ':' in first_col else first_col
                        for q_opt in dim_options:
                            opt_col = None
                            for col in matrix_cols:
                                if col.endswith(str(q_opt)) or str(q_opt) in col:
                                    opt_col = col
                                    break
                            if opt_col and opt_col in df.columns:
                                q_dim_mask = df[opt_col].notna()
                                q_dim_count = self._w_sum(source_mask & q_dim_mask, weights)
                                q_dim_total = self._w_sum(q_dim_mask & df[row_col].notna(), weights)
                                q_dim_pct = q_dim_count / q_dim_total if q_dim_total > 0 else 0
                                row[f'{question_title} - {q_opt}'] = q_dim_pct
                    elif dim_col.startswith('__SCORE_MATRIX__'):
                        parts = dim_col.replace('__SCORE_MATRIX__', '').split('|||TITLE|||')
                        matrix_cols_str = parts[0]
                        matrix_cols = matrix_cols_str.split('|||')
                        if len(parts) > 1:
                            question_title = parts[1]
                        else:
                            first_col = matrix_cols[0]
                            question_title = first_col.split(':')[0] if ':' in first_col else first_col
                        for q_opt in dim_options:
                            q_dim_mask = pd.Series([False] * len(df))
                            for col in matrix_cols:
                                if col in df.columns:
                                    col_mask = df[col].apply(
                                        lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                                    )
                                    q_dim_mask = q_dim_mask | col_mask
                            q_dim_count = self._w_sum(source_mask & q_dim_mask, weights)
                            q_dim_total = self._w_sum(q_dim_mask & df[row_col].notna(), weights)
                            q_dim_pct = q_dim_count / q_dim_total if q_dim_total > 0 else 0
                            row[f'{question_title} - {q_opt}'] = q_dim_pct
                    else:
                        question_title = dim_col
                        q_dim_values = df[dim_col].dropna()
                        q_dim_is_multiple = self._is_true_multi_choice(q_dim_values)
                        q_dim_is_score = all(str(opt).replace('.', '').replace('-', '').isdigit() for opt in dim_options if opt)
                        for q_opt in dim_options:
                            if q_dim_is_multiple:
                                q_dim_mask = df[dim_col].astype(str).str.contains(re.escape(str(q_opt)), na=False)
                            elif q_dim_is_score:
                                q_dim_mask = df[dim_col].apply(
                                    lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                                )
                            else:
                                q_dim_mask = df[dim_col].astype(str) == str(q_opt)
                            q_dim_count = self._w_sum(source_mask & q_dim_mask, weights)
                            q_dim_total = self._w_sum(q_dim_mask & df[row_col].notna(), weights)
                            q_dim_pct = q_dim_count / q_dim_total if q_dim_total > 0 else 0
                            row[f'{question_title} - {q_opt}'] = q_dim_pct

        def _fill_question_dim_total_counts(row: Dict, row_col: str) -> None:
            """为总体行填充各问题维度交叉分类的总权重（只统计同时有当前行变量数据的人）"""
            if not questions_as_dim_list:
                return
            row_valid = df[row_col].notna()
            for dim_col, dim_options in questions_as_dim_list:
                if dim_col.startswith('__MULTI_CHOICE__'):
                    parts = dim_col.replace('__MULTI_CHOICE__', '').split('|||TITLE|||')
                    matrix_cols_str = parts[0]
                    matrix_cols = matrix_cols_str.split('|||')
                    if len(parts) > 1:
                        question_title = parts[1]
                    else:
                        first_col = matrix_cols[0]
                        question_title = first_col.split(':')[0] if ':' in first_col else first_col
                    for q_opt in dim_options:
                        opt_col = None
                        for col in matrix_cols:
                            if col.endswith(str(q_opt)) or str(q_opt) in col:
                                opt_col = col
                                break
                        if opt_col and opt_col in df.columns:
                            row[f'{question_title} - {q_opt}'] = self._w_sum(df[opt_col].notna() & row_valid, weights)
                        else:
                            row[f'{question_title} - {q_opt}'] = 0
                elif dim_col.startswith('__SCORE_MATRIX__'):
                    parts = dim_col.replace('__SCORE_MATRIX__', '').split('|||TITLE|||')
                    matrix_cols_str = parts[0]
                    matrix_cols = matrix_cols_str.split('|||')
                    if len(parts) > 1:
                        question_title = parts[1]
                    else:
                        first_col = matrix_cols[0]
                        question_title = first_col.split(':')[0] if ':' in first_col else first_col
                    for q_opt in dim_options:
                        q_dim_total = 0.0
                        for col in matrix_cols:
                            if col in df.columns:
                                q_dim_total += self._w_sum(df[col].apply(
                                    lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                                ) & row_valid, weights)
                        row[f'{question_title} - {q_opt}'] = q_dim_total
                else:
                    question_title = dim_col
                    q_dim_values = df[dim_col].dropna()
                    q_dim_is_multiple = self._is_true_multi_choice(q_dim_values)
                    q_dim_is_score = all(str(opt).replace('.', '').replace('-', '').isdigit() for opt in dim_options if opt)
                    for q_opt in dim_options:
                        if q_dim_is_multiple:
                            q_dim_total = self._w_sum(df[dim_col].astype(str).str.contains(re.escape(str(q_opt)), na=False) & row_valid, weights)
                        elif q_dim_is_score:
                            q_dim_total = self._w_sum(df[dim_col].apply(
                                lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                            ) & row_valid, weights)
                        else:
                            q_dim_total = self._w_sum((df[dim_col].astype(str) == str(q_opt)) & row_valid, weights)
                        row[f'{question_title} - {q_opt}'] = q_dim_total

        # 人口学维度显示顺序（包含UA解析维度）
        demo_order = ['性别', '年龄分组', '学历', '职业', '婚姻状况', '收入', '城市等级', '操作系统', '设备型号']

        # 构建人口学维度显示名：直接还原为原始列名（如 "49.城市维度"、"46.城市级别"）
        def _build_demo_display(dim_name: str, col_name: str) -> str:
            return col_name

        # 额外的人口学列（不在维度映射中，但存在于数据中）
        extra_demos = []
        for extra_col in ['行业']:
            if extra_col in df.columns and extra_col not in [v for v in dimension_cols.values()]:
                extra_demos.append(extra_col)

        for dim_display in demo_order:
            if dim_display in dimension_cols:
                # 标准维度：使用dimension_cols映射的列名
                col_name = dimension_cols[dim_display]
                if col_name not in df.columns:
                    continue

                # 构建带题号的显示名（如 "46.城市等级"）
                demo_label = _build_demo_display(dim_display, col_name)

                values = df[col_name].dropna()
                valid_total = self._w_sum(df[col_name].notna(), weights)

                # 总体行（包含交叉维度总体人数，与问题统计的总体行格式一致）
                total_row = {
                    '问题内容': demo_label,
                    '问题选项': '总体',
                    '整体人群 - 回答人数': valid_total,
                    '整体人群 - 百分比': 1.0
                }
                # 填充交叉维度总人数（只统计同时有当前行变量数据的人）
                for cross_dim, cross_col in dimension_cols.items():
                    if cross_col not in df.columns:
                        continue
                    if cross_col == col_name:
                        continue
                    for category in self.DIMENSION_CATEGORIES.get(cross_dim, []):
                        cat_mask = self._create_dimension_mask(df, cross_col, category, cross_dim)
                        total_row[f'{cross_dim} - {category}'] = self._w_sum(cat_mask & df[col_name].notna(), weights)
                # 填充问题维度交叉的总人数
                _fill_question_dim_total_counts(total_row, col_name)
                results.append(total_row)

                # 获取该维度的标准分类（确保顺序）
                categories = self.DIMENSION_CATEGORIES.get(dim_display, [])
                if categories:
                    for category in categories:
                        cat_mask = self._create_dimension_mask(df, col_name, category, dim_display)
                        cat_count = self._w_sum(cat_mask, weights)
                        cat_pct = cat_count / valid_total if valid_total > 0 else 0
                        cat_row = {
                            '问题内容': demo_label,
                            '问题选项': self._level_display(dim_display, category),
                            '整体人群 - 回答人数': cat_count,
                            '整体人群 - 百分比': cat_pct
                        }
                        _fill_cross_pct(cat_row, cat_mask, col_name)
                        results.append(cat_row)
                else:
                    # 没有标准分类，从数据中获取unique值
                    for val in values.unique():
                        val_str = str(val)
                        val_mask = df[col_name] == val
                        val_count = self._w_sum(val_mask, weights)
                        val_pct = val_count / valid_total if valid_total > 0 else 0
                        val_row = {
                            '问题内容': demo_label,
                            '问题选项': val_str,
                            '整体人群 - 回答人数': val_count,
                            '整体人群 - 百分比': val_pct
                        }
                        _fill_cross_pct(val_row, val_mask, col_name)
                        results.append(val_row)

        # 额外的非标准维度列
        for extra_col in extra_demos:
            values = df[extra_col].dropna()
            valid_total = self._w_sum(df[extra_col].notna(), weights)

            total_row = {
                '问题内容': extra_col,
                '问题选项': '总体',
                '整体人群 - 回答人数': valid_total,
                '整体人群 - 百分比': 1.0
            }
            for cross_dim, cross_col in dimension_cols.items():
                if cross_col not in df.columns:
                    continue
                for cross_cat in self.DIMENSION_CATEGORIES.get(cross_dim, []):
                    cat_mask = self._create_dimension_mask(df, cross_col, cross_cat, cross_dim)
                    total_row[f'{cross_dim} - {cross_cat}'] = self._w_sum(cat_mask & df[extra_col].notna(), weights)
            # 填充问题维度交叉的总人数
            _fill_question_dim_total_counts(total_row, extra_col)
            results.append(total_row)

            for val in values.unique():
                val_str = str(val)
                val_mask = df[extra_col] == val
                val_count = self._w_sum(val_mask, weights)
                val_pct = val_count / valid_total if valid_total > 0 else 0
                val_row = {
                    '问题内容': extra_col,
                    '问题选项': val_str,
                    '整体人群 - 回答人数': val_count,
                    '整体人群 - 百分比': val_pct
                }
                _fill_cross_pct(val_row, val_mask, extra_col)
                results.append(val_row)

        return results
    
    def save_with_formatting(self, df: pd.DataFrame, dimension_cols: Dict[str, str], cross_df: pd.DataFrame = None, questions_as_dim_list: List[tuple] = None, raw_df: pd.DataFrame = None):
        import sys
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
        
        def print_progress(current, total, prefix='', length=40):
            """Print progress bar"""
            percent = current / total if total > 0 else 0
            percent_int = int(percent * 100)
            
            filled = int(length * percent)
            empty = length - filled
            bar = '#' * filled + '-' * empty
            
            sys.stdout.write(f'\r  {prefix} |{bar}| {percent_int}%')
            sys.stdout.flush()
            if current >= total:
                sys.stdout.write('\n')
                sys.stdout.flush()
        
        wb = Workbook()
        ws = wb.active
        ws.title = "数据统计"
        
        # 获取当前时间
        current_time = datetime.now().strftime("%Y年%m月%d日 %H:%M")
        
        # 准备表头数据（与run_merged_data.py格式一致）
        header_row1 = [f'生成时间：{current_time}', '', '整体人群', '']
        header_row2 = ['问题内容', '问题选项', '回答人数', '百分比']
        
        # 先添加问题维度表头
        if questions_as_dim_list:
            for dim_col, dim_options in questions_as_dim_list:
                # 获取题目标题
                if dim_col.startswith('__MULTI_CHOICE__'):
                    parts = dim_col.split('|||TITLE|||')
                    if len(parts) > 1:
                        dim_title = parts[1]  # 使用保存的题目标题
                    else:
                        # 旧格式兼容
                        matrix_cols = dim_col.replace('__MULTI_CHOICE__', '').split('|||')
                        first_col = matrix_cols[0]
                        dim_title = first_col.split(':')[0] if ':' in first_col else first_col
                else:
                    dim_title = dim_col
                
                # 添加这个维度的表头
                header_row1.extend([dim_title] + [''] * (len(dim_options) - 1))
                header_row2.extend([self._strip_letter_prefix_from_option(opt) for opt in dim_options])
        
        # 人口学维度按题号排序（有题号按题号升序，无题号保持原顺序）
        demo_order = ['职业', '收入', '性别', '年龄分组', '学历', '城市等级', '婚姻状况', '操作系统', '设备型号']
        def _demo_sort_key(dim_name: str):
            col_name = dimension_cols.get(dim_name, '')
            num = extract_question_number(col_name)
            if num is not None:
                return (0, num)
            return (1, demo_order.index(dim_name))
        sorted_demo_dims = sorted([d for d in demo_order if d in dimension_cols], key=_demo_sort_key)
        
        # 后添加人口学维度表头（使用原始列名，还原题号，按题号排序）
        for dim_name in sorted_demo_dims:
            categories = self.DIMENSION_CATEGORIES.get(dim_name, [])
            header_row1.extend([dimension_cols[dim_name]] + [''] * (len(categories) - 1))
            header_row2.extend([self._level_display(dim_name, c) for c in categories])
        
        ws.append(header_row1)
        ws.append(header_row2)
        
        # 合并第一行的单元格
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=2)
        ws.merge_cells(start_row=1, start_column=3, end_row=1, end_column=4)
        
        col_idx = 5
        
        # 先合并问题维度单元格
        if questions_as_dim_list:
            for dim_col, dim_options in questions_as_dim_list:
                if len(dim_options) > 1:
                    ws.merge_cells(start_row=1, start_column=col_idx, end_row=1, end_column=col_idx + len(dim_options) - 1)
                    col_idx += len(dim_options)
                elif len(dim_options) == 1:
                    col_idx += 1
        
        # 后合并人口学维度单元格（使用原始列名，按题号排序）
        for dim_name in sorted_demo_dims:
            categories = self.DIMENSION_CATEGORIES.get(dim_name, [])
            if categories and len(categories) > 0:
                ws.merge_cells(start_row=1, start_column=col_idx, end_row=1, end_column=col_idx + len(categories) - 1)
                col_idx += len(categories)
        
        total_rows = len(df)
        for idx, (_, row) in enumerate(df.iterrows()):
            # 显示进度
            if idx % 20 == 0 or idx == total_rows - 1:
                print_progress(idx + 1, total_rows, '写入数据行  ')
            
            # 处理百分比
            pct_value = row['整体人群 - 百分比']
            
            data_row = [row['问题内容'], self._strip_letter_prefix_from_option(row['问题选项']), row['整体人群 - 回答人数'], pct_value]
            
            # 先添加问题维度数据
            if questions_as_dim_list:
                for dim_col, dim_options in questions_as_dim_list:
                    # 获取题目标题
                    if dim_col.startswith('__MULTI_CHOICE__'):
                        parts = dim_col.split('|||TITLE|||')
                        if len(parts) > 1:
                            dim_title = parts[1]
                        else:
                            matrix_cols = dim_col.replace('__MULTI_CHOICE__', '').split('|||')
                            first_col = matrix_cols[0]
                            dim_title = first_col.split(':')[0] if ':' in first_col else first_col
                    else:
                        dim_title = dim_col
                    
                    for q_opt in dim_options:
                        # 尝试两种格式的列名
                        col_name1 = f'{dim_title} - {q_opt}'
                        col_name2 = f'题目维度 - {q_opt}'
                        data_row.append(row.get(col_name1, row.get(col_name2, 0)))
            
            # 后添加人口学维度数据（按题号排序）
            for dim_name in sorted_demo_dims:
                for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                    data_row.append(row.get(f'{dim_name} - {category}', 0))
            
            ws.append(data_row)
        
        header_fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
        header_font = Font(bold=True)
        
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='top', wrap_text=True)
        for cell in ws[2]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='left', vertical='top')
        
        # 找出平均分行的行号（Excel行号，从3开始）
        avg_rows = set()
        for idx, row_data in df.iterrows():
            if row_data['问题选项'] == '平均分':
                avg_rows.add(idx + 3)  # DataFrame索引+3=Excel行号
        
        total_format_rows = ws.max_row - 2
        for row_idx, row in enumerate(ws.iter_rows(min_row=3, max_row=ws.max_row)):
            # 显示进度
            if row_idx % 20 == 0 or row_idx == total_format_rows - 1:
                print_progress(row_idx + 1, total_format_rows, '格式化单元格')
            
            row[0].alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)
            row[1].alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)
            excel_row_num = row[0].row
            is_avg_row = excel_row_num in avg_rows
            
            for cell in row[2:]:
                cell.alignment = Alignment(horizontal='center', vertical='top')
                if isinstance(cell.value, (int, float)):
                    if is_avg_row:
                        # 平均分行：显示两位小数
                        cell.number_format = '0.00'
                    elif cell.column == 3:
                        cell.number_format = '0'
                    elif cell.column > 3:
                        cell.number_format = '0' if cell.value > 1 else '0.00%'
        
        ws.column_dimensions[get_column_letter(1)].width = 60
        ws.column_dimensions[get_column_letter(2)].width = 40
        ws.column_dimensions[get_column_letter(3)].width = 12
        ws.column_dimensions[get_column_letter(4)].width = 12
        for col_idx in range(5, ws.max_column + 1):
            ws.column_dimensions[get_column_letter(col_idx)].width = 10
        
        for row_idx in range(1, ws.max_row + 1):
            ws.row_dimensions[row_idx].height = 16
        
        ws.freeze_panes = 'C3'
        
        print(f"  正在合并单元格...")
        self._merge_question_cells(ws, df)
        
        print(f"  正在添加百分比数据条...")
        try:
            self._apply_percentage_databars(ws, df)
        except Exception as e:
            print(f"  ⚠️ 数据条添加失败（不影响数据）: {e}")
        
        if cross_df is not None and len(cross_df) > 0:
            print(f"  正在创建交叉分析Sheet...")
            self._create_cross_analysis_sheet(wb, cross_df)
        
        print(f"  正在创建封面页...")
        try:
            self._create_cover_sheet(wb, df, dimension_cols, raw_df)
            print(f"  封面页创建完成")
        except Exception as e:
            import traceback
            print(f"  ⚠️ 封面页创建失败（不影响数据）: {e}")
            print(f"  详细错误: {traceback.format_exc()}")
        
        # 添加原始数据sheet
        if raw_df is not None:
            print(f"  正在添加原始数据Sheet...")
            try:
                self._create_raw_data_sheet(wb, raw_df)
            except Exception as e:
                print(f"  ⚠️ 原始数据添加失败（不影响数据）: {e}")
        
        print(f"  正在保存文件...")
        self.target_file.parent.mkdir(parents=True, exist_ok=True)
        wb.save(self.target_file)
        
        print(f"  文件保存成功: {self.target_file}")
    
    def _merge_question_cells(self, ws, df: pd.DataFrame):
        from openpyxl.styles import Alignment
        start_row, max_row = 3, ws.max_row
        if max_row < start_row:
            return
        current_question = ws.cell(row=start_row, column=1).value
        merge_start, merge_count = start_row, 0
        
        for row_idx in range(start_row, max_row + 2):
            cell_value = ws.cell(row=row_idx, column=1).value if row_idx <= max_row else None
            if cell_value == current_question and row_idx <= max_row:
                continue
            merge_end = row_idx - 1
            if merge_end > merge_start:
                ws.merge_cells(start_row=merge_start, start_column=1, end_row=merge_end, end_column=1)
                ws.cell(row=merge_start, column=1).alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
                merge_count += 1
            if row_idx <= max_row:
                current_question, merge_start = cell_value, row_idx
        print(f"  已合并第一列相同题目的单元格，共合并 {merge_count} 组")
    
    def _apply_percentage_databars(self, ws, df: pd.DataFrame):
        from openpyxl.formatting.rule import DataBarRule
        from openpyxl.utils import get_column_letter
        
        # 排除总体行和平均分行
        excluded_rows = {idx + 3 for idx, row in df.iterrows() if row['问题选项'] in ['总体', '平均分']}
        max_col, max_row = ws.max_column, ws.max_row
        
        for col_idx in range(4, max_col + 1):
            col_letter = get_column_letter(col_idx)
            valid_rows = [r for r in range(3, max_row + 1) 
                         if r not in excluded_rows and isinstance(ws.cell(row=r, column=col_idx).value, (int, float)) 
                         and 0 <= ws.cell(row=r, column=col_idx).value <= 1]
            
            if valid_rows:
                ranges, start_row, end_row = [], valid_rows[0], valid_rows[0]
                for row in valid_rows[1:]:
                    if row == end_row + 1:
                        end_row = row
                    else:
                        ranges.append((start_row, end_row))
                        start_row = end_row = row
                ranges.append((start_row, end_row))
                
                for start, end in ranges:
                    ws.conditional_formatting.add(f'{col_letter}{start}:{col_letter}{end}', DataBarRule(
                        start_type='num', start_value=0, end_type='num', end_value=1,
                        color='559FDA', showValue=True, minLength=None, maxLength=None
                    ))
        print(f"  已为百分比单元格添加数据条，排除了 {len(excluded_rows)} 个总体/平均分行")
    
    def _create_cross_analysis_sheet(self, wb, cross_df: pd.DataFrame):
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.formatting.rule import DataBarRule
        
        ws = wb.create_sheet("问题交叉分析")
        headers = ['主问题', '主问题选项', '交叉问题', '交叉选项', '回答人数', '百分比']
        ws.append(headers)
        
        for _, row in cross_df.iterrows():
            ws.append([
                row['主问题'],
                self._strip_letter_prefix_from_option(row['主问题选项']),
                row['交叉问题'],
                self._strip_letter_prefix_from_option(row['交叉选项']),
                row['回答人数'],
                row['百分比']
            ])
        
        header_fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='center', vertical='center')
        
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for i, cell in enumerate(row):
                cell.alignment = Alignment(horizontal='left' if i < 4 else 'center', vertical='center', wrap_text=i < 4)
                if i == 4:
                    cell.number_format = '0'
                elif i == 5:
                    cell.number_format = '0.00%'
        
        for col, width in [('A', 50), ('B', 30), ('C', 50), ('D', 30), ('E', 12), ('F', 12)]:
            ws.column_dimensions[col].width = width
        for row_idx in range(1, ws.max_row + 1):
            ws.row_dimensions[row_idx].height = 16
        ws.freeze_panes = 'A2'
        
        # 合并主问题列
        self._merge_cross_cells(ws)
        
        # 数据条
        excluded = {idx + 2 for idx, row in cross_df.iterrows() if row['主问题选项'] == '总体'}
        valid = [r for r in range(2, ws.max_row + 1) if r not in excluded 
                and isinstance(ws.cell(row=r, column=6).value, (int, float)) and 0 <= ws.cell(row=r, column=6).value <= 1]
        if valid:
            ranges, start, end = [], valid[0], valid[0]
            for row in valid[1:]:
                if row == end + 1:
                    end = row
                else:
                    ranges.append((start, end))
                    start = end = row
            ranges.append((start, end))
            for s, e in ranges:
                ws.conditional_formatting.add(f'F{s}:F{e}', DataBarRule(
                    start_type='num', start_value=0, end_type='num', end_value=1,
                    color='559FDA', showValue=True, minLength=None, maxLength=None
                ))
        print(f"  已创建问题交叉分析sheet，共 {len(cross_df)} 行")
    
    def _merge_cross_cells(self, ws):
        from openpyxl.styles import Alignment
        if ws.max_row < 3:
            return
        current, merge_start = ws.cell(row=2, column=1).value, 2
        for row_idx in range(2, ws.max_row + 2):
            cell_value = ws.cell(row=row_idx, column=1).value if row_idx <= ws.max_row else None
            if cell_value == current and row_idx <= ws.max_row:
                continue
            if row_idx - 1 > merge_start:
                ws.merge_cells(start_row=merge_start, start_column=1, end_row=row_idx - 1, end_column=1)
                ws.cell(row=merge_start, column=1).alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
            if row_idx <= ws.max_row:
                current, merge_start = cell_value, row_idx
    
    def _create_cover_sheet(self, wb, df: pd.DataFrame, dimension_cols: Dict[str, str], raw_df: pd.DataFrame = None):
        """创建封面页（中性样式：浅灰底、深色标签。标题、机构名、logo 均由使用者提供，不传 logo 则不放图片）"""
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
        
        cover_ws = wb.create_sheet("封面", 0)
        
        # 中性色系
        BG_GRAY = "D9D9D9"          # 页面浅灰背景
        LABEL_BLACK = "1A1A1A"      # 左侧深色标签条
        TABLE_GRAY = "666666"       # 表格深色表头
        WHITE = "FFFFFF"
        BLACK_TEXT = "000000"
        
        # 字体不指定字体名，使用 Excel 默认字体
        title_font = Font(size=18, bold=True, color=BLACK_TEXT)
        subtitle_font = Font(size=12, color=BLACK_TEXT)
        label_font = Font(size=11, bold=True, color=WHITE)
        content_font = Font(size=11, color=BLACK_TEXT)
        table_header_font = Font(size=11, bold=True, color=WHITE)
        table_font = Font(size=11, color=BLACK_TEXT)
        
        gray_fill = PatternFill(start_color=BG_GRAY, end_color=BG_GRAY, fill_type="solid")
        label_fill = PatternFill(start_color=LABEL_BLACK, end_color=LABEL_BLACK, fill_type="solid")
        table_header_fill = PatternFill(start_color=TABLE_GRAY, end_color=TABLE_GRAY, fill_type="solid")
        
        center_align = Alignment(horizontal='center', vertical='center', wrap_text=True)
        left_align = Alignment(horizontal='left', vertical='center', wrap_text=True)

        # 隐藏网格线
        cover_ws.sheet_view.showGridLines = False
        
        # 列宽：A/G为两侧灰色留边（约75像素≈10字符宽），B为标签列，C/D/E为内容区，F为右侧窄间隔
        col_widths = [('A', 10), ('B', 18), ('C', 10), ('D', 12), ('E', 45), ('F', 3), ('G', 10)]
        for col, w in col_widths:
            cover_ws.column_dimensions[col].width = w
        
        # 整体灰底：覆盖 A1:G50（确保表格区域也能覆盖）
        for r in range(1, 51):
            for c in range(1, 8):
                cell = cover_ws.cell(row=r, column=c)
                cell.fill = gray_fill
        
        # 可选 logo：只有使用者传入图片路径时才插入（需要 Pillow）
        has_logo = False
        if self.logo_path is not None:
            if self.logo_path.exists():
                try:
                    from openpyxl.drawing.image import Image as OpenpyxlImage
                    logo = OpenpyxlImage(str(self.logo_path))
                    target_h = 40
                    if logo.height:
                        logo.width = int(logo.width * target_h / logo.height)
                        logo.height = target_h
                    cover_ws.add_image(logo, 'B1')
                    has_logo = True
                    print(f"  封面 logo 已添加: {self.logo_path}")
                except ImportError:
                    print(f"  警告：未安装 Pillow，无法插入 logo，封面不放图片")
                except Exception as e:
                    print(f"  警告：logo 插入失败，封面不放图片: {e}")
            else:
                print(f"  警告：logo 文件不存在 {self.logo_path}，封面不放图片")
        
        # 行高设置
        cover_ws.row_dimensions[1].height = 36 if has_logo else 18
        cover_ws.row_dimensions[2].height = 34
        cover_ws.row_dimensions[3].height = 22
        cover_ws.row_dimensions[4].height = 15
        for r in [5, 6, 7, 8]:
            cover_ws.row_dimensions[r].height = 32
        cover_ws.row_dimensions[9].height = 55
        cover_ws.row_dimensions[12].height = 15
        cover_ws.row_dimensions[13].height = 28
        
        # 标题（调研名称）与副标题（机构名，未提供时写「问卷统计结果」）
        cover_ws['B2'] = self.survey_name
        cover_ws.merge_cells('B2:E2')
        cover_ws['B2'].font = title_font
        cover_ws['B2'].alignment = left_align
        cover_ws['B3'] = self.org_name or "问卷统计结果"
        cover_ws.merge_cells('B3:E3')
        cover_ws['B3'].font = subtitle_font
        cover_ws['B3'].alignment = left_align
        
        # 获取有效样本数
        try:
            total_row = df[df['问题选项'] == '总体']
            if len(total_row) > 0:
                total_samples = int(round(float(total_row['整体人群 - 回答人数'].iloc[0])))
            else:
                fallback_df = raw_df if raw_df is not None else None
                if fallback_df is None:
                    try:
                        fallback_df = pd.read_excel(self.source_file)
                    except:
                        fallback_df = None
                total_samples = len(fallback_df) if fallback_df is not None else 0
        except Exception as e:
            print(f"获取样本数失败: {e}")
            total_samples = len(raw_df) if raw_df is not None else 0
        
        # 左侧深色标签区 + 右侧内容区（B5:E9）
        info_items = [
            (5, "调研名称", self.survey_name),
            (6, "投放设计", self.sample_desc),
            (7, "回收时间", self.collect_date),
            (8, "有效样本数", total_samples),
        ]
        
        for row, label, value in info_items:
            # 标签
            cover_ws[f'B{row}'] = label
            cover_ws.merge_cells(f'B{row}:C{row}')
            label_cell = cover_ws[f'B{row}']
            label_cell.font = label_font
            label_cell.fill = label_fill
            label_cell.alignment = center_align

            # 内容
            cover_ws[f'D{row}'] = value
            cover_ws.merge_cells(f'D{row}:E{row}')
            content_cell = cover_ws[f'D{row}']
            content_cell.font = content_font
            content_cell.fill = gray_fill
            content_cell.alignment = center_align
        
        # 样本代表性（跨行，高度更大）
        row = 9
        cover_ws[f'B{row}'] = "样本说明"
        cover_ws.merge_cells(f'B{row}:C{row}')
        label_cell = cover_ws[f'B{row}']
        label_cell.font = label_font
        label_cell.fill = label_fill
        label_cell.alignment = center_align

        cover_ws[f'D{row}'] = f"本次调研有效样本为{total_samples}个。样本是否具有代表性，请结合抽样方式和加权情况判断。"
        cover_ws.merge_cells(f'D{row}:E{row}')
        content_cell = cover_ws[f'D{row}']
        content_cell.font = content_font
        content_cell.fill = gray_fill
        content_cell.alignment = left_align
        
        # 样本分布情况表格
        row = 13
        cover_ws[f'B{row}'] = "样本分布情况"
        cover_ws.merge_cells(f'B{row}:C{row}')
        cover_ws[f'B{row}'].font = table_header_font
        cover_ws[f'B{row}'].fill = table_header_fill
        cover_ws[f'B{row}'].alignment = center_align

        cover_ws[f'D{row}'] = "占比"
        cover_ws.merge_cells(f'D{row}:E{row}')
        cover_ws[f'D{row}'].font = table_header_font
        cover_ws[f'D{row}'].fill = table_header_fill
        cover_ws[f'D{row}'].alignment = center_align

        # 添加维度分布数据
        row = 14
        if raw_df is None:
            try:
                raw_df = pd.read_excel(self.source_file)
                print(f"  封面页：从源文件读取原始数据，{len(raw_df)} 行")
            except Exception as e:
                print(f"  封面页：无法读取源文件: {e}")
                raw_df = None
        else:
            print(f"  封面页：使用分析原始数据，{len(raw_df)} 行（加权={self.use_weight}）")
        if raw_df is not None:
            # 档位识别时做过的取值合并（同名合并、合并为「其他」）同样用于封面
            raw_df = self.apply_level_merges(raw_df, dimension_cols)

        for dim_name in ['性别', '年龄分组', '学历', '城市等级']:
            if dim_name in dimension_cols:
                dim_col = dimension_cols[dim_name]
                print(f"    计算 {dim_name} 分布（列名={dim_col}）...")
                
                # 维度名称行（灰色背景，加粗）
                row += 1
                cover_ws[f'B{row}'] = dim_name  # 封面不显示题号，只显示维度名
                cover_ws.merge_cells(f'B{row}:E{row}')
                dim_cell = cover_ws[f'B{row}']
                dim_cell.font = Font(size=11, bold=True, color=BLACK_TEXT)
                dim_cell.fill = PatternFill(start_color="C0C0C0", end_color="C0C0C0", fill_type="solid")
                dim_cell.alignment = left_align
                row += 1
                
                try:
                    if raw_df is None or dim_col not in raw_df.columns:
                        print(f"      警告: 无法计算 {dim_name} 分布，跳过")
                        row += 1
                        continue
                    
                    raw_weights = self._get_weights(raw_df)
                    categories = self.DIMENSION_CATEGORIES.get(dim_name, [])
                    total_valid = self._w_sum(raw_df[dim_col].notna(), raw_weights)
                    if total_valid == 0:
                        total_valid = len(raw_df)
                    
                    for category in categories:
                        mask = self._create_dimension_mask(raw_df, dim_col, category, dim_name)
                        count = self._w_sum(mask, raw_weights)
                        percent = count / total_valid if total_valid > 0 else 0
                        
                        cover_ws[f'B{row}'] = self._level_display(dim_name, category)
                        cover_ws.merge_cells(f'B{row}:C{row}')
                        cover_ws[f'B{row}'].font = table_font
                        cover_ws[f'B{row}'].fill = gray_fill
                        cover_ws[f'B{row}'].alignment = left_align

                        cover_ws[f'D{row}'] = percent
                        cover_ws.merge_cells(f'D{row}:E{row}')
                        cover_ws[f'D{row}'].font = table_font
                        cover_ws[f'D{row}'].fill = gray_fill
                        cover_ws[f'D{row}'].number_format = '0.00%'
                        cover_ws[f'D{row}'].alignment = center_align

                        row += 1
                    print(f"      完成: {dim_name}（{len(categories)} 个分类）")
                except Exception as e:
                    import traceback as _tb
                    print(f"      计算 {dim_name} 分布失败: {e}")
                    print(f"      详细: {_tb.format_exc()}")
                
                row += 1
            else:
                print(f"    跳过 {dim_name}: 未在维度列中找到")
        
        print(f"  封面页创建完成")

    def _create_raw_data_sheet(self, wb, raw_df: pd.DataFrame):
        """创建原始数据sheet"""
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
        
        # 删除不需要的列
        cols_to_drop = ['开始答题时间', '结束答题时间', '答题时长', '他理位置国家和地区', 
                        '地理位置省', '地理位置市', 'Unnamed: 186', 'openid']
        for col in cols_to_drop:
            if col in raw_df.columns:
                raw_df = raw_df.drop(columns=[col])
        
        ws = wb.create_sheet("原始数据")
        
        # 写入表头
        headers = list(raw_df.columns)
        ws.append(headers)
        
        # 写入数据
        for _, row in raw_df.iterrows():
            ws.append(list(row.values))
        
        # 设置表头格式
        header_fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
        header_font = Font(bold=True)
        
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='left', vertical='top')
        
        # 设置数据格式 - 全部顶端对齐+左对齐
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for cell in row:
                cell.alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)
        
        # 设置列宽（自动适应内容）
        for col_idx in range(1, len(headers) + 1):
            col_letter = get_column_letter(col_idx)
            # 默认宽度15，问题列更宽
            header_text = str(headers[col_idx - 1])
            if any(char.isdigit() for char in header_text[:3]):  # 题号开头的列
                ws.column_dimensions[col_letter].width = 30
            else:
                ws.column_dimensions[col_letter].width = 15
        
        # 设置行高
        for row_idx in range(1, ws.max_row + 1):
            ws.row_dimensions[row_idx].height = 16
        
        # 冻结首行
        ws.freeze_panes = 'A2'
        
        print(f"  已创建原始数据sheet，共 {len(raw_df)} 行")
    
    def _process_statistics_parallel(self, df: pd.DataFrame, question_cols: List[str], 
                                   dimension_cols: Dict[str, str], 
                                   questions_as_dim_list: List[tuple]) -> List[Dict]:
        """使用并行处理进行交叉统计分析"""
        
        print(f"\n  🚀 启用并行交叉分析模式")
        print(f"  数据规模: {len(df)} 行 × {len(question_cols)} 个问题")
        
        # 按题号分组，自动检测多选矩阵题和选项矩阵题
        grouped_questions = group_questions_by_number(question_cols)
        multi_choice_matrix_q_nums = set()
        option_matrix_q_nums = set()
        for q_num, cols in grouped_questions.items():
            if len(cols) > 1 and is_multi_choice_matrix_question(df, cols):
                multi_choice_matrix_q_nums.add(q_num)
            elif len(cols) > 1 and is_option_matrix_question(df, cols):
                option_matrix_q_nums.add(q_num)
        
        parallel_questions = []
        matrix_questions = []
        option_matrix_questions = []
        
        processed_q_nums = set()
        for question_col in question_cols:
            q_num = extract_question_number(question_col)
            
            if q_num in multi_choice_matrix_q_nums and q_num in grouped_questions:
                if q_num not in processed_q_nums:
                    matrix_questions.append((q_num, grouped_questions[q_num]))
                    processed_q_nums.add(q_num)
            elif q_num in option_matrix_q_nums and q_num in grouped_questions:
                if q_num not in processed_q_nums:
                    option_matrix_questions.append((q_num, grouped_questions[q_num]))
                    processed_q_nums.add(q_num)
            else:
                parallel_questions.append(question_col)
        
        all_results = []
        
        # 1. 并行处理普通问题
        if parallel_questions:
            print(f"  并行处理 {len(parallel_questions)} 个普通问题...")
            
            try:
                parallel_analyzer = ParallelCrossAnalysis(max_workers=None)
                parallel_result_df = parallel_analyzer.analyze(
                    df, parallel_questions, dimension_cols, questions_as_dim_list,
                    dimension_categories=self.DIMENSION_CATEGORIES
                )
                
                # 转换DataFrame为字典列表
                parallel_results = parallel_result_df.to_dict('records')
                all_results.extend(parallel_results)
                
                print(f"  ✓ 并行处理完成: {len(parallel_results)} 行结果")
                
            except Exception as e:
                print(f"  ⚠️ 并行处理失败，回退到传统方式: {e}")
                # 回退到传统处理方式
                for question_col in parallel_questions:
                    if questions_as_dim_list:
                        results = self.calculate_statistics_with_question_dimension(
                            df, question_col, dimension_cols, questions_as_dim_list, None
                        )
                    else:
                        results = self.calculate_statistics(df, question_col, dimension_cols)
                    all_results.extend(results)
        
        # 2. 传统方式处理多选矩阵题和选项矩阵题
        if matrix_questions or option_matrix_questions:
            print(f"  传统方式处理 {len(matrix_questions)} 个矩阵题和 {len(option_matrix_questions)} 个选项矩阵题...")
            
            for q_num, sub_cols in matrix_questions:
                first_col = sub_cols[0]
                if '：' in first_col:
                    question_title = first_col.split('：', 1)[0]
                elif ':' in first_col:
                    question_title = first_col.split(':', 1)[0]
                else:
                    question_title = first_col
                
                if questions_as_dim_list:
                    # 预计算维度掩码
                    dimension_masks = self.precompute_dimension_masks(df, dimension_cols, questions_as_dim_list)
                    results = self.calculate_statistics_multi_choice_matrix_with_dim(
                        df, question_title, sub_cols, dimension_cols,
                        questions_as_dim_list, dimension_masks
                    )
                else:
                    results = self.calculate_statistics_multi_choice_matrix(
                        df, question_title, sub_cols, dimension_cols
                    )
                all_results.extend(results)
            
            for q_num, sub_cols in option_matrix_questions:
                first_col = sub_cols[0]
                if '：' in first_col:
                    question_title = first_col.split('：', 1)[0]
                elif ':' in first_col:
                    question_title = first_col.split(':', 1)[0]
                else:
                    question_title = first_col
                
                if questions_as_dim_list:
                    dimension_masks = self.precompute_dimension_masks(df, dimension_cols, questions_as_dim_list)
                    results = self.calculate_statistics_option_matrix_with_dim(
                        df, question_title, sub_cols, dimension_cols,
                        questions_as_dim_list, dimension_masks
                    )
                else:
                    results = self.calculate_statistics_option_matrix(
                        df, question_title, sub_cols, dimension_cols
                    )
                all_results.extend(results)
        
        print(f"  📊 统计分析完成: 共 {len(all_results)} 行结果")
        return all_results
    
    def _process_statistics_traditional(self, df: pd.DataFrame, question_cols: List[str], 
                                      dimension_cols: Dict[str, str], 
                                      questions_as_dim_list: List[tuple]) -> List[Dict]:
        """使用传统单线程方式进行交叉统计分析"""
        
        print(f"\n  📈 使用传统分析模式")
        
        all_results = []
        total_questions = len(question_cols)
        
        # 按题号分组问题列，自动检测多选矩阵题和选项矩阵题
        grouped_questions = group_questions_by_number(question_cols)
        multi_choice_matrix_q_nums = set()
        option_matrix_q_nums = set()
        for q_num, cols in grouped_questions.items():
            if len(cols) > 1 and is_multi_choice_matrix_question(df, cols):
                multi_choice_matrix_q_nums.add(q_num)
            elif len(cols) > 1 and is_option_matrix_question(df, cols):
                option_matrix_q_nums.add(q_num)
        
        processed_q_nums = set()  # 记录已处理的矩阵题号（多选矩阵/选项矩阵）
        
        # 处理所有选中的问题作为维度
        if questions_as_dim_list:
            # 性能优化：预计算所有维度的mask（一次性计算，重复使用）
            print(f"  预计算维度mask...")
            dimension_masks = self.precompute_dimension_masks(df, dimension_cols, questions_as_dim_list)
            print(f"  Success: Pre-calculation completed, total {len(dimension_masks)} dimension masks")
            
            # 一次性处理所有问题维度
            print(f"  开始统计分析（{len(questions_as_dim_list)} 个问题维度）...")
            progress_count = 0
            for i, question_col in enumerate(question_cols):
                q_num = extract_question_number(question_col)
                
                # 检查是否为多选矩阵题或选项矩阵题
                if q_num in multi_choice_matrix_q_nums and q_num in grouped_questions:
                    if q_num not in processed_q_nums:
                        # 第一次遇到该题号，合并处理所有子列
                        sub_cols = grouped_questions[q_num]
                        first_col = sub_cols[0]
                        if '：' in first_col:
                            question_title = first_col.split('：', 1)[0]
                        elif ':' in first_col:
                            question_title = first_col.split(':', 1)[0]
                        else:
                            question_title = first_col
                        
                        all_results.extend(self.calculate_statistics_multi_choice_matrix_with_dim(
                            df, question_title, sub_cols, dimension_cols,
                            questions_as_dim_list, dimension_masks
                        ))
                        processed_q_nums.add(q_num)
                        progress_count += 1
                    # 如果已处理过，跳过
                elif q_num in option_matrix_q_nums and q_num in grouped_questions:
                    if q_num not in processed_q_nums:
                        sub_cols = grouped_questions[q_num]
                        first_col = sub_cols[0]
                        if '：' in first_col:
                            question_title = first_col.split('：', 1)[0]
                        elif ':' in first_col:
                            question_title = first_col.split(':', 1)[0]
                        else:
                            question_title = first_col
                        
                        all_results.extend(self.calculate_statistics_option_matrix_with_dim(
                            df, question_title, sub_cols, dimension_cols,
                            questions_as_dim_list, dimension_masks
                        ))
                        processed_q_nums.add(q_num)
                        progress_count += 1
                else:
                    # 普通题目：正常处理
                    all_results.extend(self.calculate_statistics_with_question_dimension(
                        df, question_col, dimension_cols, 
                        questions_as_dim_list, dimension_masks
                    ))
                    progress_count += 1
                
                if progress_count % 10 == 0 and progress_count > 0:
                    print(f"    进度: {progress_count}/{total_questions}")
        else:
            # 普通统计（没有问题维度）
            progress_count = 0
            for i, question_col in enumerate(question_cols):
                q_num = extract_question_number(question_col)
                
                # 检查是否为多选矩阵题或选项矩阵题
                if q_num in multi_choice_matrix_q_nums and q_num in grouped_questions:
                    if q_num not in processed_q_nums:
                        # 第一次遇到该题号，合并处理所有子列
                        sub_cols = grouped_questions[q_num]
                        first_col = sub_cols[0]
                        if '：' in first_col:
                            question_title = first_col.split('：', 1)[0]
                        elif ':' in first_col:
                            question_title = first_col.split(':', 1)[0]
                        else:
                            question_title = first_col
                        
                        all_results.extend(self.calculate_statistics_multi_choice_matrix(
                            df, question_title, sub_cols, dimension_cols
                        ))
                        processed_q_nums.add(q_num)
                        progress_count += 1
                elif q_num in option_matrix_q_nums and q_num in grouped_questions:
                    if q_num not in processed_q_nums:
                        sub_cols = grouped_questions[q_num]
                        first_col = sub_cols[0]
                        if '：' in first_col:
                            question_title = first_col.split('：', 1)[0]
                        elif ':' in first_col:
                            question_title = first_col.split(':', 1)[0]
                        else:
                            question_title = first_col
                        
                        all_results.extend(self.calculate_statistics_option_matrix(
                            df, question_title, sub_cols, dimension_cols
                        ))
                        processed_q_nums.add(q_num)
                        progress_count += 1
                else:
                    # 普通题目：正常处理
                    all_results.extend(self.calculate_statistics(df, question_col, dimension_cols))
                    progress_count += 1
                
                if progress_count % 10 == 0 and progress_count > 0:
                    print(f"  处理进度: {progress_count}/{total_questions}")
        
        return all_results
    
    def process(self) -> bool:
        try:
            print(f"正在处理: {self.source_file.name}")
            df = self.load_data()
            
            # 读取工作目录里的统计用数据作为原始数据sheet（survey-stats 用 统计用数据.xlsx，兼容旧名）
            merged_file = self.source_file.parent / "统计用数据.xlsx"
            if not merged_file.exists():
                merged_file = self.source_file.parent / "问卷数据表_merged.xlsx"
            if merged_file.exists():
                print(f"  读取原始数据: {merged_file.name}")
                raw_df = read_excel_with_progress(merged_file)
                print(f"  原始数据读取完成: {len(raw_df)} 行")
            else:
                raw_df = df.copy()
                print(f"  未找到统计用数据.xlsx，使用当前数据作为原始数据")
            
            # 应用自定义剔除规则（专注度检验在上游清洗环节处理）
            if self.custom_filter_rules:
                print(f"\n  应用自定义剔除规则...")
                df = self.apply_custom_filter_rules(df)

            # 识别维度列、统一取值、确定各维度档位（与体检阶段共用同一套逻辑）
            df, dimension_cols, all_dimension_cols = self.prepare_dimensions(df)
            # 题目列识别用全部维度列，取值过多被跳过的维度列也不当成题目
            question_cols = self.find_question_columns(df, all_dimension_cols)
            print(f"  找到问题列: {len(question_cols)} 个")

            # 按标题编号排序（有编号的在前，没编号的在最后）
            def _sort_key(col):
                num = extract_question_number(col)
                return (0 if num is not None else 1, num if num is not None else 0, str(col))
            question_cols = sorted(question_cols, key=_sort_key)
            if question_cols:
                first_q = next((c for c in question_cols if extract_question_number(c) is not None), None)
                last_q = next((c for c in reversed(question_cols) if extract_question_number(c) is not None), None)
                if first_q and last_q:
                    print(f"  已排序（编号 {extract_question_number(first_q)} ~ {extract_question_number(last_q)}）")
            
            # 问题作为维度的选项
            question_dim_options = []
            questions_as_dim_list = []  # [(dimension_col, options), ...]
            
            # 仅当用户明确要求"所有题目作为交叉维度"时才自动填充
            if self.cross_all_questions:
                grouped = group_questions_by_number(question_cols)
                self.questions_as_dimensions = [cols for _, cols in sorted(grouped.items())]
                print(f"\n  自动将所有 {len(self.questions_as_dimensions)} 个问题作为交叉维度")
            
            if self.question_as_dimension:
                print(f"\n  正在处理问题维度交叉分析...")
                # 获取问题维度的选项
                q_dim_values = df[self.question_as_dimension].dropna()
                question_dim_options, _ = self._extract_options(q_dim_values)
                
                # 检查选项数量，超过50个可能是开放题
                if len(question_dim_options) > 50:
                    print(f"\n  ⚠️ 警告: 该问题有 {len(question_dim_options)} 个不同的值")
                    print(f"  这可能是开放题或填空题，不适合作为交叉维度")
                    print(f"  建议选择选项数量较少的单选题或多选题（如5-20个选项）")
                    print(f"\n  跳过问题维度交叉分析，继续进行常规统计...")
                    self.question_as_dimension = None
                    question_dim_options = []
                else:
                    print(f"  题目维度选项: {len(question_dim_options)} 个")
                    questions_as_dim_list.append((self.question_as_dimension, question_dim_options))
            
            # 处理多个问题作为维度（智能判断题型并统一处理）
            if self.questions_as_dimensions:
                print(f"\n  正在处理 {len(self.questions_as_dimensions)} 个问题维度交叉分析...")
                for dim_idx, dim_cols in enumerate(self.questions_as_dimensions, 1):
                    # 提取题目主干（用于显示）
                    first_col = dim_cols[0]
                    if ':' in first_col:
                        question_title = first_col.split(':')[0]
                    else:
                        question_title = first_col
                    
                    # 判断题型
                    if len(dim_cols) > 1:
                        # 多列题目：矩阵题/多选题（列结构相同）
                        # 首先检查是否为打分题矩阵（每列存储的是数值分数）
                        first_col_data = df[dim_cols[0]].dropna()
                        is_score_matrix = False
                        if len(first_col_data) > 0:
                            sample_values = [str(v) for v in first_col_data.unique() if pd.notna(v)]
                            is_score_matrix = len(sample_values) > 0 and all(
                                str(v).replace('.', '').replace('-', '').isdigit() 
                                for v in sample_values if v
                            )
                        
                        if is_score_matrix:
                            # 打分题矩阵：拆分成多个独立的单列打分题
                            # 每个子列作为一个独立的打分题处理
                            all_scores = set()
                            for dim_col in dim_cols:
                                col_values = df[dim_col].dropna()
                                for v in col_values:
                                    if pd.notna(v):
                                        try:
                                            all_scores.add(int(float(v)))
                                        except (ValueError, TypeError):
                                            pass
                            
                            # 按数值降序排列
                            dim_options = sorted(list(all_scores), reverse=True)
                            
                            print(f"  题{dim_idx}: {question_title}（打分题矩阵），拆分为 {len(dim_cols)} 个独立打分题")
                            
                            # 将每个子列作为独立的打分题添加
                            for sub_col in dim_cols:
                                # 提取子列名（冒号后面的部分）
                                if ':' in sub_col:
                                    sub_name = sub_col.split(':')[-1].strip()
                                else:
                                    sub_name = sub_col
                                # 每个子列作为独立打分题，选项是分数值
                                questions_as_dim_list.append((sub_col, dim_options))
                        elif is_option_matrix_question(df, dim_cols):
                            # 选项矩阵题：各子列共享同一套字母前缀选项
                            # 例如 "A.非常同意 B.比较同意 ..."，每个子列是一个独立评价维度
                            all_options = {}
                            for dim_col in dim_cols:
                                for v in df[dim_col].dropna():
                                    v_str = str(v).strip()
                                    m = re.match(r'^([A-Za-z])[\s.．、]+\s*(.*)$', v_str)
                                    if m:
                                        prefix = m.group(1).upper()
                                        all_options[prefix] = v_str
                            
                            # 按字母前缀排序
                            sorted_prefixes = sorted(all_options.keys())
                            dim_options = [all_options[p] for p in sorted_prefixes]
                            
                            print(f"  题{dim_idx}: {question_title}（选项矩阵题），拆分为 {len(dim_cols)} 个独立单选题")
                            
                            # 将每个子列作为独立的单选题添加
                            for sub_col in dim_cols:
                                questions_as_dim_list.append((sub_col, dim_options))
                        else:
                            # 普通矩阵题/多选题：子列名作为维度选项
                            dim_options = []
                            for dim_col in dim_cols:
                                if ':' in dim_col:
                                    sub_name = dim_col.split(':')[-1].strip()
                                else:
                                    sub_name = dim_col
                                dim_options.append(sub_name)
                            
                            print(f"  题{dim_idx}: {question_title}，{len(dim_cols)} 个子项作为维度选项")
                            questions_as_dim_list.append(('__MULTI_CHOICE__' + '|||'.join(dim_cols) + '|||TITLE|||' + question_title, dim_options))
                    else:
                        # 单列题目：单选题/打分题/多选题/文本题
                        dim_col = dim_cols[0]
                        q_dim_values = df[dim_col].dropna()
                        
                        # 使用统一的选项提取逻辑
                        dim_options, is_multi_choice = self._extract_options(q_dim_values)
                        
                        if is_multi_choice:
                            # 检查选项数量
                            if len(dim_options) > 50:
                                print(f"  Warning: Question {dim_idx} has {len(dim_options)} options (possibly open-ended), skipping")
                                continue
                            
                            if len(dim_options) < 2:
                                print(f"  ⚠️ 警告: 题{dim_idx}只有 {len(dim_options)} 个选项，跳过")
                                continue
                            
                            # 获取列的显示名称
                            col_display = dim_col if ':' not in dim_col else dim_col.split(':')[0]
                            print(f"  题{dim_idx}: {col_display}（多选题），{len(dim_options)} 个选项")
                            questions_as_dim_list.append((dim_col, dim_options))
                        else:
                            # 单选题/打分题：从数据中提取实际选项
                            # 检查选项数量
                            if len(dim_options) > 50:
                                print(f"  ⚠️ 警告: 题{dim_idx}有 {len(dim_options)} 个不同的值（可能是开放题），跳过")
                                continue
                            
                            if len(dim_options) < 2:
                                print(f"  ⚠️ 警告: 题{dim_idx}只有 {len(dim_options)} 个选项，跳过")
                                continue
                            
                            # 判断是否为打分题
                            is_score = self._is_numeric_scale_question(dim_options)
                            
                            # 打分题：按数值降序排列，转为整数显示
                            if is_score:
                                dim_options = sorted(dim_options, key=lambda x: self._extract_numeric_value(x) or 0, reverse=True)
                                dim_options = [int(v) for v in (self._extract_numeric_value(opt) for opt in dim_options) if v is not None]
                            
                            # 获取列的显示名称
                            col_display = dim_col if ':' not in dim_col else dim_col.split(':')[0]
                            q_type = "打分题" if is_score else "单选题"
                            print(f"  题{dim_idx}: {col_display}（{q_type}），{len(dim_options)} 个选项")
                            questions_as_dim_list.append((dim_col, dim_options))
            
            # 🚀 核心统计分析：选择并行或传统处理方式
            if self.use_weight:
                print("  已启用样本权重，使用传统单线程处理以确保加权计算正确")
                all_results = self._process_statistics_traditional(
                    df, question_cols, dimension_cols, questions_as_dim_list
                )
            elif self.use_parallel and len(question_cols) > 10:
                # 使用并行处理（适合大量问题）
                all_results = self._process_statistics_parallel(
                    df, question_cols, dimension_cols, questions_as_dim_list
                )
            else:
                # 使用传统单线程处理（适合少量问题或调试）
                all_results = self._process_statistics_traditional(
                    df, question_cols, dimension_cols, questions_as_dim_list
                )

            # 数值题（如年龄填空）取值过多时只保留总体行和平均分行
            all_results = self._collapse_numeric_question_rows(all_results)

            # 追加人口学维度分布行（在排序前追加，以便统一按题号排列）
            print(f"\n  生成人口学维度分布...")
            demo_rows = self._get_demographic_distribution_rows(df, dimension_cols, questions_as_dim_list)
            if demo_rows:
                print(f"    追加了 {len(demo_rows)} 行人口学分布数据")
                all_results.extend(demo_rows)

            # 按题号排序结果行（包含人口学维度行，统一排序）
            def _sort_result_key(row):
                """按题号排序：有编号的按编号升序，无编号的放最后"""
                q_content = str(row.get('问题内容', ''))
                num = extract_question_number(q_content)
                if num is not None:
                    # 对矩阵子题的 "题号:子项" 格式，按 (题号, 0, 子项名) 排序
                    if ':' in q_content or '：' in q_content:
                        sub_part = q_content.split(':', 1)[-1].split('：', 1)[-1].strip()
                        return (0, num, 0, sub_part)
                    return (0, num, 1, '')  # 普通题排在矩阵子题前面
                return (1, 0, 2, q_content)  # 无编号的放最后
            
            all_results.sort(key=_sort_result_key)
            
            result_df = pd.DataFrame(all_results)
            for dim_name in dimension_cols.keys():
                for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                    col_name = f'{dim_name} - {category}'
                    if col_name not in result_df.columns:
                        result_df[col_name] = 0.0
            
            # 兜底：任何因为结果字典键缺失产生的 NaN 统一填充为 0.0
            result_df = result_df.fillna(0.0)
            
            # 确保问题维度列存在（收集所有维度的选项，使用题目标题作为前缀）
            all_question_dim_options = []
            for dim_col, dim_options in questions_as_dim_list:
                # 获取题目标题
                if dim_col.startswith('__MULTI_CHOICE__'):
                    parts = dim_col.split('|||TITLE|||')
                    if len(parts) > 1:
                        dim_title = parts[1]
                    else:
                        matrix_cols = dim_col.replace('__MULTI_CHOICE__', '').split('|||')
                        first_col = matrix_cols[0]
                        dim_title = first_col.split(':')[0] if ':' in first_col else first_col
                else:
                    dim_title = dim_col
                
                # 添加所有选项
                for q_opt in dim_options:
                    col_name = f'{dim_title} - {q_opt}'
                    all_question_dim_options.append(col_name)
            
            if all_question_dim_options:
                for col_name in all_question_dim_options:
                    if col_name not in result_df.columns:
                        result_df[col_name] = 0.0
            
            # 验证人口学维度数据是否有效写入结果
            print(f"\n  验证人口学维度交叉分析数据...")
            demo_dims_present = []
            for dim_name in dimension_cols.keys():
                categories = self.DIMENSION_CATEGORIES.get(dim_name, [])
                col_names = [f'{dim_name} - {cat}' for cat in categories]
                # 检查这些列是否存在且至少有一行非零数据
                non_zero_cols = []
                for col_name in col_names:
                    if col_name in result_df.columns:
                        total = pd.to_numeric(result_df[col_name], errors='coerce').sum()
                        if total > 0:
                            non_zero_cols.append(f'{col_name}(sum={total:.1f})')
                if non_zero_cols:
                    demo_dims_present.append(f"{dim_name}: {len(non_zero_cols)}/{len(categories)} 列有数据")
                else:
                    demo_dims_present.append(f"{dim_name}: ⚠️ 所有{len(categories)}列均为零（可能映射不匹配）")
            
            # 也检查题目行中的交叉维度数据
            question_rows_demo_count = 0
            for _, row in result_df.iterrows():
                for dim_name in dimension_cols.keys():
                    for cat in self.DIMENSION_CATEGORIES.get(dim_name, []):
                        col = f'{dim_name} - {cat}'
                        if col in row and row[col] and row[col] != 0:
                            question_rows_demo_count += 1
                            break
            
            print(f"    人口学分布行维度: {'; '.join(demo_dims_present)}")
            print(f"    题目行中的交叉维度数据: {'有' if question_rows_demo_count > 0 else '⚠️ 无'}")
            
            cross_df = None
            if self.cross_questions and len(self.cross_questions) >= 2:
                print(f"  正在进行问题交叉分析: {len(self.cross_questions)} 个问题")
                cross_df = self.calculate_cross_analysis(df, self.cross_questions)
            
            self.save_with_formatting(result_df, dimension_cols, cross_df, questions_as_dim_list, raw_df)
            print(f"  ✓ 完成: {self.target_file.name} (共 {len(result_df)} 行)")
            if self.custom_removed_count > 0:
                print(f"  Custom rule removal: {self.custom_removed_count} persons")
            return True
        except Exception as e:
            import traceback
            print(f"  ✗ 错误: {str(e)}")
            print(f"  详细错误: {traceback.format_exc()}")
            return False


def is_multi_choice_matrix_question(df: pd.DataFrame, sub_cols: List[str]) -> bool:
    """判断多列同题号的问题是否为多选矩阵（每列一个选项，选中/未选中）。
    
    多选矩阵的特征：每个子列的有效值（非空、非'否'/'无'）唯一值数量很少（通常1个），
    而打分题/满意度矩阵每个子列会有多个评分选项（如A-E、1-5分）。
    """
    if len(sub_cols) <= 1:
        return False
    
    for col in sub_cols:
        if col not in df.columns:
            return False
        col_values = df[col].astype(str)
        # 过滤掉空值和表示未选中的值
        valid_mask = df[col].notna() & (~col_values.isin(['', 'nan', 'None', '否', '无']))
        unique_values = df.loc[valid_mask, col].unique()
        # 如果任一子列有效值超过2个，说明是打分/单选题矩阵，不是多选矩阵
        if len(unique_values) > 2:
            return False
    return True


def is_option_matrix_question(df: pd.DataFrame, sub_cols: List[str]) -> bool:
    """判断多列同题号的问题是否为选项矩阵题（各子列共享同一套字母前缀选项）。
    
    例如问题21的每个子列都是 A.完全没效果 B.效果较弱 C.效果一般 D.效果比较显著 E.效果非常显著。
    与多选矩阵不同，这里的每个子列是一个独立的评价维度，共享同一套选项。
    """
    if len(sub_cols) <= 1:
        return False
    
    # 先排除多选矩阵
    if is_multi_choice_matrix_question(df, sub_cols):
        return False
    
    letter_prefix_pattern = re.compile(r'^([A-Za-z])[\s.．、]+\s*(.*)$')
    all_stripped_sets = []
    all_prefixes = []
    
    for col in sub_cols:
        if col not in df.columns:
            return False
        values = df[col].dropna()
        unique = [str(v).strip() for v in values.unique() if pd.notna(v)]
        if not unique:
            continue
        
        # 所有有效值必须有字母前缀
        if not all(letter_prefix_pattern.match(v) for v in unique):
            return False
        
        stripped = set()
        prefixes = set()
        for v in unique:
            m = letter_prefix_pattern.match(v)
            if m:
                prefixes.add(m.group(1).upper())
                stripped.add(m.group(2).strip())
        all_stripped_sets.append(stripped)
        all_prefixes.append(prefixes)
    
    if len(all_stripped_sets) < 2:
        return False
    
    union = set().union(*all_stripped_sets)
    # 合并后选项太少（如是否题）不认为是要统一选项的矩阵题
    if len(union) < 3:
        return False
    
    # 检查各子列是否使用同一套前缀字母（如都是 A-E）
    common_prefixes = all_prefixes[0].intersection(*all_prefixes[1:])
    if len(common_prefixes) < 2:
        return False
    
    return True


def extract_question_number(col_name: str) -> Optional[int]:
    """从列名中提取原问卷题号，如 '1.xxx' -> 1, '23.xxx' -> 23"""
    match = re.match(r'^(\d+)\.', str(col_name))
    if match:
        return int(match.group(1))
    return None


def group_questions_by_number(question_cols: List[str]) -> Dict[int, List[str]]:
    """按原问卷题号分组问题列，并将末尾为'其他'/'其它'的子列排在最后。"""
    grouped = {}
    for col in question_cols:
        q_num = extract_question_number(col)
        if q_num is not None:
            if q_num not in grouped:
                grouped[q_num] = []
            grouped[q_num].append(col)
    
    # 对每个题号下的子列排序：'其他'/'其它'（含'其他（请注明）'等）放在最后
    other_pattern = re.compile(r'(?:其他|其它)(?:[（(].*?[）)])?$')
    for q_num in grouped:
        def sort_key(col):
            if '：' in col:
                opt = col.split('：', 1)[-1].strip()
            elif ':' in col:
                opt = col.split(':', 1)[-1].strip()
            else:
                opt = col
            is_other = bool(other_pattern.search(opt))
            return (1 if is_other else 0, opt)
        grouped[q_num] = sorted(grouped[q_num], key=sort_key)
    
    return grouped



# ---- 自定义筛选规则解析（供 interactive_input_filter_rules 使用）----
def _strip_question_number(col_name: str) -> str:
    """去掉列名开头的题号前缀，如 '4.xxx' -> 'xxx'"""
    return re.sub(r'^\s*\d+\.\s*', '', str(col_name)).strip()


def _get_main_question_text(col_name: str) -> str:
    """获取题干部分（矩阵题的冒号前部分），如 '4.满意度: 产品质量' -> '满意度'"""
    text = _strip_question_number(col_name)
    return re.split(r'[:：]', text, 1)[0].strip()


def find_matching_question_column(q_num: int, q_text: str, grouped: dict) -> Tuple[Optional[str], str]:
    """
    根据题号和题目文本查找匹配的列。
    返回 (selected_col, warning_msg)，未找到时 selected_col 为 None。
    """
    cols = grouped.get(q_num, [])
    if not cols:
        return None, f"题号 {q_num} 不存在"

    q_text_norm = q_text.strip()

    # 1. 优先精确匹配完整题目文本（去掉题号前缀后）
    for col in cols:
        if _strip_question_number(col) == q_text_norm:
            return col, ""

    # 2. 如果只提供了题干（不含子项），则匹配冒号前的题干部分
    input_main = _get_main_question_text(q_text_norm) if q_text_norm else ""
    matches = [col for col in cols if _get_main_question_text(col) == input_main]

    if matches:
        if len(matches) == 1:
            return matches[0], ""
        else:
            selected = matches[0]
            return selected, (f"题号 {q_num} 下存在多个匹配的题目，默认使用第一个: {selected}。"
                              f"如需精确匹配，请使用完整题目文本（包含子项）。")

    return None, f"题号 {q_num} 下未找到题目文本 '{q_text_norm}'"


def parse_filter_condition(cond_str: str, grouped: dict) -> Tuple[Optional[dict], str]:
    """
    解析单条筛选条件，格式: 题号.题目文本 操作符 值
    返回 (condition_dict, warning_msg)
    """
    cond_str = cond_str.strip()
    if not cond_str:
        return None, "规则为空"

    # 提取题号，格式必须以 "数字." 开头
    m = re.match(r'^\s*(\d+)\.', cond_str)
    if not m:
        return None, f"规则格式错误，必须以'题号.'开头: {cond_str}"

    q_num = int(m.group(1))
    rest = cond_str[m.end():]

    if q_num not in grouped or not grouped[q_num]:
        return None, f"题号 {q_num} 不存在"

    # 操作符：== (删除匹配用户), != (只保留不匹配用户)
    operators = [('!=', '!='), ('==', '==')]

    # 收集所有可能的操作符位置
    candidates = []
    for op_token, op_name in operators:
        start = 0
        while True:
            idx = rest.find(op_token, start)
            if idx == -1:
                break
            q_text = rest[:idx].strip()
            value = rest[idx + len(op_token):].strip()
            candidates.append((op_name, q_text, value))
            start = idx + 1

    # 优先使用能匹配到列的操作符位置
    for op_name, q_text, value in candidates:
        selected_col, msg = find_matching_question_column(q_num, q_text, grouped)
        if selected_col:
            return {
                'column': selected_col,
                'operator': op_name,
                'value': value,
                'q_idx': q_num
            }, msg

    # 如果都不匹配，回退到第一个操作符位置（保留旧行为，默认第一个子项）
    if candidates:
        op_name, q_text, value = candidates[0]
        cols = grouped[q_num]
        selected_col = cols[0]
        return {
            'column': selected_col,
            'operator': op_name,
            'value': value,
            'q_idx': q_num
        }, f"未找到题目文本 '{q_text}'，默认使用题号 {q_num} 的第一个子项: {selected_col}"

    return None, f"规则中未找到合法操作符（==、!=）: {cond_str}"



def interactive_select_questions(question_cols: List[str], df: pd.DataFrame = None) -> List[str]:
    """交互式选择问题（按原问卷题号）"""
    
    # 按原问卷题号分组
    grouped = group_questions_by_number(question_cols)
    
    if not grouped:
        print("警告: 无法从列名中识别原问卷题号，将使用列表序号")
        # 降级为原来的逻辑
        return _interactive_select_questions_fallback(question_cols, df)
    
    print("\n" + "=" * 60)
    print("问题列表（按原问卷题号，输入题号选择）")
    print("=" * 60)
    
    # 按题号排序显示
    sorted_nums = sorted(grouped.keys())
    for q_num in sorted_nums:
        cols = grouped[q_num]
        # 获取问题主干（去掉题号和子项后缀）
        first_col = cols[0]
        # 截取显示
        if ':' in first_col:
            # 矩阵题，显示主干
            main_part = first_col.split(':')[0]
            display = main_part if len(main_part) <= 65 else main_part[:62] + "..."
            if len(cols) > 1:
                display += f" ({len(cols)}个子项)"
        else:
            display = first_col if len(first_col) <= 70 else first_col[:67] + "..."
        print(f"  {q_num:3d}. {display}")
    
    print("\n提示: ")
    print("  - 输入 'all' 选择全部问题进行问题间交叉分析")
    print("  - 输入题号，如: 1 或 1,2（该问题将像人口维度一样与所有其他题目交叉）")
    print("  - 直接回车跳过问卷题目的交叉统计（仅进行人口维度的交叉统计）")
    print("=" * 60)
    
    while True:
        user_input = input("\n请输入要交叉分析的问题编号: ").strip()
        
        if not user_input:
            print("跳过问卷题目的交叉统计（将进行人口维度的交叉统计）")
            return []
        
        if user_input.lower() == 'all':
            print(f"已选择全部 {len(question_cols)} 个问题列")
            return question_cols.copy()
        
        try:
            input_nums = [int(x.strip()) for x in user_input.split(',')]
            selected = []
            selected_display = []
            
            selected_groups = []  # 存储每个题号对应的列列表
            for q_num in input_nums:
                if q_num in grouped:
                    cols = grouped[q_num]
                    selected_display.append(q_num)
                    selected_groups.append(cols)
                    
                    # 检查该问题的选项数量（取第一列检查）
                    if df is not None:
                        q_col = cols[0]
                        q_values = df[q_col].dropna()
                        # 使用统一选项提取逻辑获取选项数量
                        options, _ = self._extract_options(q_values)
                        option_count = len(options)
                        
                        if option_count > 50:
                            print(f"\n⚠️ 题号 {q_num} 有 {option_count} 个不同的值，可能是开放题/填空题")
                            print(f"   不适合作为交叉维度（适合的问题应该是选项数≤50的单选/多选题）")
                            print(f"   该题将被忽略")
                            selected_display.pop()
                            selected_groups.pop()
                else:
                    print(f"警告: 题号 {q_num} 不存在，已忽略")
            
            if len(selected_display) == 0:
                print("错误: 没有有效的题号被选中")
                continue
            
            # 显示选中的问题
            print(f"\n已选择 {len(selected_display)} 道题作为交叉维度: 第{','.join(map(str, selected_display))}题")
            for i, (q_num, cols) in enumerate(zip(selected_display, selected_groups)):
                first_col = cols[0]
                if ':' in first_col:
                    main_part = first_col.split(':')[0]
                    q_display = main_part if len(main_part) <= 55 else main_part[:52] + "..."
                else:
                    q_display = first_col if len(first_col) <= 55 else first_col[:52] + "..."
                
                print(f"  {i+1}. 第{q_num}题: {q_display}")
                if len(cols) > 1:
                    print(f"     ({len(cols)}个子项)")
            
            # 返回多个维度
            return ('multiple_dimensions', selected_groups)
        except ValueError:
            print("错误: 请输入有效的数字题号")


def _interactive_select_questions_fallback(question_cols: List[str], df: pd.DataFrame = None) -> List[str]:
    """降级版：按列表序号选择（当无法识别原问卷题号时）"""
    print("\n" + "=" * 60)
    print("问题列表（输入编号选择，多个编号用逗号分隔）")
    print("=" * 60)
    
    for i, q in enumerate(question_cols, 1):
        display = q if len(q) <= 70 else q[:67] + "..."
        print(f"  {i:3d}. {display}")
    
    print("\n提示: ")
    print("  - 输入编号选择问题，如: 1,2,5,10")
    print("  - 输入 'all' 选择全部")
    print("  - 直接回车跳过")
    print("=" * 60)
    
    while True:
        user_input = input("\n请输入要交叉分析的问题编号: ").strip()
        
        if not user_input:
            return []
        
        if user_input.lower() == 'all':
            return question_cols.copy()
        
        try:
            indices = [int(x.strip()) for x in user_input.split(',')]
            selected = []
            for idx in indices:
                if 1 <= idx <= len(question_cols):
                    selected.append(question_cols[idx - 1])
            
            if len(selected) == 1:
                return ('as_dimension', selected)
            return selected
        except ValueError:
            print("错误: 请输入有效的数字编号")


def interactive_input_filter_rules(question_cols: List[str]) -> List[List[Dict]]:
    """交互式输入自定义剔除规则，支持组合条件（按原问卷题号）"""
    
    # 按原问卷题号分组
    grouped = group_questions_by_number(question_cols)
    
    print("\n" + "=" * 60)
    print("自定义数据筛选规则（根据问卷答案筛选用户）")
    print("=" * 60)
    print("\n根据问卷答案剔除特定用户（在清洗合并环节生效，并影响后续步骤）。格式: 题号.题目文本 操作符 值")
    print("\n操作符: == (剔除), != (只保留)")
    print("注意: 操作符里的 '!' 和 '=' 请用英文半角，空格可有可无；矩阵题请使用完整题目文本（可含子项）以精确匹配")
    print("\n组合逻辑:")
    print("  AND  两个条件都满足才删除/保留")
    print("  OR   任一条件满足就删除/保留")
    print("\n示例:")
    print("  4.到目前为止，您的最高学历(包括在读)是？ == A.初中及以下")
    print("                                       (剔除该题选'A.初中及以下'的用户)")
    print("  4.到目前为止，您的最高学历(包括在读)是？ != A.初中及以下")
    print("                                       (只保留该题选'A.初中及以下'的用户)")
    print("\n输入 'list' 查看问题列表")
    print("输入 'done' 或直接回车完成输入")
    print("=" * 60)
    
    rule_groups = []
    
    def parse_single_condition(cond_str: str) -> Optional[Dict]:
        """解析单个条件（格式：题号.题目文本 操作符 值）"""
        cond, warn_msg = parse_filter_condition(cond_str, grouped)
        if cond is None:
            print(f"错误: {warn_msg}")
            return None
        
        if warn_msg:
            print(f"  注意: {warn_msg}")
        
        return cond
    
    while True:
        if rule_groups:
            print(f"\n[已添加 {len(rule_groups)} 条规则] 继续输入下一条规则，或直接回车/输入done完成")
        user_input = input("\n请输入剔除规则 (直接回车根据固定规则剔除): ").strip()
        
        if not user_input or user_input.lower() == 'done':
            if rule_groups:
                print(f"\n已添加 {len(rule_groups)} 条剔除规则组")
            else:
                print("跳过自定义剔除规则")
            return rule_groups
        
        if user_input.lower() == 'list':
            print("\n问题列表（按原问卷题号）:")
            sorted_nums = sorted(grouped.keys())
            for q_num in sorted_nums:
                cols = grouped[q_num]
                first_col = cols[0]
                if ':' in first_col:
                    main_part = first_col.split(':')[0]
                    display = main_part if len(main_part) <= 55 else main_part[:52] + "..."
                    if len(cols) > 1:
                        display += f" ({len(cols)}个子项)"
                else:
                    display = first_col if len(first_col) <= 60 else first_col[:57] + "..."
                print(f"  {q_num:3d}. {display}")
            continue
        
        # 检查是否有 AND 或 OR
        upper_input = user_input.upper()
        logic_type = None
        conditions_str = []
        
        if ' AND ' in upper_input:
            logic_type = 'AND'
            parts = user_input.split(' AND ')
            if len(parts) < 2:
                parts = user_input.split(' and ')
            conditions_str = [p.strip() for p in parts]
        elif ' OR ' in upper_input:
            logic_type = 'OR'
            parts = user_input.split(' OR ')
            if len(parts) < 2:
                parts = user_input.split(' or ')
            conditions_str = [p.strip() for p in parts]
        else:
            conditions_str = [user_input]
        
        # 解析所有条件
        conditions = []
        has_error = False
        for cond_str in conditions_str:
            rule = parse_single_condition(cond_str)
            if rule is None:
                has_error = True
                break
            conditions.append(rule)
        
        if has_error:
            continue
        
        # 添加规则组
        rule_group = {
            'logic': logic_type or 'SINGLE',
            'conditions': conditions
        }
        rule_groups.append(rule_group)
        
        # 显示确认信息
        op_desc = {
            '==': '剔除',
            '!=': '只保留'
        }
        
        if len(conditions) == 1:
            c = conditions[0]
            print(f"✓ 已添加规则: 第{c['q_idx']}题 {op_desc[c['operator']]} [{c['value']}]")
        else:
            desc_parts = []
            for c in conditions:
                desc_parts.append(f"第{c['q_idx']}题{c['operator']}{c['value']}")
            print(f"Success: Combined rule added: {f' {logic_type} '.join(desc_parts)}")


def interactive_config_age_groups() -> List[str]:
    """交互式配置年龄分段"""
    default_groups = ['30岁以下', '30-39岁', '40-49岁', '50岁及以上']
    
    print("\n" + "=" * 60)
    print("年龄分段配置")
    print("=" * 60)
    print(f"\n默认分段: {', '.join(default_groups)}")
    print("\n自定义格式说明:")
    print("  - 用逗号分隔各个区间")
    print("  - 支持格式: '25岁以下', '25-34岁', '35-44岁', '45-54岁', '55岁及以上'")
    print("  - 示例1: 25岁以下,25-34岁,35-44岁,45岁及以上")
    print("  - 示例2: 20岁以下,20-29岁,30-39岁,40-49岁,50岁及以上")
    print("\n直接回车使用默认分段")
    print("=" * 60)
    
    user_input = input("\n请输入年龄分段: ").strip()
    
    if not user_input:
        print(f"使用默认分段: {', '.join(default_groups)}")
        return default_groups
    
    # 解析用户输入
    groups = [g.strip() for g in user_input.split(',') if g.strip()]
    
    if len(groups) < 2:
        print("警告: 至少需要2个分段，使用默认分段")
        return default_groups
    
    print(f"已设置年龄分段: {', '.join(groups)}")
    return groups


def parse_age_groups(groups: List[str]) -> List[tuple]:
    """
    解析年龄分段为区间列表
    返回: [(min, max, label), ...]
    """
    result = []
    for g in groups:
        g = g.strip()
        if '以下' in g:
            # 如 '30岁以下' -> (0, 30)
            match = re.search(r'(\d+)', g)
            if match:
                result.append((0, int(match.group(1)), g))
        elif '及以上' in g or '以上' in g:
            # 如 '50岁及以上' -> (50, 999)
            match = re.search(r'(\d+)', g)
            if match:
                result.append((int(match.group(1)), 999, g))
        elif '-' in g:
            # 如 '30-39岁' -> (30, 40)
            match = re.search(r'(\d+)\s*[-—]\s*(\d+)', g)
            if match:
                result.append((int(match.group(1)), int(match.group(2)) + 1, g))
    return result


def main():
    """主函数"""
    # 交互式旧入口：python3 run_merged_data_cli.py [数据文件]，默认读当前目录的 统计用数据.xlsx
    source_file = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else Path.cwd() / "统计用数据.xlsx"
    script_dir = source_file.parent
    
    print("=" * 60)
    print("问卷数据统计工具 - 命令行版")
    print("=" * 60)
    
    if not source_file.exists():
        print(f"错误: 找不到源文件 {source_file}")
        print(f"用法: python3 run_merged_data_cli.py <已清洗的问卷数据.xlsx>")
        return
    
    # 1. 输入调研名称
    print(f"\n源文件: {source_file.name}")
    default_name = DEFAULT_SURVEY_NAME
    survey_name = input(f"请输入调研名称 (直接回车使用默认值 '{default_name}'): ").strip()
    if not survey_name:
        survey_name = default_name
    print(f"调研名称: {survey_name}")
    
    # 2. 输入统计结果表名
    default_result_name = "调研统计结果"
    result_name = input(f"请输入统计结果表名 (直接回车使用默认值 '{default_result_name}'): ").strip()
    if not result_name:
        result_name = default_result_name
    # 生成带日期的文件名
    date_str = datetime.now().strftime("%Y%m%d")
    target_file = script_dir / f"{result_name}_{date_str}.xlsx"
    print(f"输出文件: {target_file.name}")
    
    # 3. 加载数据获取问题列表
    print("\n正在加载数据...")
    df = read_excel_with_progress(source_file)
    print(f"加载完成: {len(df)} 行, {len(df.columns)} 列")
    
    # 从数据中获取年龄分段（上游清洗加权时已生成）
    default_age_groups = ['30岁以下', '30-39岁', '40-49岁', '50岁及以上']
    age_groups = None
    if '年龄分段' in df.columns:
        existing_groups = df['年龄分段'].dropna().unique().tolist()
        if existing_groups:
            # 按数字排序
            def sort_key(g):
                match = re.search(r'(\d+)', str(g))
                return int(match.group(1)) if match else 0
            age_groups = sorted(existing_groups, key=sort_key)
            # 如果从数据检测到的分段不包含"以下"或"以上/及以上"，说明分段不完整
            has_lower = any('以下' in g for g in age_groups)
            has_upper = any('以上' in g for g in age_groups)
            if not has_lower or not has_upper:
                print(f"检测到不完整的年龄分段: {', '.join(age_groups)}")
                print(f"将使用默认分段: {', '.join(default_age_groups)}")
                age_groups = default_age_groups
            else:
                print(f"检测到年龄分段: {', '.join(age_groups)}")
    
    processor_temp = MergedDataProcessor(str(source_file), str(target_file), age_groups=age_groups)
    dimension_cols = processor_temp.find_dimension_columns(df)
    question_cols = processor_temp.find_question_columns(df, dimension_cols)
    print(f"找到 {len(question_cols)} 个问题")
    
    # 4. 输入自定义剔除规则
    custom_filter_rules = interactive_input_filter_rules(question_cols)
    
    # 5. 选择交叉分析问题
    cross_result = interactive_select_questions(question_cols, df)
    
    # 解析交叉分析选择结果
    cross_questions = []
    question_as_dimension = None  # 单个问题作为维度
    questions_as_dimensions = None  # 多个问题作为维度
    
    if isinstance(cross_result, tuple) and cross_result[0] == 'multiple_dimensions':
        # 多个问题作为维度
        questions_as_dimensions = cross_result[1]
        print(f"\n将把 {len(questions_as_dimensions)} 个问题作为交叉维度进行分析...")
    elif isinstance(cross_result, list):
        cross_questions = cross_result
    
    # 6. 选择处理模式（并行 vs 传统）
    print("\n" + "=" * 60)
    print("选择处理模式")
    print("=" * 60)
    
    use_parallel = True  # 默认使用并行处理
    
    if PARALLEL_ANALYSIS_AVAILABLE:
        print("检测到并行交叉分析模块已加载")
        print("  [1] 并行处理模式 (推荐) - 利用多核CPU加速分析")
        print("  [2] 传统处理模式 - 单线程处理，适合调试")
        
        while True:
            choice = input("\n请选择处理模式 (直接回车使用并行模式): ").strip()
            if not choice or choice == '1':
                use_parallel = True
                print("✓ 已选择并行处理模式")
                break
            elif choice == '2':
                use_parallel = False
                print("✓ 已选择传统处理模式")
                break
            else:
                print("无效选择，请输入 1 或 2")
    else:
        use_parallel = False
        print("⚠️ 并行交叉分析模块不可用，将使用传统处理模式")
    
    # 7. 执行处理
    print("\n" + "=" * 60)
    print("开始处理...")
    print("=" * 60)
    
    processor = MergedDataProcessor(
        str(source_file), str(target_file),
        survey_name=survey_name,
        cross_questions=cross_questions,
        custom_filter_rules=custom_filter_rules,
        question_as_dimension=question_as_dimension,
        questions_as_dimensions=questions_as_dimensions,
        age_groups=age_groups,
        use_parallel=use_parallel
    )
    
    success = processor.process()
    
    print("\n" + "=" * 60)
    if success:
        print(f"处理完成！输出文件: {target_file}")
    else:
        print("处理失败！")
    print("=" * 60)


if __name__ == "__main__":
    main()
