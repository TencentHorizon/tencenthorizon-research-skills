#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多进程并行交叉分析模块

主要包含以下核心组件：
- ParallelCrossAnalysis: 并行交叉分析主控制器
- WorkerPool: 进程池管理器
- TaskSplitter: 任务分割器
- SharedDataManager: 共享内存管理器
"""

import multiprocessing as mp
import pandas as pd
import numpy as np
import time
import logging
from typing import Dict, List, Tuple, Any, Optional, Union
from dataclasses import dataclass
from concurrent.futures import ProcessPoolExecutor, as_completed
import pickle
import tempfile
import os
import re
from pathlib import Path

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@dataclass
class CrossAnalysisTask:
    """交叉分析任务数据结构"""
    task_id: str
    question_col: str
    dimension_cols: Dict[str, str]
    questions_as_dim_list: List[tuple]
    data_chunk_path: str  # 数据块文件路径
    dimension_masks_path: Optional[str] = None  # 预计算维度掩码文件路径
    dimension_categories_path: Optional[str] = None  # 维度分类定义文件路径


@dataclass
class TaskResult:
    """任务结果数据结构"""
    task_id: str
    results: List[Dict]
    processing_time: float
    error: Optional[str] = None


class SharedDataManager:
    """共享内存管理器
    
    负责管理数据在进程间的共享，包括：
    - 数据序列化和反序列化
    - 临时文件管理
    - 内存优化
    """
    
    def __init__(self, temp_dir: Optional[str] = None):
        self.temp_dir = temp_dir or tempfile.gettempdir()
        self.temp_files = []
        
    def save_data_chunk(self, data: pd.DataFrame, chunk_id: str) -> str:
        """保存数据块到临时文件"""
        temp_file = os.path.join(self.temp_dir, f"data_chunk_{chunk_id}.pkl")
        with open(temp_file, 'wb') as f:
            pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
        self.temp_files.append(temp_file)
        return temp_file
    
    def load_data_chunk(self, file_path: str) -> pd.DataFrame:
        """从临时文件加载数据块"""
        with open(file_path, 'rb') as f:
            return pickle.load(f)
    
    def save_dimension_masks(self, masks: Dict[str, pd.Series], chunk_id: str) -> str:
        """保存维度掩码到临时文件"""
        temp_file = os.path.join(self.temp_dir, f"dim_masks_{chunk_id}.pkl")
        with open(temp_file, 'wb') as f:
            pickle.dump(masks, f, protocol=pickle.HIGHEST_PROTOCOL)
        self.temp_files.append(temp_file)
        return temp_file
    
    def load_dimension_masks(self, file_path: str) -> Dict[str, pd.Series]:
        """从临时文件加载维度掩码"""
        with open(file_path, 'rb') as f:
            return pickle.load(f)
    
    def save_dimension_categories(self, dimension_categories: Dict[str, List[str]], chunk_id: str) -> str:
        """保存维度分类定义到临时文件"""
        temp_file = os.path.join(self.temp_dir, f"dim_categories_{chunk_id}.pkl")
        with open(temp_file, 'wb') as f:
            pickle.dump(dimension_categories, f, protocol=pickle.HIGHEST_PROTOCOL)
        self.temp_files.append(temp_file)
        return temp_file
    
    def load_dimension_categories(self, file_path: str) -> Dict[str, List[str]]:
        """从临时文件加载维度分类定义"""
        with open(file_path, 'rb') as f:
            return pickle.load(f)
    
    def cleanup(self):
        """清理临时文件"""
        for temp_file in self.temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception as e:
                logger.warning(f"清理临时文件失败: {temp_file}, 错误: {e}")
        self.temp_files.clear()


class TaskSplitter:
    """任务分割器
    
    负责将大型交叉分析任务分割成多个可并行处理的小任务：
    - 按问题列分割任务
    - 数据块分割和分发
    - 负载均衡
    """
    
    def __init__(self, max_workers: int = None):
        self.max_workers = max_workers or mp.cpu_count()
        
    def split_tasks(self, 
                   df: pd.DataFrame,
                   question_cols: List[str],
                   dimension_cols: Dict[str, str],
                   questions_as_dim_list: List[tuple],
                   data_manager: SharedDataManager,
                   dimension_categories: Optional[Dict[str, List[str]]] = None) -> List[CrossAnalysisTask]:
        """将交叉分析任务分割成多个子任务"""
        
        tasks = []
        
        # 预计算所有维度掩码以提高性能
        logger.info("预计算维度掩码...")
        dimension_masks = self._precompute_dimension_masks(df, dimension_cols, questions_as_dim_list, dimension_categories)
        
        # 保存完整数据集（所有任务共享）
        data_chunk_path = data_manager.save_data_chunk(df, "full_dataset")
        
        # 保存维度掩码（所有任务共享）
        masks_path = data_manager.save_dimension_masks(dimension_masks, "full_masks")
        
        # 保存维度分类定义（所有任务共享）
        categories_path = None
        if dimension_categories is not None:
            categories_path = data_manager.save_dimension_categories(dimension_categories, "full_categories")
        
        # 按问题列分割任务
        chunk_size = max(1, len(question_cols) // self.max_workers)
        
        for i in range(0, len(question_cols), chunk_size):
            chunk_questions = question_cols[i:i + chunk_size]
            
            for question_col in chunk_questions:
                task_id = f"task_{i}_{question_col}"
                
                task = CrossAnalysisTask(
                    task_id=task_id,
                    question_col=question_col,
                    dimension_cols=dimension_cols,
                    questions_as_dim_list=questions_as_dim_list,
                    data_chunk_path=data_chunk_path,
                    dimension_masks_path=masks_path,
                    dimension_categories_path=categories_path
                )
                
                tasks.append(task)
        
        logger.info(f"任务分割完成: {len(tasks)} 个任务")
        return tasks
    
    def _precompute_dimension_masks(self, 
                                  df: pd.DataFrame, 
                                  dimension_cols: Dict[str, str],
                                  questions_as_dim_list: List[tuple],
                                  dimension_categories: Optional[Dict[str, List[str]]] = None) -> Dict[str, pd.Series]:
        """预计算所有维度掩码"""
        
        # 使用传入的维度分类定义；未传入时回退到 MergedDataProcessor 类属性
        if dimension_categories is None:
            from run_merged_data_cli import MergedDataProcessor
            dimension_categories = MergedDataProcessor.DIMENSION_CATEGORIES
        
        masks = {}
        
        # 人口维度掩码
        for dim_name, dim_col in dimension_cols.items():
            if dim_col not in df.columns:
                continue
            for category in dimension_categories.get(dim_name, []):
                key = f'dim_{dim_name}_{category}'
                # 使用智能匹配创建Mask
                masks[key] = self._create_dimension_mask(df, dim_col, category, dim_name)
        
        # 问题维度掩码
        for question_dim_col, question_dim_options in questions_as_dim_list:
            is_multi_choice_matrix = question_dim_col.startswith('__MULTI_CHOICE__')
            is_score_matrix = question_dim_col.startswith('__SCORE_MATRIX__')
            
            for q_opt in question_dim_options:
                key = f'qdim_{question_dim_col}_{q_opt}'
                
                if is_score_matrix:
                    parts = question_dim_col.replace('__SCORE_MATRIX__', '').split('|||TITLE|||')
                    matrix_cols_str = parts[0]
                    matrix_cols = matrix_cols_str.split('|||')
                    
                    score_mask = pd.Series([False] * len(df))
                    for col in matrix_cols:
                        if col in df.columns:
                            col_mask = df[col].apply(
                                lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                            )
                            score_mask = score_mask | col_mask
                    masks[key] = score_mask
                    
                elif is_multi_choice_matrix:
                    parts = question_dim_col.replace('__MULTI_CHOICE__', '').split('|||TITLE|||')
                    matrix_cols_str = parts[0]
                    matrix_cols = matrix_cols_str.split('|||')
                    
                    opt_col = None
                    for col in matrix_cols:
                        if col.endswith(str(q_opt)) or str(q_opt) in col:
                            opt_col = col
                            break
                    
                    if opt_col and opt_col in df.columns:
                        masks[key] = df[opt_col].notna()
                    else:
                        masks[key] = pd.Series([False] * len(df))
                        
                else:
                    # 普通问题维度，使用智能匹配（可能带前缀）
                    masks[key] = self._create_dimension_mask(df, question_dim_col, q_opt, "问题维度")
        
        return masks
    
    def _create_dimension_mask(self, df: pd.DataFrame, dim_col: str, category: str, dim_name: str) -> pd.Series:
        """创建维度掩码，处理各种数据格式 (与CLI版本逻辑同步)"""
        if dim_col not in df.columns:
            return pd.Series([False] * len(df), index=df.index)
        
        # 1. 直接匹配
        mask = df[dim_col] == category
        
        # 2. 如果没有匹配到，尝试模糊匹配（处理带前缀的情况，如"A.男"）
        if not mask.any():
            # 将列转换为字符串并检查是否包含类别文本
            mask = df[dim_col].astype(str).str.contains(re.escape(str(category)), na=False)
        
        return mask
    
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


class WorkerPool:
    """进程池管理器
    
    负责管理工作进程的生命周期：
    - 进程池创建和销毁
    - 任务分发和结果收集
    - 异常处理和重试机制
    """
    
    def __init__(self, max_workers: int = None):
        self.max_workers = max_workers or mp.cpu_count()
        self.executor = None
        
    def __enter__(self):
        self.executor = ProcessPoolExecutor(max_workers=self.max_workers)
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.executor:
            self.executor.shutdown(wait=True)
    
    def execute_tasks(self, tasks: List[CrossAnalysisTask]) -> List[TaskResult]:
        """执行任务列表并返回结果"""
        if not self.executor:
            raise RuntimeError("WorkerPool 未正确初始化，请使用 with 语句")
        
        logger.info(f"开始执行 {len(tasks)} 个任务，使用 {self.max_workers} 个进程")
        
        # 提交所有任务
        future_to_task = {
            self.executor.submit(_process_single_task, task): task 
            for task in tasks
        }
        
        results = []
        completed_count = 0
        
        # 收集结果
        for future in as_completed(future_to_task):
            task = future_to_task[future]
            completed_count += 1
            
            try:
                result = future.result()
                results.append(result)
                
                if completed_count % 10 == 0:
                    logger.info(f"任务进度: {completed_count}/{len(tasks)}")
                    
            except Exception as e:
                error_result = TaskResult(
                    task_id=task.task_id,
                    results=[],
                    processing_time=0.0,
                    error=str(e)
                )
                results.append(error_result)
                logger.error(f"任务 {task.task_id} 执行失败: {e}")
        
        logger.info(f"所有任务执行完成: {len(results)} 个结果")
        return results


class ParallelCrossAnalysis:
    """并行交叉分析主控制器
    
    协调各个组件，提供统一的接口：
    - 任务调度和执行
    - 结果合并和输出
    - 性能监控和优化
    """
    
    def __init__(self, max_workers: int = None, temp_dir: str = None):
        self.max_workers = max_workers or mp.cpu_count()
        self.data_manager = SharedDataManager(temp_dir)
        self.task_splitter = TaskSplitter(self.max_workers)
        self.dimension_categories: Optional[Dict[str, List[str]]] = None
        
        logger.info(f"并行交叉分析初始化完成，使用 {self.max_workers} 个进程")
    
    def analyze(self, 
               df: pd.DataFrame,
               question_cols: List[str],
               dimension_cols: Dict[str, str],
               questions_as_dim_list: List[tuple] = None,
               dimension_categories: Optional[Dict[str, List[str]]] = None) -> pd.DataFrame:
        """执行并行交叉分析"""
        
        start_time = time.time()
        questions_as_dim_list = questions_as_dim_list or []
        self.dimension_categories = dimension_categories
        
        try:
            logger.info(f"开始并行交叉分析: {len(question_cols)} 个问题, {len(df)} 行数据")
            
            # 1. 任务分割
            tasks = self.task_splitter.split_tasks(
                df, question_cols, dimension_cols, questions_as_dim_list, self.data_manager,
                dimension_categories=dimension_categories
            )
            
            # 2. 并行执行
            with WorkerPool(self.max_workers) as pool:
                results = pool.execute_tasks(tasks)
            
            # 3. 结果合并
            all_results = []
            error_count = 0
            
            for result in results:
                if result.error:
                    error_count += 1
                    logger.error(f"任务错误: {result.task_id} - {result.error}")
                else:
                    all_results.extend(result.results)
            
            if error_count > 0:
                logger.warning(f"有 {error_count} 个任务执行失败")
            
            # 4. 转换为DataFrame
            result_df = pd.DataFrame(all_results)
            
            # 5. 确保所有维度列存在
            result_df = self._ensure_dimension_columns(result_df, dimension_cols, questions_as_dim_list)
            
            end_time = time.time()
            processing_time = end_time - start_time
            
            logger.info(f"并行交叉分析完成: {len(result_df)} 行结果, 耗时 {processing_time:.2f} 秒")
            
            return result_df
            
        finally:
            # 清理临时文件
            self.data_manager.cleanup()
    
    def _ensure_dimension_columns(self, 
                                result_df: pd.DataFrame, 
                                dimension_cols: Dict[str, str],
                                questions_as_dim_list: List[tuple]) -> pd.DataFrame:
        """确保所有维度列都存在于结果中"""
        
        # 优先使用 analyze() 传入的动态维度分类定义
        if self.dimension_categories is not None:
            dimension_categories = self.dimension_categories
        else:
            # 导入 MergedDataProcessor 的维度分类定义，确保一致
            try:
                from run_merged_data_cli import MergedDataProcessor
                dimension_categories = MergedDataProcessor.DIMENSION_CATEGORIES
            except ImportError:
                dimension_categories = {}
        
        # 添加人口维度列
        for dim_name in dimension_cols.keys():
            for category in dimension_categories.get(dim_name, []):
                col_name = f'{dim_name} - {category}'
                if col_name not in result_df.columns:
                    result_df[col_name] = 0.0
        
        # 添加问题维度列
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
            elif dim_col.startswith('__SCORE_MATRIX__'):
                parts = dim_col.split('|||TITLE|||')
                if len(parts) > 1:
                    dim_title = parts[1]
                else:
                    matrix_cols = dim_col.replace('__SCORE_MATRIX__', '').split('|||')
                    first_col = matrix_cols[0]
                    dim_title = first_col.split(':')[0] if ':' in first_col else first_col
            else:
                dim_title = dim_col
            
            # 添加所有选项
            for q_opt in dim_options:
                col_name = f'{dim_title} - {q_opt}'
                if col_name not in result_df.columns:
                    result_df[col_name] = 0.0
        
        return result_df


def _process_single_task(task: CrossAnalysisTask) -> TaskResult:
    """处理单个交叉分析任务（在子进程中执行）"""
    
    start_time = time.time()
    
    try:
        # 加载数据
        data_manager = SharedDataManager()
        df = data_manager.load_data_chunk(task.data_chunk_path)
        
        # 加载维度掩码
        dimension_masks = None
        if task.dimension_masks_path:
            dimension_masks = data_manager.load_dimension_masks(task.dimension_masks_path)
        
        # 加载维度分类定义（动态维度如操作系统、设备型号必须传入）
        dimension_categories = None
        if task.dimension_categories_path:
            dimension_categories = data_manager.load_dimension_categories(task.dimension_categories_path)
        
        # 执行交叉统计计算
        processor = CrossStatisticsProcessor(dimension_categories=dimension_categories)
        results = processor.calculate_statistics_with_question_dimension(
            df, 
            task.question_col, 
            task.dimension_cols, 
            task.questions_as_dim_list,
            dimension_masks
        )
        
        processing_time = time.time() - start_time
        
        return TaskResult(
            task_id=task.task_id,
            results=results,
            processing_time=processing_time
        )
        
    except Exception as e:
        processing_time = time.time() - start_time
        return TaskResult(
            task_id=task.task_id,
            results=[],
            processing_time=processing_time,
            error=str(e)
        )


class CrossStatisticsProcessor:
    """交叉统计处理器（从原代码中提取的核心逻辑）"""
    
    def __init__(self, dimension_categories: Optional[Dict[str, List[str]]] = None):
        # 优先使用传入的动态维度分类定义；否则回退到 MergedDataProcessor 类属性
        if dimension_categories is not None:
            self.DIMENSION_CATEGORIES = dimension_categories
        else:
            try:
                from run_merged_data_cli import MergedDataProcessor
                self.DIMENSION_CATEGORIES = MergedDataProcessor.DIMENSION_CATEGORIES
            except ImportError:
                self.DIMENSION_CATEGORIES = {}
            
    def _create_dimension_mask(self, df: pd.DataFrame, dim_col: str, category: str, dim_name: str) -> pd.Series:
        """创建维度掩码，处理各种数据格式 (与CLI版本逻辑同步)"""
        if dim_col not in df.columns:
            return pd.Series([False] * len(df), index=df.index)
        
        # 1. 直接匹配
        mask = df[dim_col] == category
        
        # 2. 如果没有匹配到，尝试模糊匹配（处理带前缀的情况，如"A.男"）
        if not mask.any():
            # 将列转换为字符串并检查是否包含类别文本
            mask = df[dim_col].astype(str).str.contains(re.escape(str(category)), na=False)
        
        return mask
    
    def _extract_letter_prefix(self, option) -> Optional[str]:
        """从选项文本中提取字母前缀，如 'A.北京' -> 'A'"""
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
        for opt in options:
            letter = self._extract_letter_prefix(opt)
            if letter is not None:
                letter_map[letter] = opt
        if not letter_map:
            return sorted(options)
        max_letter = max(letter_map.keys())
        max_idx = self._letter_to_index(max_letter)
        if max_idx is None:
            return sorted(options)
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
        sample_values = [str(v) for v in values.dropna().unique() if pd.notna(v)]
        has_letter_prefix = all(self._extract_letter_prefix(v) is not None for v in sample_values) if sample_values else False
        if has_letter_prefix:
            multi_choice_count = 0
            for val in values.dropna():
                s = self._protect_thousand_commas(str(val))
                if not re.search(r'[;；]', s):
                    continue
                parts = [p.strip() for p in re.split(r'[;；]', s) if p.strip()]
                letter_parts = [p for p in parts if self._extract_letter_prefix(p) is not None]
                if len(letter_parts) >= 2:
                    multi_choice_count += 1
            return multi_choice_count > 0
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
                    # 字母前缀选项只保留带字母前缀的部分，但保留“其它/其他”选项
                    if self._is_letter_prefixed_options(all_unique):
                        parts = [p for p in parts if self._extract_letter_prefix(p) is not None or self._is_other_option(p)]
                    options.update(parts)
            options = list(options)
        else:
            options = all_unique
        is_numeric_scale = self._is_numeric_scale_question(options)
        if is_numeric_scale:
            options = sorted(options, key=lambda x: self._extract_numeric_value(x) or 0, reverse=True)
            options = [int(v) for v in (self._extract_numeric_value(opt) for opt in options) if v is not None]
            if not options:
                options = all_unique
            return options, is_multiple
        if self._is_letter_prefixed_options(options):
            options = self._sort_and_fill_letter_options(options)
        else:
            options = self._sort_options_with_other_last(options)
        return options, is_multiple
    
    def calculate_statistics_with_question_dimension(self, 
                                                   df: pd.DataFrame, 
                                                   question_col: str,
                                                   dimension_cols: Dict[str, str], 
                                                   questions_as_dim_list: List[tuple],
                                                   dimension_masks: Dict[str, pd.Series] = None) -> List[Dict]:
        """计算统计数据，包括将问题作为维度的交叉分析（支持多个问题维度）"""
        
        results = []
        all_values = df[question_col].dropna()
        
        options, is_multiple = self._extract_options(all_values)
        if not options:
            return results
        
        # 检测是否为打分题
        is_numeric_scale = self._is_numeric_scale_question(options)
        
        # 计算有效回答人数（非空值），总体行使用有效回答人数
        valid_count = len(all_values)
        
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
        
        # 人口维度 - 总体行显示人数（该分类下回答本题的有效人数）
        for dim_name, dim_col in dimension_cols.items():
            if dim_col == question_col:
                continue
            for category in self.DIMENSION_CATEGORIES.get(dim_name, []):
                if dimension_masks:
                    key = f'dim_{dim_name}_{category}'
                    dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    dim_count = (dim_mask & df[question_col].notna()).sum()
                else:
                    dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                    dim_count = (dim_mask & df[question_col].notna()).sum()
                total_row[f'{dim_name} - {category}'] = dim_count
        
        # 所有问题维度 - 总体行显示人数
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
                    # 总体行显示该子群中实际回答本题的人数
                    q_dim_count = (q_dim_mask & df[question_col].notna()).sum()
                else:
                    if is_score_matrix:
                        score_mask = pd.Series([False] * len(df))
                        for col in matrix_cols:
                            if col in df.columns:
                                col_mask = df[col].apply(
                                    lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                                )
                                score_mask = score_mask | col_mask
                        # 总体行显示该子群中实际回答本题的人数
                        q_dim_count = (score_mask & df[question_col].notna()).sum()
                    elif is_multi_choice_matrix:
                        opt_col = None
                        for col in matrix_cols:
                            if col.endswith(str(q_opt)) or str(q_opt) in col:
                                opt_col = col
                                break
                        if opt_col and opt_col in df.columns:
                            # 总体行显示该子群中实际回答本题的人数
                            q_dim_count = (df[opt_col].notna() & df[question_col].notna()).sum()
                        else:
                            q_dim_count = 0
                    elif q_dim_is_multiple:
                        q_dim_mask = df[question_dim_col].astype(str).str.contains(re.escape(str(q_opt)), na=False)
                        # 总体行显示该子群中实际回答本题的人数
                        q_dim_count = (q_dim_mask & df[question_col].notna()).sum()
                    elif q_dim_is_score:
                        q_dim_mask = df[question_dim_col].apply(
                            lambda x: self._extract_numeric_value(x) == q_opt if pd.notna(x) else False
                        )
                        # 总体行显示该子群中实际回答本题的人数
                        q_dim_count = (q_dim_mask & df[question_col].notna()).sum()
                    else:
                        # 普通问题维度，使用智能匹配
                        q_dim_mask = self._create_dimension_mask(df, question_dim_col, q_opt, "问题维度")
                        # 总体行显示该子群中实际回答本题的人数
                        q_dim_count = (q_dim_mask & df[question_col].notna()).sum()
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
            
            option_count = option_mask.sum()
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
                        dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    else:
                        dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                    
                    dim_valid = (dim_mask & df[question_col].notna()).sum()
                    dim_option_count = (option_mask & dim_mask).sum()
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
                            # 普通问题维度，使用智能匹配
                            q_dim_mask = self._create_dimension_mask(df, question_dim_col, q_opt, "问题维度")
                    
                    q_dim_valid = (q_dim_mask & df[question_col].notna()).sum()
                    q_dim_option_count = (option_mask & q_dim_mask).sum()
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
                    # 获取维度掩码
                    if dimension_masks:
                        key = f'dim_{dim_name}_{category}'
                        dim_mask = dimension_masks.get(key, pd.Series([False] * len(df)))
                    else:
                        dim_mask = self._create_dimension_mask(df, dim_col, category, dim_name)
                    
                    dim_valid = (dim_mask & df[question_col].notna()).sum()
                    if dim_valid > 0:
                        dim_avg = 0
                        for option in options:
                            option_mask = df[question_col].apply(lambda x: self._extract_numeric_value(x) == option if pd.notna(x) else False)
                            dim_option_count = (option_mask & dim_mask).sum()
                            dim_pct = dim_option_count / dim_valid
                            dim_avg += option * dim_pct
                        avg_row[f'{dim_name} - {category}'] = round(dim_avg, 2)
                    else:
                        avg_row[f'{dim_name} - {category}'] = ''
            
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
                            # 普通问题维度，使用智能匹配
                            q_dim_mask = self._create_dimension_mask(df, question_dim_col, q_opt, "问题维度")
                    
                    q_dim_valid = (q_dim_mask & df[question_col].notna()).sum()
                    if q_dim_valid > 0:
                        q_dim_avg = 0
                        for option in options:
                            option_mask = df[question_col].apply(lambda x: self._extract_numeric_value(x) == option if pd.notna(x) else False)
                            q_dim_option_count = (option_mask & q_dim_mask).sum()
                            q_dim_pct = q_dim_option_count / q_dim_valid
                            q_dim_avg += option * q_dim_pct
                        avg_row[f'{question_title} - {q_opt}'] = round(q_dim_avg, 2)
                    else:
                        avg_row[f'{question_title} - {q_opt}'] = ''
            
            # 插入平均分行到总体行后面
            results.insert(1, avg_row)
        
        return results
    
    def _is_numeric_scale_question(self, options: List[str]) -> bool:
        """判断是否为打分题（选项整体为纯数字或带“分”的数字）"""
        if len(options) < 2:
            return False

        numeric_count = 0
        for opt in options:
            opt_str = str(opt).strip()
            # 纯数字、带小数点的数字、或带"分"的格式才视为数值打分
            if re.match(r'^[\d]+\.?[\d]*[分]?$', opt_str):
                numeric_count += 1

        # 所有选项都是数值格式，且选项数量>=3（排除是/否这类）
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


if __name__ == "__main__":
    # 示例用法
    print("并行交叉分析模块已加载")
    print(f"可用CPU核心数: {mp.cpu_count()}")