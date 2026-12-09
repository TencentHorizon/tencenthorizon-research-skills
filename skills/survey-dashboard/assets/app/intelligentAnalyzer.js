export class IntelligentAnalyzer {
    constructor() {
        this.analysisResults = null;
        this.chartRenderer = null;
        this.searchKeyword = ''; // 搜索关键词
    }
    
    // 分析图表数据并生成智能洞察（联动chartRenderer）
    analyzeChartData(chartRenderer) {
        if (!chartRenderer || !chartRenderer.allQuestions || chartRenderer.allQuestions.length === 0) {
            return null;
        }
        
        this.chartRenderer = chartRenderer;
        
        // 获取当前选中的列
        const selectedColumns = chartRenderer.selectedColumns;
        
        // 获取所有问题数据（已经过滤了汇总行）
        const allQuestions = chartRenderer.allQuestions;
        
        // 生成分析结果
        this.analysisResults = {
            summary: this.generateSummary(allQuestions, selectedColumns),
            questionAnalyses: this.generateQuestionAnalyses(allQuestions, selectedColumns)
        };
        
        return this.analysisResults;
    }
    
    // 生成总体摘要
    generateSummary(allQuestions, selectedColumns) {
        const totalQuestions = allQuestions.length;
        
        return {
            totalQuestions,
            selectedColumns: selectedColumns.length
        };
    }
    
    // 为每个问题生成详细的文字分析（合并同一题目的不同列）
    generateQuestionAnalyses(allQuestions, selectedColumns) {
        const analyses = [];
        
        // 为每个问题生成分析（合并所有选中的列）
        allQuestions.forEach(questionData => {
            const columnAnalyses = [];
            
            // 为每个选中的列生成分析
            selectedColumns.forEach(col => {
                // 提取该列的数据
                const values = [];
                Object.entries(questionData.options).forEach(([option, colData]) => {
                    if (colData[col] !== undefined) {
                        values.push({
                            option: option,
                            value: colData[col]
                        });
                    }
                });
                
                if (values.length === 0) return;
                
                // 生成该列的详细分析
                const analysis = this.analyzeQuestionColumn(col, values);
                if (analysis) {
                    columnAnalyses.push(analysis);
                }
            });
            
            // 生成多列对比分析（如果选择了多列）
            let columnComparison = null;
            let differenceConclusion = null;
            if (selectedColumns.length > 1) {
                columnComparison = this.generateColumnComparison(questionData.options, selectedColumns);
                // 为该题目生成差异程度分析结论
                differenceConclusion = this.generateQuestionDifferenceConclusion(columnComparison, questionData.question);
            }
            
            // 表中"平均分"行的各列数值（统计量，单独列出）
            const averages = questionData.averages
                ? selectedColumns
                    .filter(col => questionData.averages[col] !== undefined)
                    .map(col => ({ column: col, value: questionData.averages[col] }))
                : [];
            
            // 如果有分析结果，则添加到总列表
            if (columnAnalyses.length > 0 || averages.length > 0) {
                analyses.push({
                    question: questionData.question,
                    columnAnalyses: columnAnalyses,
                    columnComparison: columnComparison,
                    differenceConclusion: differenceConclusion, // 每个题目的差异程度分析结论
                    averages: averages,
                    averageLabel: questionData.averageLabel || '平均分'
                });
            }
        });
        
        return analyses;
    }

    // 为单个题目生成差异程度分析结论
    generateQuestionDifferenceConclusion(columnComparison, questionTitle) {
        if (!columnComparison || columnComparison.length === 0) {
            return null;
        }
        
        // 找出该题目中差异程度最大的几个
        const significantDifferences = columnComparison.filter(comp => comp.diff > 5);
        
        if (significantDifferences.length === 0) {
            return {
                hasSignificantDiff: false,
                conclusion: "该题目各列间差异较小，分布相对均匀。"
            };
        }
        
        // 统计该题目的差异情况
        const maxDiff = significantDifferences[0]; // 最大差异项
        const dominantColumns = new Map();
        
        significantDifferences.forEach(comp => {
            const dominantCol = comp.highest.column;
            dominantColumns.set(dominantCol, (dominantColumns.get(dominantCol) || 0) + 1);
        });
        
        // 找出该题目中最占优的列
        let mostDominantColumn = '';
        let maxDominanceCount = 0;
        dominantColumns.forEach((count, column) => {
            if (count > maxDominanceCount) {
                maxDominanceCount = count;
                mostDominantColumn = column;
            }
        });
        
        // 统计差异程度分布
        const diffStats = { '极大': 0, '较大': 0, '中等': 0 };
        significantDifferences.forEach(comp => {
            diffStats[comp.diffLevel]++;
        });
        
        // 按选项逐个生成分析结论
        const optionConclusions = [];
        
        significantDifferences.forEach(comp => {
            const optionName = this.escapeHtml(comp.option);
            const dominantColumn = this.escapeHtml(this.formatColumnName(comp.highest.column));
            const lowestColumn = this.escapeHtml(this.formatColumnName(comp.lowest.column));
            const diffValue = comp.diff;
            const diffLevel = comp.diffLevel;
            
            let optionConclusion = `选项<span class="font-bold text-orange-600 bg-orange-100 px-2 py-1 rounded">${optionName}</span>：<span class="font-bold text-green-600 bg-green-100 px-2 py-1 rounded">${dominantColumn}</span>占比最高，和<span class="font-bold text-blue-600 bg-blue-100 px-2 py-1 rounded">${lowestColumn}</span>差异`;
            
            if (diffLevel === '极大') {
                optionConclusion += `达到<span class="font-bold text-blue-700 bg-blue-100 px-2 py-1 rounded">${diffValue.toFixed(1)}</span>个百分点，差异程度极大。`;
            } else if (diffLevel === '较大') {
                optionConclusion += `为<span class="font-bold text-blue-700 bg-blue-100 px-2 py-1 rounded">${diffValue.toFixed(1)}</span>个百分点，差异程度较大。`;
            } else {
                optionConclusion += `为<span class="font-bold text-blue-700 bg-blue-100 px-2 py-1 rounded">${diffValue.toFixed(1)}</span>个百分点，存在中等程度差异。`;
            }
            
            optionConclusions.push(optionConclusion);
        });
        
        // 将所有选项分析结论用换行符连接
        const conclusion = optionConclusions.join('<br>');
        
        return {
            hasSignificantDiff: true,
            conclusion: conclusion,
            summary: {
                significantCount: significantDifferences.length,
                maxDiff: maxDiff,
                mostDominant: mostDominantColumn,
                dominanceCount: maxDominanceCount,
                diffStats: diffStats,
                diffOptions: significantDifferences.map(comp => comp.option)
            }
        };
    }
    
    // 生成多列对比分析
    generateColumnComparison(options, selectedColumns) {
        if (selectedColumns.length < 2) return null;
        
        const comparisons = [];
        
        // 遍历每个选项，对比不同列的占比
        Object.entries(options).forEach(([option, colData]) => {
            const columnValues = [];
            
            // 收集该选项在各列的数值
            selectedColumns.forEach(col => {
                if (colData[col] !== undefined) {
                    columnValues.push({
                        column: col,
                        value: colData[col]
                    });
                }
            });
            
            if (columnValues.length < 2) return;
            
            // 排序找出最高和最低
            const sorted = [...columnValues].sort((a, b) => b.value - a.value);
            const highest = sorted[0];
            const lowest = sorted[sorted.length - 1];
            const diff = highest.value - lowest.value;
            
            // 判断差异程度
            let diffLevel = '';
            let diffColor = '';
            if (diff > 20) {
                diffLevel = '极大';
                diffColor = 'blue';
            } else if (diff > 10) {
                diffLevel = '较大';
                diffColor = 'sky';
            } else if (diff > 5) {
                diffLevel = '中等';
                diffColor = 'cyan';
            } else {
                diffLevel = '较小';
                diffColor = 'green';
            }
            
            comparisons.push({
                option: option,
                highest: highest,
                lowest: lowest,
                diff: diff,
                diffLevel: diffLevel,
                diffColor: diffColor,
                allValues: sorted
            });
        });
        
        // 按差异从大到小排序
        comparisons.sort((a, b) => b.diff - a.diff);
        
        return comparisons;
    }
    
    // 分析单个问题的单个列
    analyzeQuestionColumn(column, values) {
        // 排序获取排名
        const sortedValues = [...values].sort((a, b) => b.value - a.value);
        
        // 为前三名添加排名标记
        sortedValues.forEach((item, index) => {
            if (index < 3) {
                item.rank = index + 1;
            }
        });
        
        // 计算统计指标
        const total = values.reduce((sum, v) => sum + v.value, 0);
        const avg = total / values.length;
        const max = sortedValues[0];
        const min = sortedValues[sortedValues.length - 1];
        
        // 生成文字分析
        const textAnalysis = this.generateTextAnalysis({
            column,
            sortedValues,
            avg,
            max,
            min,
            total
        });
        
        return {
            column,
            sortedValues,
            avg,
            max,
            min,
            textAnalysis,
            total
        };
    }
    
    // 生成文字分析
    generateTextAnalysis(data) {
        const {
            column,
            sortedValues,
            avg,
            max,
            min,
            total
        } = data;
        
        // 返回结构化的分析对象
        return {
            optionList: sortedValues,
            conclusion: this.generateConclusion(sortedValues, max, min, avg)
        };
    }
    
    // generateDimensionAnalysis 方法已删除，不再需要
    
    // 生成选项占比分析描述
    generateConclusion(sortedValues, max, min, avg) {
        const descriptions = [];
        
        // 分析最高占比选项
        if (sortedValues.length > 0) {
            const top1 = sortedValues[0];
            descriptions.push(`占比最高的是"${top1.option}"，达到${top1.value.toFixed(1)}%`);
            
            // 如果最高占比超过50%，说明是绝对优势
            if (top1.value > 50) {
                descriptions.push(`占据绝对优势地位`);
            } else if (top1.value > 30) {
                descriptions.push(`占据相对优势地位`);
            }
        }
        
        // 分析前三名的占比情况
        if (sortedValues.length >= 3) {
            const top3 = sortedValues.slice(0, 3);
            const top3Sum = top3.reduce((sum, opt) => sum + opt.value, 0);
            descriptions.push(`前三名选项合计占比${top3Sum.toFixed(1)}%`);
            
            if (top3Sum > 80) {
                descriptions.push(`呈现高度集中分布`);
            } else if (top3Sum > 60) {
                descriptions.push(`呈现相对集中分布`);
            } else {
                descriptions.push(`分布较为分散`);
            }
        }
        
        // 分析占比差异
        const range = max.value - min.value;
        if (range > 40) {
            descriptions.push(`最高与最低选项相差${range.toFixed(1)}个百分点，差异极为显著`);
        } else if (range > 25) {
            descriptions.push(`最高与最低选项相差${range.toFixed(1)}个百分点，差异较为明显`);
        } else if (range > 15) {
            descriptions.push(`最高与最低选项相差${range.toFixed(1)}个百分点，存在一定差异`);
        } else {
            descriptions.push(`各选项占比相对均衡，差异不大`);
        }
        
        // 分析平均值情况
        const aboveAvg = sortedValues.filter(v => v.value > avg).length;
        const belowAvg = sortedValues.filter(v => v.value < avg).length;
        if (aboveAvg < belowAvg) {
            descriptions.push(`少数选项占比高于平均值，呈现"头部效应"`);
        }
        
        return descriptions.join('，') + '。';
    }
    
    // 生成差异程度中等以上的简要结论
    generateSignificantDifferencesSummary(questionAnalyses) {
        const summary = {
            totalComparisons: 0,
            significantComparisons: [],
            dominantColumns: new Map(), // 记录各列占优次数
            maxDifferences: []
        };
        
        questionAnalyses.forEach(questionAnalysis => {
            if (questionAnalysis.columnComparison) {
                questionAnalysis.columnComparison.forEach(comp => {
                    summary.totalComparisons++;
                    
                    // 只关注差异程度中等以上的（>5个百分点）
                    if (comp.diff > 5) {
                        summary.significantComparisons.push({
                            question: questionAnalysis.question,
                            option: comp.option,
                            highest: comp.highest,
                            lowest: comp.lowest,
                            diff: comp.diff,
                            diffLevel: comp.diffLevel,
                            diffColor: comp.diffColor
                        });
                        
                        // 记录占优列
                        const dominantCol = comp.highest.column;
                        summary.dominantColumns.set(dominantCol, 
                            (summary.dominantColumns.get(dominantCol) || 0) + 1);
                        
                        // 记录最大差异
                        summary.maxDifferences.push(comp);
                    }
                });
            }
        });
        
        // 按差异程度从大到小排序
        summary.maxDifferences.sort((a, b) => b.diff - a.diff);
        
        return summary;
    }

    // 渲染简要结论
    renderBriefSummary(summary) {
        const container = document.getElementById('briefSummary');
        if (!container || summary.significantComparisons.length === 0) return;
        
        // 找出最占优的列
        let mostDominantColumn = '';
        let maxDominanceCount = 0;
        summary.dominantColumns.forEach((count, column) => {
            if (count > maxDominanceCount) {
                maxDominanceCount = count;
                mostDominantColumn = column;
            }
        });
        
        // 统计各差异程度
        const diffStats = {
            '极大': 0,
            '较大': 0,
            '中等': 0
        };
        
        summary.significantComparisons.forEach(comp => {
            diffStats[comp.diffLevel]++;
        });
        
        // 获取前3个最大差异的案例
        const top3Differences = summary.maxDifferences.slice(0, 3);
        
        const html = `
            <div class="bg-gradient-to-r from-blue-50 via-sky-50 to-cyan-50 rounded-2xl shadow-xl p-6 mb-6 border-2 border-blue-200">
                <div class="flex items-center mb-4">
                    <i class="fas fa-lightbulb text-4xl text-blue-600 mr-3"></i>
                    <h3 class="text-2xl font-bold text-gray-800">差异程度分析结论</h3>
                </div>
                
                <!-- 关键指标 -->
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
                    <div class="bg-white rounded-lg p-4 text-center shadow-md">
                        <div class="text-2xl font-bold text-blue-600">${summary.significantComparisons.length}</div>
                        <div class="text-sm text-gray-600">显著差异项</div>
                    </div>
                    <div class="bg-white rounded-lg p-4 text-center shadow-md">
                        <div class="text-2xl font-bold text-green-600">${mostDominantColumn}</div>
                        <div class="text-sm text-gray-600">最占优列 (${maxDominanceCount}次)</div>
                    </div>
                    <div class="bg-white rounded-lg p-4 text-center shadow-md">
                        <div class="text-2xl font-bold text-blue-700">${top3Differences[0]?.diff.toFixed(1) || 0}%</div>
                        <div class="text-sm text-gray-600">最大差异值</div>
                    </div>
                </div>
                
                <!-- 差异程度分布 -->
                <div class="bg-white rounded-lg p-4 mb-6 shadow-md">
                    <h4 class="font-bold text-gray-800 mb-3 flex items-center">
                        <i class="fas fa-chart-pie text-blue-600 mr-2"></i>
                        差异程度分布
                    </h4>
                    <div class="flex space-x-4">
                        <div class="flex items-center">
                            <div class="w-4 h-4 bg-blue-600 rounded mr-2"></div>
                            <span class="text-sm">极大 (${diffStats['极大']}项)</span>
                        </div>
                        <div class="flex items-center">
                            <div class="w-4 h-4 bg-sky-500 rounded mr-2"></div>
                            <span class="text-sm">较大 (${diffStats['较大']}项)</span>
                        </div>
                        <div class="flex items-center">
                            <div class="w-4 h-4 bg-yellow-500 rounded mr-2"></div>
                            <span class="text-sm">中等 (${diffStats['中等']}项)</span>
                        </div>
                    </div>
                </div>
                
                <!-- 最显著差异案例 -->
                ${top3Differences.length > 0 ? `
                    <div class="bg-white rounded-lg p-4 shadow-md">
                        <h4 class="font-bold text-gray-800 mb-3 flex items-center">
                            <i class="fas fa-trophy text-yellow-500 mr-2"></i>
                            最显著差异案例
                        </h4>
                        <div class="space-y-3">
                            ${top3Differences.map((diff, index) => {
                                const medalColors = ['🥇', '🥈', '🥉'];
                                const colorMap = {
                                    'blue': 'text-blue-700 bg-blue-50',
                                    'sky': 'text-sky-600 bg-sky-50',
                                    'cyan': 'text-cyan-600 bg-cyan-50'
                                };
                                return `
                                    <div class="border-l-4 border-${diff.diffColor === 'blue' ? 'blue' : diff.diffColor === 'sky' ? 'sky' : 'cyan'}-500 pl-4 py-2 bg-${colorMap[diff.diffColor].split(' ')[1]} rounded">
                                        <div class="flex items-center justify-between">
                                            <div class="flex items-center">
                                                <span class="text-xl mr-2">${medalColors[index]}</span>
                                                <div>
                                                    <div class="font-semibold text-gray-800">${this.escapeHtml(diff.question)}</div>
                                                    <div class="text-sm text-gray-600">
                                                        <i class="fas fa-tag mr-1"></i>${this.escapeHtml(diff.option)}
                                                    </div>
                                                </div>
                                            </div>
                                            <div class="text-right">
                                                <div class="text-lg font-bold text-${colorMap[diff.diffColor].split(' ')[0]}">${diff.diff.toFixed(1)}%</div>
                                                <div class="text-xs text-gray-500">${diff.diffLevel}差异</div>
                                            </div>
                                        </div>
                                        <div class="text-sm text-gray-700 mt-2">
                                            <i class="fas fa-arrow-up text-green-600 mr-1"></i>
                                            <span class="font-medium">${this.escapeHtml(this.formatColumnName(diff.highest.column))}</span>: 
                                            <span class="font-bold">${diff.highest.value.toFixed(1)}%</span>
                                            vs 
                                            <i class="fas fa-arrow-down text-blue-600 ml-2 mr-1"></i>
                                            <span class="font-medium">${this.escapeHtml(this.formatColumnName(diff.lowest.column))}</span>: 
                                            <span class="font-bold">${diff.lowest.value.toFixed(1)}%</span>
                                        </div>
                                    </div>
                                `;
                            }).join('')}
                        </div>
                    </div>
                ` : ''}
            </div>
        `;
        
        container.innerHTML = html;
    }
    
    // 设置搜索关键词
    setSearchKeyword(keyword) {
        this.searchKeyword = keyword;
    }
    
    // 渲染智能分析结果
    renderAnalysis(chartRenderer) {
        const analysis = this.analyzeChartData(chartRenderer);
        
        if (!analysis) {
            // 显示提示信息
            const summaryContainer = document.getElementById('intelligentSummary');
            if (summaryContainer) {
                summaryContainer.innerHTML = '<p class="text-sm">请先上传数据并在图表分析中选择列</p>';
            }
            
            const analysesContainer = document.getElementById('questionAnalyses');
            if (analysesContainer) {
                analysesContainer.innerHTML = '<p class="text-center text-gray-500 py-8">暂无分析数据</p>';
            }
            return;
        }
        
        // 渲染搜索框
        this.renderSearchBox();
        
        // 渲染摘要
        this.renderSummary(analysis.summary);
        
        // 移除总体简要结论，只保留每个题目的单独结论
        const briefSummaryContainer = document.getElementById('briefSummaryContainer');
        if (briefSummaryContainer) {
            briefSummaryContainer.innerHTML = '';
        }
        
        // 渲染问题分析
        this.renderQuestionAnalyses(analysis.questionAnalyses);
    }
    
    // 渲染搜索框
    renderSearchBox() {
        const container = document.getElementById('analysisSearchContainer');
        if (!container) return;
        
        const html = `
            <div class="bg-white rounded-xl shadow-lg p-4 mb-6">
                <div class="flex items-center space-x-3">
                    <div class="flex-1 relative">
                        <input 
                            type="text" 
                            id="analysisSearchInput" 
                            placeholder="搜索题目、列名或选项..." 
                            value="${this.escapeHtml(this.searchKeyword)}"
                            class="w-full px-4 py-3 pl-12 pr-12 border-2 border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all"
                        >
                        <i class="fas fa-search absolute left-4 top-1/2 transform -translate-y-1/2 text-gray-400 text-lg"></i>
                        ${this.searchKeyword ? `
                            <button 
                                onclick="app.clearAnalysisSearch()" 
                                class="absolute right-3 top-1/2 transform -translate-y-1/2 text-gray-400 hover:text-gray-600 transition-colors"
                                title="清空搜索"
                            >
                                <i class="fas fa-times-circle text-xl"></i>
                            </button>
                        ` : ''}
                    </div>
                    <button 
                        onclick="app.searchAnalysis(document.getElementById('analysisSearchInput').value)" 
                        class="px-6 py-3 bg-gradient-to-r from-blue-600 to-cyan-600 text-white font-semibold rounded-lg hover:from-blue-700 hover:to-cyan-700 transition-all duration-300 transform hover:scale-105 shadow-md"
                    >
                        <i class="fas fa-search mr-2"></i>搜索
                    </button>
                </div>
                ${this.searchKeyword ? `
                    <div class="mt-3 flex items-center justify-between text-sm">
                        <span class="text-gray-600">
                            <i class="fas fa-filter text-indigo-600 mr-1"></i>
                            当前搜索: <span class="font-semibold text-indigo-600">"${this.escapeHtml(this.searchKeyword)}"</span>
                        </span>
                        <button 
                            onclick="app.clearAnalysisSearch()" 
                            class="text-indigo-600 hover:text-indigo-800 font-medium transition-colors"
                        >
                            <i class="fas fa-times mr-1"></i>清除筛选
                        </button>
                    </div>
                ` : ''}
            </div>
        `;
        
        container.innerHTML = html;
        
        // 添加回车键搜索功能
        setTimeout(() => {
            const searchInput = document.getElementById('analysisSearchInput');
            if (searchInput) {
                searchInput.addEventListener('keypress', (e) => {
                    if (e.key === 'Enter') {
                        window.app.searchAnalysis(e.target.value);
                    }
                });
            }
        }, 100);
    }
    
    // 渲染摘要
    renderSummary(summary) {
        const container = document.getElementById('intelligentSummary');
        if (!container) return;
        
        const html = `
            <div class="grid grid-cols-2 md:grid-cols-2 gap-4">
                <div class="text-center">
                    <div class="text-3xl font-bold mb-1">${summary.totalQuestions}</div>
                    <div class="text-xs opacity-90">题目总数</div>
                </div>
                <div class="text-center">
                    <div class="text-3xl font-bold mb-1">${summary.selectedColumns}</div>
                    <div class="text-xs opacity-90">已选列数</div>
                </div>
            </div>
        `;
        
        container.innerHTML = html;
    }
    
    // 渲染问题分析（合并同一题目的不同列）
    renderQuestionAnalyses(analyses) {
        const container = document.getElementById('questionAnalyses');
        if (!container) return;
        
        if (analyses.length === 0) {
            container.innerHTML = '<p class="text-gray-500 text-center py-8">暂无分析数据</p>';
            return;
        }
        
        // 根据搜索关键词过滤分析结果
        let filteredAnalyses = analyses;
        if (this.searchKeyword && this.searchKeyword.trim() !== '') {
            const keyword = this.searchKeyword.toLowerCase();
            filteredAnalyses = analyses.filter(questionAnalysis => {
                // 搜索题目标题
                if (questionAnalysis.question.toLowerCase().includes(keyword)) {
                    return true;
                }
                // 搜索列名
                const hasMatchingColumn = questionAnalysis.columnAnalyses.some(colAnalysis => 
                    colAnalysis.column.toLowerCase().includes(keyword)
                );
                if (hasMatchingColumn) {
                    return true;
                }
                // 搜索选项名称
                const hasMatchingOption = questionAnalysis.columnAnalyses.some(colAnalysis =>
                    colAnalysis.textAnalysis.optionList.some(item =>
                        item.option.toLowerCase().includes(keyword)
                    )
                );
                return hasMatchingOption;
            });
        }
        
        // 如果搜索后没有结果
        if (filteredAnalyses.length === 0) {
            container.innerHTML = `
                <div class="text-center py-12">
                    <i class="fas fa-search text-6xl text-gray-300 mb-4"></i>
                    <p class="text-gray-500 text-lg">未找到包含"${this.escapeHtml(this.searchKeyword)}"的分析结果</p>
                    <p class="text-gray-400 text-sm mt-2">请尝试其他关键词</p>
                </div>
            `;
            return;
        }
        
        let html = '';
        
        filteredAnalyses.forEach((questionAnalysis, index) => {
            const colors = ['blue', 'sky', 'cyan', 'indigo', 'teal', 'slate', 'azure', 'cobalt'];
            const color = colors[index % colors.length];
            
            html += `
                <div class="bg-white rounded-2xl shadow-lg border-2 border-${color}-200 overflow-hidden hover:shadow-2xl transition-all duration-300">
                    <!-- 标题栏 -->
                    <div class="bg-gradient-to-r from-${color}-500 to-${color}-600 px-6 py-4">
                        <div class="flex items-start justify-between">
                            <div class="flex-1">
                                <h3 class="text-xl font-bold text-white leading-relaxed">
                                    ${this.escapeHtml(questionAnalysis.question)}
                                </h3>
                            </div>
                            <div class="ml-4">
                                <div class="bg-white bg-opacity-20 rounded-full p-3">
                                    <i class="fas fa-chart-bar text-2xl text-white"></i>
                                </div>
                            </div>
                        </div>
                    </div>
            `;
            
            // 平均分（表中的统计量）
            if (questionAnalysis.averages && questionAnalysis.averages.length > 0) {
                const avgs = questionAnalysis.averages;
                let avgConclusion = '';
                if (avgs.length > 1) {
                    const sorted = [...avgs].sort((a, b) => b.value - a.value);
                    const top = sorted[0];
                    const bottom = sorted[sorted.length - 1];
                    const gap = top.value - bottom.value;
                    avgConclusion = gap < 0.005
                        ? `<p class="text-sm text-gray-600 mt-3">所选各列的${this.escapeHtml(questionAnalysis.averageLabel)}基本相同。</p>`
                        : `<p class="text-sm text-gray-600 mt-3">${this.escapeHtml(this.formatAverageColumnName(top.column))}最高（${top.value.toFixed(2)}），${this.escapeHtml(this.formatAverageColumnName(bottom.column))}最低（${bottom.value.toFixed(2)}），相差 ${gap.toFixed(2)}。</p>`;
                }
                html += `
                    <div class="px-6 py-4 bg-slate-50 border-t-2 border-${color}-200">
                        <h4 class="text-base font-bold text-gray-800 mb-2 flex items-center">
                            <i class="fas fa-calculator text-${color}-600 mr-2"></i>${this.escapeHtml(questionAnalysis.averageLabel)}
                        </h4>
                        <div class="flex flex-wrap gap-2">
                            ${avgs.map(item => `
                                <span class="avg-chip">
                                    <span class="avg-name">${this.escapeHtml(this.formatAverageColumnName(item.column))}</span>
                                    <span class="avg-value">${item.value.toFixed(2)}</span>
                                </span>
                            `).join('')}
                        </div>
                        ${avgConclusion}
                    </div>
                `;
            }
            
            // 如果有差异程度分析结论，显示在多列对比分析之前
            if (questionAnalysis.differenceConclusion) {
                const diffConclusion = questionAnalysis.differenceConclusion;
                html += `
                    <!-- 该题目的差异程度分析结论 -->
                    <div class="px-6 py-5 bg-gradient-to-r from-blue-50 via-sky-50 to-cyan-50 border-t-2 border-blue-300">
                        <h4 class="text-lg font-bold text-gray-800 mb-4 flex items-center">
                            <i class="fas fa-lightbulb text-blue-600 mr-2"></i>
                            差异程度分析结论
                        </h4>
                        <div class="bg-white rounded-lg p-4 shadow-md">
                            <div class="flex items-start space-x-3">
                                <div class="flex-1">
                                    <p class="text-gray-700 leading-relaxed">${diffConclusion.conclusion}</p>
                                </div>
                            </div>
                        </div>
                    </div>
                `;
            }
            
            // 如果有多列对比分析，优先显示
            if (questionAnalysis.columnComparison && questionAnalysis.columnComparison.length > 0) {
                html += `
                    <!-- 多列对比分析 -->
                    <div class="px-6 py-5 bg-gradient-to-r from-${color}-50 via-white to-${color}-50 border-t-2 border-${color}-300">
                        <h4 class="text-lg font-bold text-gray-800 mb-4 flex items-center">
                            <i class="fas fa-exchange-alt text-${color}-600 mr-2"></i>
                            多列对比分析
                        </h4>
                        <div class="space-y-4">
                            ${questionAnalysis.columnComparison.map(comp => {
                                const diffColorMap = {
                                    'blue': 'blue-700',
                                    'sky': 'sky-600',
                                    'cyan': 'cyan-600',
                                    'green': 'green-600'
                                };
                                const diffBgMap = {
                                    'blue': 'blue-50',
                                    'sky': 'sky-50',
                                    'cyan': 'cyan-50',
                                    'green': 'green-50'
                                };
                                const diffIconMap = {
                                    'blue': 'fa-exclamation-triangle',
                                    'sky': 'fa-exclamation-circle',
                                    'cyan': 'fa-info-circle',
                                    'green': 'fa-check-circle'
                                };
                                
                                return `
                                    <div class="bg-${diffBgMap[comp.diffColor]} border-l-4 border-${diffColorMap[comp.diffColor]} rounded-lg p-4">
                                        <div class="flex items-start space-x-3">
                                            <i class="fas ${diffIconMap[comp.diffColor]} text-${diffColorMap[comp.diffColor]} text-xl mt-1"></i>
                                            <div class="flex-1">
                                                <div class="font-bold text-gray-800 mb-2">
                                                    ${this.escapeHtml(comp.option)}
                                                </div>
                                                <div class="text-sm text-gray-700 space-y-1">
                                                    <div class="flex items-center justify-between">
                                                        <span>
                                                            <i class="fas fa-arrow-up text-green-600 mr-1"></i>
                                                            最高: <span class="font-semibold text-${color}-700">${this.escapeHtml(this.formatColumnName(comp.highest.column))}</span>
                                                        </span>
                                                        <span class="font-bold text-green-600">${comp.highest.value.toFixed(1)}%</span>
                                                    </div>
                                                    <div class="flex items-center justify-between">
                                                        <span>
                                                            <i class="fas fa-arrow-down text-blue-600 mr-1"></i>
                                                            最低: <span class="font-semibold text-${color}-700">${this.escapeHtml(this.formatColumnName(comp.lowest.column))}</span>
                                                        </span>
                                                        <span class="font-bold text-blue-600">${comp.lowest.value.toFixed(1)}%</span>
                                                    </div>
                                                    <div class="flex items-center justify-between pt-2 border-t border-gray-300">
                                                        <span>
                                                            <i class="fas fa-chart-line text-${diffColorMap[comp.diffColor]} mr-1"></i>
                                                            差异程度: <span class="font-semibold text-${diffColorMap[comp.diffColor]}">${comp.diffLevel}</span>
                                                        </span>
                                                        <span class="font-bold text-${diffColorMap[comp.diffColor]}">${comp.diff.toFixed(1)}个百分点</span>
                                                    </div>
                                                </div>
                                                ${comp.allValues.length > 2 ? `
                                                    <div class="mt-3 pt-3 border-t border-gray-200">
                                                        <div class="text-xs text-gray-600">
                                                            <i class="fas fa-list mr-1"></i>完整排序：
                                                            ${comp.allValues.map((v, i) => `
                                                                <span class="inline-block mr-3 mt-1">
                                                                    <span class="font-semibold">${i + 1}.</span> ${this.escapeHtml(this.formatColumnName(v.column))}: 
                                                                    <span class="font-semibold text-${color}-600">${v.value.toFixed(1)}%</span>
                                                                </span>
                                                            `).join('')}
                                                        </div>
                                                    </div>
                                                ` : ''}
                                            </div>
                                        </div>
                                    </div>
                                `;
                            }).join('')}
                        </div>
                    </div>
                `;
            }
            
            // 为每个列生成分析内容
            questionAnalysis.columnAnalyses.forEach((colAnalysis, colIndex) => {
                const isLastColumn = colIndex === questionAnalysis.columnAnalyses.length - 1;
                
                html += `
                    <!-- 列标签 -->
                    <div class="px-6 py-3 bg-gradient-to-r from-${color}-100 to-${color}-50 border-t-2 border-${color}-300">
                        <div class="flex items-center space-x-2">
                            <i class="fas fa-tag text-${color}-600"></i>
                            <span class="font-bold text-${color}-800 text-lg">${this.escapeHtml(this.formatColumnName(colAnalysis.column))}</span>
                        </div>
                    </div>
                    
                    <!-- 选项占比 -->
                    <div class="px-6 py-5 bg-gradient-to-r from-${color}-50 to-white ${isLastColumn ? '' : 'border-b-2 border-' + color + '-200'}">
                        <h4 class="text-base font-bold text-gray-800 mb-3 flex items-center">
                            <i class="fas fa-list-ul text-${color}-600 mr-2"></i>
                            选项占比：
                        </h4>
                        <div class="space-y-2 ml-4">
                            ${colAnalysis.textAnalysis.optionList.map(item => {
                                let rankBadge = '';
                                if (item.rank === 1) {
                                    rankBadge = '<span class="inline-flex items-center justify-center w-6 h-6 bg-gradient-to-br from-yellow-400 to-yellow-500 text-white text-xs font-bold rounded-full mr-2 shadow-md">🥇</span>';
                                } else if (item.rank === 2) {
                                    rankBadge = '<span class="inline-flex items-center justify-center w-6 h-6 bg-gradient-to-br from-gray-300 to-gray-400 text-white text-xs font-bold rounded-full mr-2 shadow-md">🥈</span>';
                                } else if (item.rank === 3) {
                                    rankBadge = '<span class="inline-flex items-center justify-center w-6 h-6 bg-gradient-to-br from-orange-400 to-orange-500 text-white text-xs font-bold rounded-full mr-2 shadow-md">🥉</span>';
                                }
                                
                                return `
                                    <div class="flex items-center justify-between py-1">
                                        <div class="flex items-center flex-1">
                                            ${rankBadge}
                                            <span class="text-gray-700">${this.escapeHtml(item.option)}：</span>
                                        </div>
                                        <span class="font-semibold text-${color}-600">${item.value.toFixed(1)}%</span>
                                    </div>
                                `;
                            }).join('')}
                        </div>
                    </div>
                `;
            });
            
            html += `</div>`;
        });
        
        container.innerHTML = html;
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    // 平均分里的列名：去掉末尾的"百分比"
    formatAverageColumnName(columnName) {
        return this.formatColumnName(columnName).replace(/\s*-\s*百分比$/, '');
    }
    
    // 处理列名显示，将"参与人数-百分比"替换为"全国"，删除"参与人数-"、"整体-"和"整体 - "前缀
    formatColumnName(columnName) {
        if (!columnName) return '';
        
        // 如果列名是"参与人数-百分比"，替换为"全国"
        if (columnName === '参与人数-百分比') {
            return '全国';
        }
        
        // 删除"参与人数-"前缀（兼容旧数据）
        if (columnName.startsWith('参与人数-')) {
            return columnName.substring('参与人数-'.length);
        }
        
        // 删除"整体 - "前缀（带空格）
        if (columnName.startsWith('整体 - ')) {
            return columnName.substring('整体 - '.length);
        }
        
        // 删除"整体-"前缀（不带空格）
        if (columnName.startsWith('整体-')) {
            return columnName.substring('整体-'.length);
        }
        
        return columnName;
    }
}