export class ChartRenderer {
    constructor() {
        this.charts = {};
        this.selectedColumns = []; // 改为数组，支持多选
        this.availableColumns = []; // 可用的列（从第三列开始）
        this.currentChartType = 'barHorizontal'; // 当前图表类型：bar, line, pie, radar, area
        this.allQuestions = []; // 存储所有问题数据
        this.searchKeyword = ''; // 搜索关键词
        this.isDescending = false; // 是否降序排列
        this.mergedColumns = []; // 存储合并后的列 [{name: '合并列名', columns: ['列1', '列2']}]
        this.rawData = null; // 存储原始数据
        this.rawHeaders = null; // 存储原始表头
        this.mergedOptions = {}; // 存储每个问题的选项合并配置 {questionOrder: [{name: '合并选项名', options: ['选项1', '选项2'], hideOriginal: true}]}
        this.individualChartTypes = {}; // 存储每个图表的独立类型 {questionOrder: 'chartType'}
        this.chartColors = {}; // 存储每个图表的颜色配置 {questionOrder: {columnName: [color1, color2]}}
        this.chartGridSettings = {}; // 存储每个图表的网格线设置 {questionOrder: {showGrid: true, showAxisLine: true, showAxisTick: true, showAxisLabel: true, showNumericLabel: true}}
        this.recalculatedOptions = {}; // 存储每个问题的重新计算配置 {questionOrder: {selectedOptions: ['选项1', '选项2'], enabled: true}}
        this.trendChartTitles = {}; // 存储每个问题的趋势分析自定义标题 {questionOrder: 'customTitle'}
        this.expandedCategories = new Set(); // 存储展开的分类（一级菜单）
        this.activeCategory = null; // 当前激活的分类标签页
    }
    
    // 重置图表渲染器状态
    reset() {
        // 销毁所有图表实例
        Object.keys(this.charts).forEach(chartId => {
            if (this.charts[chartId]) {
                this.charts[chartId].dispose();
            }
        });
        
        // 重置所有状态
        this.charts = {};
        this.selectedColumns = [];
        this.availableColumns = [];
        this.allQuestions = [];
        this.searchKeyword = '';
        this.currentChartType = 'barHorizontal';
        this.isDescending = false;
        this.mergedColumns = [];
        this.rawData = null;
        this.rawHeaders = null;
        this.mergedOptions = {};
        this.individualChartTypes = {};
        this.chartColors = {};
        this.chartGridSettings = {};
        this.recalculatedOptions = {};
        this.trendChartTitles = {};
        this.expandedCategories = new Set();
        this.activeCategory = null;
    }
    
    // 初始化可用列
    initializeColumns(headers) {
        // 从第四列（索引3）开始的所有列
        this.availableColumns = headers.slice(3);
        // 默认选择第一个可用列（即原来的第四列）
        if (this.selectedColumns.length === 0 && this.availableColumns.length > 0) {
            this.selectedColumns = [this.availableColumns[0]];
        }
    }
    
    // 设置当前选择的列（支持多选）
    toggleColumn(columnName) {
        const index = this.selectedColumns.indexOf(columnName);
        if (index > -1) {
            // 如果已选中，则取消选中（但至少保留一个）
            if (this.selectedColumns.length > 1) {
                this.selectedColumns.splice(index, 1);
            }
        } else {
            // 如果未选中，则添加
            this.selectedColumns.push(columnName);
        }
    }
    
    // 检查列是否被选中
    isColumnSelected(columnName) {
        return this.selectedColumns.includes(columnName);
    }
    
    // 获取可用列列表
    getAvailableColumns() {
        return this.availableColumns;
    }
    
    // 设置图表类型
    setChartType(type) {
        this.currentChartType = type;
    }
    
    // 获取当前图表类型
    getChartType() {
        return this.currentChartType;
    }
    
    // 设置单个图表的类型
    setIndividualChartType(questionOrder, chartType) {
        this.individualChartTypes[questionOrder] = chartType;
    }
    
    // 获取单个图表的类型
    getIndividualChartType(questionOrder) {
        return this.individualChartTypes[questionOrder] || this.currentChartType;
    }
    
    // 重置单个图表类型为默认类型
    resetIndividualChartType(questionOrder) {
        if (this.individualChartTypes[questionOrder]) {
            delete this.individualChartTypes[questionOrder];
        }
    }
    
    // 获取所有图表的类型状态（用于调试）
    getAllChartTypes() {
        return {
            default: this.currentChartType,
            individual: { ...this.individualChartTypes }
        };
    }
    
    // 获取图表类型的中文名称
    getChartTypeName(chartType) {
        const typeNames = {
            'bar': '柱状图',
            'barHorizontal': '条形图',
            'line': '折线图',
            'pie': '饼图',
            'area': '面积图',
            'radar': '雷达图'
        };
        return typeNames[chartType] || '条形图';
    }
    
    // 切换降序排列
    toggleDescending() {
        this.isDescending = !this.isDescending;
    }
    
    // 获取降序排列状态
    getDescending() {
        return this.isDescending;
    }
    
    // 渲染列选择选项卡（改为复选框模式，支持一级菜单和二级菜单）
    renderColumnTabs(container) {
        if (!container || this.availableColumns.length === 0) return;
        
        // 对列进行分类
        const categorizedColumns = this.categorizeColumns(this.availableColumns);
        
        let html = `
            <div class="bg-white rounded-lg shadow-md p-4 mb-6">
                <div class="flex items-center justify-between mb-3">
                    <h3 class="text-lg font-bold text-gray-800">
                        <i class="fas fa-columns mr-2 text-blue-600"></i>选择数据列进行对比
                    </h3>
                    <div class="flex items-center space-x-2">
                        <button onclick="app.mergeSelectedColumns()" 
                                class="px-4 py-2 bg-gradient-to-r from-blue-600 to-cyan-600 text-white rounded-lg hover:from-blue-700 hover:to-cyan-700 transition-all duration-300 flex items-center space-x-2 shadow-md hover:shadow-lg transform hover:scale-105">
                            <i class="fas fa-object-group"></i>
                            <span>合并选中列</span>
                        </button>
                        <button onclick="app.clearColumnSelection()" 
                                class="px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-all duration-300 flex items-center space-x-2 shadow-md hover:shadow-lg">
                            <i class="fas fa-times-circle"></i>
                            <span>清空选项</span>
                        </button>
                    </div>
                </div>
        `;
        
        // 渲染分类菜单（横向标签页布局）
        if (Object.keys(categorizedColumns).length > 0) {
            const categories = Object.keys(categorizedColumns);
            const firstCategory = (this.activeCategory && categorizedColumns[this.activeCategory]) ? this.activeCategory : categories[0];
            
            // 一级菜单：横向标签页
            html += `
                <div class="mb-4">
                    <div class="flex flex-wrap gap-2 border-b-2 border-gray-200 pb-3">
            `;
            
            categories.forEach(category => {
                const columns = categorizedColumns[category];
                const isActive = category === firstCategory;
                
                html += `
                    <button onclick="app.switchCategory('${this.escapeHtml(category)}')" 
                            class="category-tab-btn ${isActive ? 'active' : ''}" 
                            data-category="${this.escapeHtml(category)}">
                        <i class="fas fa-folder${isActive ? '-open' : ''} mr-2"></i>
                        <span class="font-bold">${this.escapeHtml(category)}</span>
                        <span class="ml-2 text-xs opacity-75">(${columns.length})</span>
                    </button>
                `;
            });
            
            html += `
                    </div>
                </div>
            `;
            
            // 二级菜单：当前选中分类的列
            html += `<div class="category-content-container">`;
            
            categories.forEach((category, categoryIndex) => {
                const columns = categorizedColumns[category];
                const isActive = category === firstCategory;
                const categoryId = `category-content-${categoryIndex}`;
                
                html += `
                    <div id="${categoryId}" class="category-content ${isActive ? 'active' : 'hidden'}">
                        <div class="flex flex-wrap gap-2">
                `;
                
                columns.forEach(column => {
                    const isSelected = this.isColumnSelected(column);
                    html += `
                        <button class="column-tab-btn ${isSelected ? 'active' : ''}" 
                                data-column="${this.escapeHtml(column)}"
                                onclick="app.toggleColumn('${this.escapeHtml(column)}')">
                            <i class="fas ${isSelected ? 'fa-check-square' : 'fa-square'} mr-1"></i>${this.escapeHtml(this.formatColumnName(column))}
                        </button>
                    `;
                });
                
                html += `
                        </div>
                    </div>
                `;
            });
            
            html += `</div>`;
        }
        
        // 显示合并后的列
        if (this.mergedColumns.length > 0) {
            html += `
                <div class="mt-4 border border-purple-200 rounded-lg overflow-hidden">
                    <div class="px-4 py-3 bg-gradient-to-r from-purple-50 to-pink-50">
                        <h4 class="font-bold text-purple-800 flex items-center">
                            <i class="fas fa-object-group mr-2"></i>合并列
                            <span class="text-xs text-gray-500 ml-2">(${this.mergedColumns.length}列)</span>
                        </h4>
                    </div>
                    <div class="p-3 bg-gray-50">
                        <div class="flex flex-wrap gap-2">
            `;
            
            this.mergedColumns.forEach((merged, index) => {
                const isActive = this.isColumnSelected(merged.name);
                html += `
                    <button class="column-tab-btn ${isActive ? 'active' : ''} bg-gradient-to-r from-purple-100 to-pink-100 border-2 border-purple-400" 
                            data-column="${this.escapeHtml(merged.name)}"
                            onclick="app.toggleColumn('${this.escapeHtml(merged.name)}')">
                        <i class="fas ${isActive ? 'fa-check-square' : 'fa-square'} mr-1"></i>
                        <i class="fas fa-object-group mr-1 text-purple-600"></i>${this.escapeHtml(merged.name)}
                        <button onclick="event.stopPropagation(); app.deleteMergedColumn('${this.escapeHtml(merged.name)}')" 
                                class="ml-2 text-red-500 hover:text-red-700">
                            <i class="fas fa-times-circle"></i>
                        </button>
                    </button>
                `;
            });
            
            html += `
                        </div>
                        <div class="mt-3 p-2 bg-white rounded border border-purple-200">
                            <h5 class="text-xs font-bold text-purple-700 mb-1">合并详情:</h5>
            `;
            
            this.mergedColumns.forEach(merged => {
                html += `
                    <div class="text-xs text-gray-700 mb-1">
                        <span class="font-semibold text-purple-600">${this.escapeHtml(merged.name)}</span> = 
                        ${merged.columns.map(c => this.escapeHtml(c)).join(' + ')}
                    </div>
                `;
            });
            
            html += `
                        </div>
                    </div>
                </div>
            `;
        }
        
        html += `
                <p class="text-sm text-gray-500 mt-3">
                    <i class="fas fa-info-circle mr-1"></i>已选择 <span class="font-semibold text-blue-600">${this.selectedColumns.length}</span> 列: 
                    <span class="font-semibold text-blue-600">${this.selectedColumns.map(c => this.escapeHtml(this.formatColumnName(c))).join(', ')}</span>
                </p>
                <p class="text-xs text-gray-400 mt-1">
                    <i class="fas fa-lightbulb mr-1"></i>提示: 点击列名可多选/取消，至少选择一列。选择多列后点击"合并选中列"可将数据相加
                </p>
            </div>
        `;
        
        container.innerHTML = html;
    }
    
    // 对列进行分类（一级菜单）：按列名里的维度前缀（"维度 - 档位"的前半段）自动归组，没有前缀的按关键词兜底
    categorizeColumns(columns) {
        const categories = {};
        
        columns.forEach(column => {
            const prefix = this.getColumnPrefix(column);
            let category;
            if (prefix) {
                category = this.categorizeByKeyword(prefix) === '整体' ? '整体' : prefix;
            } else {
                category = this.categorizeByKeyword(column);
            }
            
            if (!categories[category]) {
                categories[category] = [];
            }
            categories[category].push(column);
        });
        
        // "整体"放最前，"其他"放最后，其余按列在表中出现的顺序
        const sortedCategories = {};
        if (categories['整体']) {
            sortedCategories['整体'] = categories['整体'];
        }
        Object.keys(categories).forEach(cat => {
            if (cat !== '整体' && cat !== '其他') {
                sortedCategories[cat] = categories[cat];
            }
        });
        if (categories['其他']) {
            sortedCategories['其他'] = categories['其他'];
        }
        
        return sortedCategories;
    }
    
    // 渲染图表类型选择选项卡
    renderChartTypeTabs(container) {
        if (!container) return;
        
        const chartTypes = [
            { type: 'barHorizontal', name: '条形图', icon: 'fa-chart-bar' },
            { type: 'bar', name: '柱状图', icon: 'fa-chart-column' },
            { type: 'line', name: '折线图', icon: 'fa-chart-line' },
            { type: 'pie', name: '饼图', icon: 'fa-chart-pie' },
            { type: 'area', name: '面积图', icon: 'fa-chart-area' },
            { type: 'radar', name: '雷达图', icon: 'fa-spider' }
        ];
        
        let html = `
            <div class="bg-white rounded-lg shadow-md p-4 mb-6">
                <h3 class="text-lg font-bold text-gray-800 mb-3">
                    <i class="fas fa-chart-line mr-2 text-blue-600"></i>选择图表类型
                </h3>
                <div class="flex flex-wrap gap-2">
        `;
        
        chartTypes.forEach(chartType => {
            const isActive = this.currentChartType === chartType.type;
            html += `
                <button class="chart-type-btn ${isActive ? 'active' : ''}" 
                        data-chart-type="${chartType.type}"
                        onclick="app.selectChartType('${chartType.type}')">
                    <i class="fas ${chartType.icon} mr-2"></i>${chartType.name}
                </button>
            `;
        });
        
        html += `
                </div>
                <div class="flex items-center justify-between mt-4 pt-3 border-t border-gray-200">
                    <p class="text-sm text-gray-500">
                        <i class="fas fa-info-circle mr-1"></i>当前图表类型: 
                        <span class="font-semibold text-blue-600">${chartTypes.find(t => t.type === this.currentChartType)?.name || '柱状图'}</span>
                    </p>
                    <div class="flex items-center space-x-2">
                        <button onclick="app.toggleDescending()" 
                                class="px-4 py-2 ${this.isDescending ? 'bg-gradient-to-r from-blue-600 to-cyan-600 text-white' : 'bg-gray-200 text-gray-700'} rounded-lg hover:shadow-md transition-all duration-300 flex items-center space-x-2 font-semibold">
                            <i class="fas fa-sort-amount-down"></i>
                            <span>${this.isDescending ? '降序排列' : '原始顺序'}</span>
                        </button>
                    </div>
                </div>
            </div>
        `;
        
        container.innerHTML = html;
    }
    
    // 渲染搜索框
    renderSearchBox(container) {
        if (!container) return;
        
        let html = `
            <div class="bg-white rounded-lg shadow-md p-4 mb-6">
                <div class="flex items-center space-x-3">
                    <div class="flex-1 relative">
                        <input type="text" 
                               id="chartSearchInput" 
                               placeholder="搜索题目关键词..." 
                               value="${this.escapeHtml(this.searchKeyword)}"
                               class="w-full px-4 py-3 pl-12 border-2 border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all">
                        <i class="fas fa-search absolute left-4 top-1/2 transform -translate-y-1/2 text-gray-400 text-lg"></i>
                    </div>
                    <button onclick="app.clearChartSearch()" 
                            class="px-4 py-3 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-all duration-300 flex items-center space-x-2">
                        <i class="fas fa-times"></i>
                        <span>清空</span>
                    </button>
                </div>
                <p class="text-xs text-gray-500 mt-2">
                    <i class="fas fa-info-circle mr-1"></i>输入关键词可快速筛选题目图表（按回车键搜索）
                </p>
            </div>
        `;
        
        container.innerHTML = html;
        
        // 添加事件监听器（使用防抖）
        setTimeout(() => {
            const searchInput = document.getElementById('chartSearchInput');
            if (searchInput) {
                let debounceTimer;
                
                // 移除旧的事件监听器（如果存在）
                const newSearchInput = searchInput.cloneNode(true);
                searchInput.parentNode.replaceChild(newSearchInput, searchInput);
                
                // 添加新的事件监听器
                newSearchInput.addEventListener('input', (e) => {
                    // 更新内部状态但不重新渲染
                    this.searchKeyword = e.target.value;
                });
                
                newSearchInput.addEventListener('keyup', (e) => {
                    clearTimeout(debounceTimer);
                    debounceTimer = setTimeout(() => {
                        if (window.app) {
                            window.app.searchCharts(e.target.value);
                        }
                    }, 500); // 500ms防抖延迟
                });
                
                // 按回车键立即搜索
                newSearchInput.addEventListener('keydown', (e) => {
                    if (e.key === 'Enter') {
                        e.preventDefault(); // 阻止默认行为
                        clearTimeout(debounceTimer);
                        if (window.app) {
                            window.app.searchCharts(e.target.value);
                        }
                    }
                });
            }
        }, 0);
    }
    
    // 设置搜索关键词
    setSearchKeyword(keyword) {
        this.searchKeyword = keyword.trim();
    }
    
    // 获取搜索关键词
    getSearchKeyword() {
        return this.searchKeyword;
    }
    
    // 过滤问题列表
    filterQuestions(questions) {
        if (!this.searchKeyword) {
            return questions;
        }
        
        const keyword = this.searchKeyword.toLowerCase();
        return questions.filter(q => {
            return q.question.toLowerCase().includes(keyword);
        });
    }
    
    renderAllCharts(data, headers) {
        if (!data || data.length === 0) return;
        
        // 保存原始数据和表头
        this.rawData = data;
        this.rawHeaders = headers;
        
        // 初始化可用列
        this.initializeColumns(headers);
        
        // 确保至少有一列被选中
        if (this.selectedColumns.length === 0) {
            console.error('没有选择有效的数据列');
            return;
        }
        
        // 处理合并列：为每个合并列计算数据
        let processedData = data;
        this.mergedColumns.forEach(merged => {
            processedData = this.calculateMergedColumnData(processedData, merged.name);
        });
        
        // 使用第一列作为问题列，第二列作为选项列，选中的列作为数值列
        const questionColumn = headers[0];
        const optionColumn = headers[1];
        
        console.log('当前选择的列:', this.selectedColumns); // 调试信息
        
        if (questionColumn && optionColumn && this.selectedColumns.length > 0) {
            this.renderChartsForEachQuestion(processedData, questionColumn, optionColumn, this.selectedColumns);
        }
    }
    
    // 为每个问题生成独立的图表（支持多列对比）
    renderChartsForEachQuestion(data, questionColumn, optionColumn, percentColumns) {
        // 统计每个问题的选项分布（支持多列数据）
        const questionOrderMap = new Map();
        let questionOrder = 0;
        
        data.forEach(row => {
            const question = row[questionColumn];
            const option = row[optionColumn];

            // "总体"行和"平均分"行按整格精确匹配识别（去空格、不分大小写）
            const isTotalRow = this.isTotalOption(option);
            const isAverageRow = !isTotalRow && this.isAverageOption(option);

            if (question && question !== '') {
                // 记录题目首次出现的顺序
                if (!questionOrderMap.has(question)) {
                    questionOrderMap.set(question, {
                        order: questionOrder++,
                        options: {},
                        optionOrder: [], // 记录选项出现的顺序
                        totalPeople: {}, // 记录每列的总人数
                        averages: {}, // 记录每列的平均分（统计量，不作为选项绘制）
                        averageLabel: ''
                    });
                }

                // 如果是"总体"行，记录总人数
                if (isTotalRow) {
                    percentColumns.forEach(colName => {
                        let numValue = this.resolveTotalCount(row, colName);

                        // 检查是否是合并列
                        const sources = this.getMergedColumnSources(colName);
                        if (sources && sources.length > 0) {
                            // 如果是合并列，总人数应该是各个源列的总人数相加
                            numValue = 0;
                            sources.forEach(sourceCol => {
                                numValue += this.resolveTotalCount(row, sourceCol);
                            });
                        }

                        questionOrderMap.get(question).totalPeople[colName] = numValue;
                    });
                    return; // 跳过"总体"行，不作为选项显示
                }

                // 如果是"平均分"行，记录各列平均分，不作为选项显示
                if (isAverageRow) {
                    const entry = questionOrderMap.get(question);
                    entry.averageLabel = String(option).trim();
                    percentColumns.forEach(colName => {
                        const value = this.parseNumber(row[colName]);
                        if (value !== null) {
                            entry.averages[colName] = value;
                        }
                    });
                    return;
                }
                
                // 处理普通选项行
                if (option && option !== '') {
                    // 为每个选中的列读取数据
                    if (!questionOrderMap.get(question).options[option]) {
                        questionOrderMap.get(question).options[option] = {};
                        // 记录选项首次出现的顺序
                        questionOrderMap.get(question).optionOrder.push(option);
                    }
                    
                    percentColumns.forEach(colName => {
                        const percentValue = row[colName];
                        let numValue = 0;
                        if (percentValue !== undefined && percentValue !== null && percentValue !== '') {
                            const strValue = String(percentValue).replace('%', '').trim();
                            numValue = parseFloat(strValue);
                            if (isNaN(numValue)) {
                                numValue = 0;
                            }
                        }
                        questionOrderMap.get(question).options[option][colName] = numValue;
                        
                        // 如果是合并列，同时保存详细信息
                        const detailsKey = `__${colName}_details__`;
                        if (row[detailsKey]) {
                            questionOrderMap.get(question).options[option][detailsKey] = row[detailsKey];
                        }
                    });
                }
            }
        });
        
        // 获取所有问题，按原始顺序排列
        this.allQuestions = Array.from(questionOrderMap.entries())
            .map(([question, data]) => ({
                question,
                order: data.order,
                options: data.options,
                optionOrder: data.optionOrder, // 保存选项顺序
                totalPeople: data.totalPeople, // 保存总人数信息
                averages: Object.keys(data.averages).length > 0 ? data.averages : null,
                averageLabel: data.averageLabel || '平均分'
            }))
            .filter(q => Object.keys(q.options).length > 0 || q.averages)
            .sort((a, b) => a.order - b.order);
        
        // 根据搜索关键词过滤问题
        const filteredQuestions = this.filterQuestions(this.allQuestions);
        
        // 清空现有图表容器
        const chartsContainer = document.getElementById('chartsContent');
        if (!chartsContainer) return;
        
        // 销毁所有现有图表
        Object.values(this.charts).forEach(chart => {
            if (chart) chart.dispose();
        });
        this.charts = {};
        
        // 检查搜索框是否已存在，如果不存在则创建
        let searchContainer = document.getElementById('chartSearchContainer');
        if (!searchContainer) {
            searchContainer = document.createElement('div');
            searchContainer.id = 'chartSearchContainer';
            this.renderSearchBox(searchContainer);
            chartsContainer.innerHTML = '';
            chartsContainer.appendChild(searchContainer);
        }
        
        // 检查图表内容容器是否已存在，如果不存在则创建
        let chartsContentInner = document.getElementById('chartsContentInner');
        if (!chartsContentInner) {
            chartsContentInner = document.createElement('div');
            chartsContentInner.id = 'chartsContentInner';
            chartsContainer.appendChild(chartsContentInner);
        }
        
        // 创建标题说明区域和图表容器结构
        let html = `
            <div class="bg-white rounded-lg shadow-lg p-6 mb-6">
                <div class="flex items-start justify-between mb-2">
                    <div class="flex-1">
                        <h3 class="text-xl font-bold text-gray-800 mb-2">
                            <i class="fas fa-chart-bar mr-2 text-indigo-600"></i>所有题目图表分析（多列对比）
                        </h3>
                        <p class="text-sm text-gray-600 mb-2">
                            <i class="fas fa-info-circle mr-1"></i>共 ${this.allQuestions.length} 道题目，当前显示 <span class="font-semibold text-indigo-600">${filteredQuestions.length}</span> 道题目
                        </p>
                        <p class="text-xs text-gray-500">
                            <i class="fas fa-filter mr-1"></i>"总体"行记为总人数，"平均分"行单独显示在图下方，均不作为选项绘制 | 当前对比列数: <span class="font-semibold text-indigo-600">${percentColumns.length}</span>
                        </p>
                    </div>
                    <button onclick="app.openMergeChartModal()" 
                            class="px-4 py-2 bg-gradient-to-r from-blue-600 to-cyan-600 text-white rounded-lg hover:from-blue-700 hover:to-cyan-700 transition-all duration-300 flex items-center space-x-2 font-semibold shadow-md hover:shadow-lg transform hover:scale-105 flex-shrink-0">
                        <i class="fas fa-chart-line"></i>
                        <span>打分题分析</span>
                    </button>
                </div>
            </div>
        `;
        
        if (filteredQuestions.length === 0) {
            html += `
                <div class="bg-white rounded-lg shadow-lg p-12 text-center">
                    <i class="fas fa-search text-6xl text-gray-300 mb-4"></i>
                    <p class="text-xl text-gray-500 font-semibold mb-2">未找到匹配的题目</p>
                    <p class="text-sm text-gray-400">请尝试其他关键词或清空搜索</p>
                </div>
            `;
        } else {
            html += '<div class="grid grid-cols-1 lg:grid-cols-2 gap-6">';
            
            filteredQuestions.forEach((q, index) => {
                const chartId = `question-chart-${q.order}`;
                // 获取当前问题的图表类型
                const currentChartType = this.getIndividualChartType(q.order);

                // 只有总体行和平均分行、没有选项行的题（如取值很多的数值填空题）：只画各分组平均值对比
                if (this.isAverageOnlyQuestion(q)) {
                    html += `
                    <div class="bg-white rounded-lg shadow-lg p-6 avg-only-card">
                        <div class="chart-scroll"><div id="${chartId}" class="chart-container"></div></div>
                        <div class="flex justify-center items-center mt-4">
                            <button class="px-3 py-1.5 bg-gradient-to-r from-blue-600 to-cyan-600 text-white text-sm rounded-md hover:from-blue-700 hover:to-cyan-700 transition-all duration-300 shadow-sm hover:shadow-md flex items-center space-x-1.5"
                                    onclick="app.downloadChart('${chartId}', '${this.escapeHtml(q.question)}')">
                                <i class="fas fa-download text-xs"></i>
                                <span>下载图表</span>
                            </button>
                        </div>
                    </div>
                    `;
                    return;
                }

                html += `
                    <div class="bg-white rounded-lg shadow-lg p-6">
                        <div class="chart-scroll"><div id="${chartId}" class="chart-container"></div></div>
                        ${q.averages ? `<div id="avg-compare-${q.order}" class="avg-compare"></div>` : ''}

                        <!-- 图表控制面板 -->
                        <div class="space-y-3 mt-4">
                            <!-- 第一行：操作按钮 -->
                            <div class="flex justify-center items-center space-x-2 flex-wrap gap-2">
                                <!-- 趋势分析按钮（蓝色系） -->
                                <button class="px-3 py-1.5 bg-gradient-to-r from-blue-600 to-cyan-600 text-white text-sm rounded-md hover:from-blue-700 hover:to-cyan-700 transition-all duration-300 shadow-sm hover:shadow-md flex items-center space-x-1.5 transform hover:scale-105" 
                                        onclick="app.openOptionTrendModal(${q.order})">
                                    <i class="fas fa-chart-line text-xs"></i>
                                    <span>趋势分析</span>
                                </button>
                                
                                <!-- 其他操作按钮 -->
                                <button class="px-3 py-1.5 bg-gradient-to-r from-blue-500 to-cyan-600 text-white text-sm rounded-md hover:from-blue-600 hover:to-cyan-700 transition-all duration-300 shadow-sm hover:shadow-md flex items-center space-x-1.5 transform hover:scale-105" 
                                        onclick="app.openColorPickerModal(${q.order})">
                                    <i class="fas fa-palette text-xs"></i>
                                    <span>颜色设置</span>
                                </button>
                                <button class="px-3 py-1.5 bg-gradient-to-r from-blue-500 to-sky-600 text-white text-sm rounded-md hover:from-blue-600 hover:to-sky-700 transition-all duration-300 shadow-sm hover:shadow-md flex items-center space-x-1.5 transform hover:scale-105" 
                                        onclick="app.openOptionMergeModal(${q.order})">
                                    <i class="fas fa-layer-group text-xs"></i>
                                    <span>选项合并</span>
                                </button>
                                <button class="px-3 py-1.5 bg-gradient-to-r from-blue-500 to-cyan-600 text-white text-sm rounded-md hover:from-blue-600 hover:to-cyan-700 transition-all duration-300 shadow-sm hover:shadow-md flex items-center space-x-1.5 transform hover:scale-105" 
                                        onclick="app.openRecalculateModal(${q.order})">
                                    <i class="fas fa-sync-alt text-xs"></i>
                                    <span>Rebase</span>
                                </button>
                                <button class="px-3 py-1.5 bg-gradient-to-r from-blue-600 to-cyan-600 text-white text-sm rounded-md hover:from-blue-700 hover:to-cyan-700 transition-all duration-300 shadow-sm hover:shadow-md flex items-center space-x-1.5 transform hover:scale-105" 
                                        onclick="app.downloadChart('${chartId}', '${this.escapeHtml(q.question)}')">
                                    <i class="fas fa-download text-xs"></i>
                                    <span>下载图表</span>
                                </button>
                            </div>
                            
                            <!-- 第二行：图表类型选择器、网格线和坐标轴控制 -->
                            <div id="gridControls-${q.order}" class="flex justify-center items-center space-x-3 flex-wrap gap-2">
                                <!-- 图表类型选择器（始终显示） -->
                                <div class="bg-gradient-to-r from-gray-50 to-sky-50 rounded-lg p-2">
                                    <div class="flex items-center space-x-2">
                                        <span class="text-xs font-semibold text-gray-700 whitespace-nowrap">
                                            图表类型
                                        </span>
                                        <div class="relative">
                                            <select id="chartTypeSelect-${q.order}" 
                                                    class="appearance-none bg-white border-2 border-blue-300 rounded-lg px-3 py-1.5 pr-8 text-xs font-medium text-gray-700 focus:ring-2 focus:ring-blue-500 focus:border-blue-500 cursor-pointer hover:border-blue-400 transition-all duration-300"
                                                    onchange="app.switchIndividualChartType(${q.order}, this.value)">
                                                <option value="barHorizontal" ${currentChartType === 'barHorizontal' ? 'selected' : ''}>
                                                    条形图
                                                </option>
                                                <option value="bar" ${currentChartType === 'bar' ? 'selected' : ''}>
                                                    柱状图
                                                </option>
                                                <option value="line" ${currentChartType === 'line' ? 'selected' : ''}>
                                                    折线图
                                                </option>
                                                <option value="pie" ${currentChartType === 'pie' ? 'selected' : ''}>
                                                    饼图
                                                </option>
                                                <option value="area" ${currentChartType === 'area' ? 'selected' : ''}>
                                                    面积图
                                                </option>
                                                <option value="radar" ${currentChartType === 'radar' ? 'selected' : ''}>
                                                    雷达图
                                                </option>
                                            </select>
                                            <div class="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-gray-700">
                                                <span class="text-xs">▼</span>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- 网格线和坐标轴控制（仅在柱状图、条形图、折线图、面积图时显示） -->
                                <div id="axisControls-${q.order}" class="flex items-center space-x-3 ${(currentChartType === 'bar' || currentChartType === 'barHorizontal' || currentChartType === 'line' || currentChartType === 'area') ? '' : 'hidden'}">
                                    <label class="flex items-center space-x-2 px-3 py-1.5 bg-gray-50 rounded-lg cursor-pointer hover:bg-gray-100 transition-colors">
                                        <input type="checkbox" 
                                               id="showGrid-${q.order}" 
                                               checked
                                               onchange="app.toggleGridLines(${q.order}, this.checked)"
                                               class="w-4 h-4 text-blue-600 rounded focus:ring-2 focus:ring-blue-500">
                                        <span class="text-xs font-medium text-gray-700">显示网格线</span>
                                    </label>
                                    
                                    <label class="flex items-center space-x-2 px-3 py-1.5 bg-gray-50 rounded-lg cursor-pointer hover:bg-gray-100 transition-colors">
                                        <input type="checkbox" 
                                               id="showAxisLabel-${q.order}" 
                                               checked
                                               onchange="app.toggleAxisLabels(${q.order}, this.checked)"
                                               class="w-4 h-4 text-blue-600 rounded focus:ring-2 focus:ring-blue-500">
                                        <span class="text-xs font-medium text-gray-700">显示坐标轴</span>
                                    </label>
                                </div>
                            </div>
                        </div>
                    </div>
                `;
            });
            
            html += '</div>';
        }
        
        // 只更新图表内容区域，不影响搜索框
        chartsContentInner.innerHTML = html;
        
        // 为每个问题渲染图表
        filteredQuestions.forEach((q, index) => {
            const chartId = `question-chart-${q.order}`;
            this.renderSingleQuestionChart(chartId, q, percentColumns);
        });
    }
    
    // 下载图表为图片
    downloadChart(chartId, fileName) {
        const chart = this.charts[chartId];
        if (!chart) {
            console.error('图表不存在:', chartId);
            if (window.app && window.app.showNotification) {
                window.app.showNotification('图表不存在，请重试', 'error');
            }
            return;
        }
        
        try {
            // 获取图表的DataURL
            const url = chart.getDataURL({
                type: 'png',
                pixelRatio: 2, // 提高清晰度
                backgroundColor: '#fff'
            });
            
            // 在新标签页打开图片
            const newWindow = window.open();
            if (newWindow) {
                newWindow.document.write(`
                    <!DOCTYPE html>
                    <html>
                    <head>
                        <title>${fileName}</title>
                        <style>
                            body {
                                margin: 0;
                                padding: 20px;
                                display: flex;
                                justify-content: center;
                                align-items: center;
                                min-height: 100vh;
                                background: #f5f5f5;
                            }
                            img {
                                max-width: 100%;
                                height: auto;
                                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                                background: white;
                            }
                        </style>
                    </head>
                    <body>
                        <img src="${url}" alt="${fileName}">
                    </body>
                    </html>
                `);
                newWindow.document.close();
                
                // 提示用户
                if (window.app && window.app.showNotification) {
                    window.app.showNotification('图表已在新标签页打开，请右键保存图片', 'success');
                }
            } else {
                // 如果无法打开新窗口，提示用户
                if (window.app && window.app.showNotification) {
                    window.app.showNotification('无法打开新窗口，请检查浏览器弹窗设置', 'error');
                }
            }
            
        } catch (error) {
            console.error('图表打开失败:', error);
            if (window.app && window.app.showNotification) {
                window.app.showNotification('图表打开失败，请重试', 'error');
            }
        }
    }
    
    // 渲染单个问题的图表（支持多列对比和多种图表类型）
    renderSingleQuestionChart(chartId, questionData, percentColumns) {
        const container = document.getElementById(chartId);
        if (!container) return;

        // 判断是否为合并图表（打分题）
        const isMergedChart = questionData.order === -1;

        // 定义颜色方案（支持多个系列）- 第一列深蓝色，其他列不同颜色
        const colorSchemes = ChartRenderer.COLOR_SCHEMES;

        // 只有平均分、没有选项的题：画各分组平均值对比
        if (!isMergedChart && this.isAverageOnlyQuestion(questionData)) {
            const avgColumns = percentColumns.filter(c => questionData.averages[c] !== undefined);
            this.setContainerHeight(container, 130 + avgColumns.length * 40);
            const avgChart = echarts.init(container);
            this.charts[chartId] = avgChart;
            avgChart.setOption(this.generateAverageChartOption(questionData, percentColumns, colorSchemes));
            window.addEventListener('resize', () => avgChart.resize());
            return;
        }

        // 应用选项合并
        let processedQuestionData = this.applyOptionMerging(questionData, questionData.order);

        // 应用重新计算占比
        processedQuestionData = this.applyRecalculatedPercentages(processedQuestionData, questionData.order);

        // 使用保存的选项顺序，保持数据表中的原始顺序
        const optionNames = processedQuestionData.optionOrder || Object.keys(processedQuestionData.options);

        let option = {};

        // 获取当前问题的图表类型（优先使用独立类型，否则使用全局类型）
        const chartType = this.getIndividualChartType(questionData.order);

        // 条形图选项很多时（如城市、年龄逐值列出）按选项数加高图表，外层限高滚动，避免标签挤成一团
        if (!isMergedChart) {
            const rowHeight = Math.max(24, 8 + 14 * percentColumns.length);
            this.setContainerHeight(container, chartType === 'barHorizontal' ? 130 + optionNames.length * rowHeight : 0);
        }

        const chart = echarts.init(container);
        this.charts[chartId] = chart;

        // 根据图表类型生成不同的配置
        switch(chartType) {
            case 'bar':
                option = this.generateBarChartOption(processedQuestionData, optionNames, percentColumns, colorSchemes, isMergedChart);
                break;
            case 'barHorizontal':
                option = this.generateBarHorizontalChartOption(processedQuestionData, optionNames, percentColumns, colorSchemes, isMergedChart);
                break;
            case 'line':
                option = this.generateLineChartOption(processedQuestionData, optionNames, percentColumns, colorSchemes, isMergedChart);
                break;
            case 'pie':
                option = this.generatePieChartOption(processedQuestionData, optionNames, percentColumns, colorSchemes, isMergedChart);
                break;
            case 'area':
                option = this.generateAreaChartOption(processedQuestionData, optionNames, percentColumns, colorSchemes, isMergedChart);
                break;
            case 'radar':
                option = this.generateRadarChartOption(processedQuestionData, optionNames, percentColumns, colorSchemes, isMergedChart);
                break;
            default:
                option = this.generateBarChartOption(processedQuestionData, optionNames, percentColumns, colorSchemes, isMergedChart);
        }
        
        chart.setOption(option);

        // 有平均分行的题：在图下方显示各分组平均分
        if (!isMergedChart && questionData.averages) {
            this.renderAverageStrip(questionData, percentColumns, colorSchemes);
        }

        // 响应式调整
        window.addEventListener('resize', () => {
            if (chart) {
                chart.resize();
            }
        });
    }

    // 题目是否只有平均分、没有选项行
    isAverageOnlyQuestion(questionData) {
        return !!(questionData && questionData.averages &&
            (!questionData.optionOrder || questionData.optionOrder.length === 0) &&
            Object.keys(questionData.options || {}).length === 0);
    }

    // 按需设置图表高度：不超过默认高度时交还给样式表
    setContainerHeight(container, neededHeight) {
        const defaultHeight = 420;
        container.style.height = neededHeight > defaultHeight ? `${Math.round(neededHeight)}px` : '';
    }

    // 平均分对比里的列名：去掉"整体人群 - 百分比"这类列名末尾的"百分比"
    formatAverageColumnName(columnName) {
        return this.formatColumnName(columnName).replace(/\s*-\s*百分比$/, '');
    }

    // 某列在当前图表里使用的主色（与图例颜色一致）
    getSeriesColor(questionOrder, colName, colIndex, colorSchemes) {
        const customColors = this.getChartColors(questionOrder, colName);
        const scheme = customColors || colorSchemes[colIndex % colorSchemes.length];
        return scheme[0];
    }

    // 在题目图表下方渲染各分组平均分
    renderAverageStrip(questionData, percentColumns, colorSchemes) {
        const container = document.getElementById(`avg-compare-${questionData.order}`);
        if (!container) return;
        const items = percentColumns
            .map((col, i) => ({ col, i, value: questionData.averages[col] }))
            .filter(item => item.value !== undefined);
        if (items.length === 0) {
            container.innerHTML = '';
            container.classList.add('hidden');
            return;
        }
        container.classList.remove('hidden');
        const label = this.escapeHtml(questionData.averageLabel || '平均分');
        container.innerHTML = `
            <span class="avg-compare-label"><i class="fas fa-calculator mr-1"></i>${label}</span>
            ${items.map(item => `
                <span class="avg-chip" title="${this.escapeHtml(this.formatColumnName(item.col))}">
                    <span class="avg-dot" style="background:${this.getSeriesColor(questionData.order, item.col, item.i, colorSchemes)}"></span>
                    <span class="avg-name">${this.escapeHtml(this.formatAverageColumnName(item.col))}</span>
                    <span class="avg-value">${Number(item.value).toFixed(2)}</span>
                </span>
            `).join('')}
        `;
    }

    // 只有平均分的题：各分组平均值条形图
    generateAverageChartOption(questionData, percentColumns, colorSchemes) {
        const label = questionData.averageLabel || '平均分';
        const items = percentColumns
            .map((col, i) => ({ col, i, value: questionData.averages[col] }))
            .filter(item => item.value !== undefined);
        const titleText = this.processTitleText(questionData.question);
        const fontFamily = 'Microsoft YaHei, "微软雅黑", Arial, sans-serif';
        return {
            title: {
                text: titleText,
                subtext: items.length > 1 ? `${label}（各分组对比）`
                    : items.length === 1 ? `${label}（在上方选择分组列可对比各组）` : `所选列没有${label}数据`,
                left: 'center',
                top: 10,
                textStyle: { fontSize: titleText.length > 60 ? 16 : 18, fontWeight: 'bold', fontFamily, color: '#333', lineHeight: 20 },
                subtextStyle: { fontSize: 13, color: '#6b7280', fontFamily },
                width: '90%',
                overflow: 'break'
            },
            tooltip: {
                trigger: 'axis',
                axisPointer: { type: 'shadow' },
                formatter: (params) => `${this.escapeHtml(params[0].name)}<br/>${this.escapeHtml(label)}: ${Number(params[0].value).toFixed(2)}`,
                backgroundColor: 'rgba(255, 255, 255, 0.95)',
                borderColor: '#ccc',
                borderWidth: 1,
                textStyle: { color: '#333' }
            },
            grid: { left: '3%', right: '10%', top: 100, bottom: 16, containLabel: true },
            xAxis: {
                type: 'value',
                min: 0,
                axisLabel: { fontSize: 13, fontFamily },
                splitLine: { show: true, lineStyle: { type: 'dashed' } },
                axisLine: { show: true, lineStyle: { color: '#999' } }
            },
            yAxis: {
                type: 'category',
                inverse: true,
                data: items.map(item => this.formatAverageColumnName(item.col)),
                axisLabel: { fontSize: 14, fontFamily, width: 220, overflow: 'break', interval: 0 },
                axisLine: { show: true, lineStyle: { color: '#999' } }
            },
            series: [{
                name: label,
                type: 'bar',
                barMaxWidth: 26,
                data: items.map(item => {
                    const customColors = this.getChartColors(questionData.order, item.col);
                    const scheme = customColors || colorSchemes[item.i % colorSchemes.length];
                    return {
                        value: item.value,
                        itemStyle: {
                            color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                                { offset: 0, color: scheme[0] },
                                { offset: 1, color: scheme[1] }
                            ]),
                            borderRadius: [0, 5, 5, 0]
                        }
                    };
                }),
                label: {
                    show: true,
                    position: 'right',
                    fontSize: 14,
                    fontFamily,
                    formatter: (p) => Number(p.value).toFixed(2)
                }
            }]
        };
    }
    
    // 生成柱状图配置
    generateBarChartOption(questionData, optionNames, percentColumns, colorSchemes, isMergedChart = false) {
        // 处理长标题换行
        const titleText = this.processTitleText(questionData.question);
        
        // 如果开启降序排列，按第一列的值降序排序optionNames
        let sortedOptionNames = [...optionNames];
        if (this.isDescending && percentColumns.length > 0) {
            const firstCol = percentColumns[0];
            sortedOptionNames.sort((a, b) => {
                const valueA = questionData.options[a][firstCol] || 0;
                const valueB = questionData.options[b][firstCol] || 0;
                return valueB - valueA;
            });
        }
        
        const series = percentColumns.map((colName, colIndex) => {
            // 获取自定义颜色，如果没有则使用默认颜色方案
            const customColors = this.getChartColors(questionData.order, colName);
            const colorScheme = customColors || colorSchemes[colIndex % colorSchemes.length];
            const totalPeople = questionData.totalPeople && questionData.totalPeople[colName];
            const formattedName = this.formatColumnName(colName);
            const seriesName = formattedName;
            
            return {
                name: seriesName,
                type: 'bar',
                data: sortedOptionNames.map(optionName => {
                    return questionData.options[optionName][colName] || 0;
                }),
                itemStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: colorScheme[0] },
                        { offset: 1, color: colorScheme[1] }
                    ]),
                    borderRadius: [5, 5, 0, 0]
                },
                emphasis: {
                    itemStyle: {
                        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                            { offset: 0, color: colorScheme[1] },
                            { offset: 1, color: colorScheme[0] }
                        ])
                    }
                },
                label: {
                    show: true, // 柱状图标签始终显示
                    position: 'top',
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    formatter: function(params) {
                        // 如果是合并图表（打分题），显示分值；否则显示百分比
                        if (isMergedChart) {
                            return parseFloat(params.value).toFixed(2);
                        } else {
                            return parseFloat(params.value).toFixed(1) + '%';
                        }
                    }
                },
                barCategoryGap: '40%'
            };
        });
        
        return {
            title: {
                text: titleText,
                left: 'center',
                top: 10,
                textStyle: {
                    fontSize: titleText.length > 60 ? 16 : 18,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    color: '#333',
                    lineHeight: 20
                },
                width: '90%',
                overflow: 'break'
            },
            tooltip: {
                trigger: 'axis',
                axisPointer: {
                    type: 'shadow'
                },
                formatter: (params) => {
                    let result = params[0].axisValue + '<br/>';
                    params.forEach(param => {
                        const colName = percentColumns[param.seriesIndex];
                        const optionName = sortedOptionNames[param.dataIndex];
                        const percentage = param.value;
                        
                        // 如果是合并图表（打分题），显示分值；否则显示百分比
                        if (isMergedChart) {
                            result += `${param.marker} ${param.seriesName}: ${parseFloat(param.value).toFixed(2)}`;
                        } else {
                            result += `${param.marker} ${param.seriesName}: ${parseFloat(param.value).toFixed(1)}%`;
                            
                            // 计算并显示样本数量
                            const sampleSize = this.getSampleSize(questionData, colName, optionName, percentage);
                            
                            if (sampleSize > 0) {
                                result += ` (n=${Math.round(sampleSize)})`;
                            }
                        }
                        
                        // 如果是合并列，显示每个源列的详细信息
                        const mergedInfo = this.getMergedColumnInfo(colName);
                        if (mergedInfo) {
                            const detailsKey = `__${colName}_details__`;
                            const optionData = questionData.options[optionName];
                            
                            if (optionData && optionData[detailsKey]) {
                                const details = optionData[detailsKey];
                                result += '<br/><span style="margin-left:20px;font-size:11px;color:#666;">└ 组成：</span>';
                                Object.keys(details).forEach(sourceCol => {
                                    const info = details[sourceCol];
                                    result += `<br/><span style="margin-left:30px;font-size:10px;color:#888;">${this.formatColumnName(sourceCol)}: ${Math.round(info.actualPeople)}人 (${info.percentage.toFixed(1)}% × ${Math.round(info.baseValue)})</span>`;
                                });
                            }
                        }
                        result += '<br/>';
                    });
                    return result;
                },
                backgroundColor: 'rgba(255, 255, 255, 0.95)',
                borderColor: '#ccc',
                borderWidth: 1,
                textStyle: {
                    color: '#333'
                }
            },
            legend: {
                data: percentColumns.map((col, index) => {
                    return this.formatColumnName(col);
                }),
                top: 75,
                left: 'center',
                textStyle: {
                    fontSize: 12,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif'
                }
            },
            grid: {
                left: '3%',
                right: '4%',
                bottom: '3%',
                top: percentColumns.length > 1 ? '32%' : '28%',
                containLabel: true
            },
            xAxis: {
                type: 'category',
                data: sortedOptionNames,
                axisLabel: {
                    show: true, // 选项标签始终显示
                    interval: 0,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    rotate: 0,
                    formatter: function(value) {
                        // 第一行超过5个字自动换行
                        // 除最后一行外，前面几行字数保持一致（都是5个字）
                        // 最后一行字数可以少于5个字
                        if (value.length > 5) {
                            const chars = value.split('');
                            const charsPerLine = 5;
                            const lines = [];
                            
                            // 按每行5个字进行分割
                            for (let i = 0; i < chars.length; i += charsPerLine) {
                                const line = chars.slice(i, i + charsPerLine).join('');
                                lines.push(line);
                            }
                            
                            // 用换行符连接所有行
                            return lines.join('\n');
                        }
                        return value;
                    },
                    fontSize: function(params) {
                        // 当选项字数大于20字时，字体改为12号
                        return params.value && params.value.length > 20 ? 12 : 14;
                    },
                    width: 80,
                    overflow: 'break',
                    lineHeight: 16,
                    margin: 10,
                    align: 'center',
                    verticalAlign: 'top'
                },
                axisLine: {
                    show: true, // x轴坐标轴线始终显示
                    lineStyle: {
                        color: '#999'
                    }
                }
            },
            yAxis: {
                type: 'value',
                name: '',
                nameTextStyle: {
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif'
                },
                axisLine: {
                    show: this.getGridSettings(questionData.order).showAxisLine, // y轴坐标轴线受showAxisLine控制
                    lineStyle: {
                        color: '#999'
                    }
                },
                axisLabel: {
                    show: this.getGridSettings(questionData.order).showNumericLabel, // 数字标签受showNumericLabel控制
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    formatter: function(value) {
                        return parseFloat(value).toFixed(1) + '%';
                    }
                },
                splitLine: {
                    show: this.getGridSettings(questionData.order).showGrid,
                    lineStyle: {
                        type: 'dashed'
                    }
                }
            },
            series: series
        };
    }
    
    // 生成条形图配置（横向柱状图）
    generateBarHorizontalChartOption(questionData, optionNames, percentColumns, colorSchemes, isMergedChart = false) {
        // 处理长标题换行
        const titleText = this.processTitleText(questionData.question);
        
        // 如果开启降序排列，按第一列的值降序排序optionNames（纵轴已设 inverse，第一个选项显示在最上面）
        let sortedOptionNames = [...optionNames];
        if (this.isDescending && percentColumns.length > 0) {
            const firstCol = percentColumns[0];
            sortedOptionNames.sort((a, b) => {
                const valueA = questionData.options[a][firstCol] || 0;
                const valueB = questionData.options[b][firstCol] || 0;
                return valueB - valueA;
            });
        }
        
        const series = percentColumns.map((colName, colIndex) => {
            // 获取自定义颜色，如果没有则使用默认颜色方案
            const customColors = this.getChartColors(questionData.order, colName);
            const colorScheme = customColors || colorSchemes[colIndex % colorSchemes.length];
            const totalPeople = questionData.totalPeople && questionData.totalPeople[colName];
            const formattedName = this.formatColumnName(colName);
            const seriesName = formattedName;
            
            return {
                name: seriesName,
                type: 'bar',
                data: sortedOptionNames.map(optionName => {
                    return questionData.options[optionName][colName] || 0;
                }),
                itemStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                        { offset: 0, color: colorScheme[0] },
                        { offset: 1, color: colorScheme[1] }
                    ]),
                    borderRadius: [0, 5, 5, 0]
                },
                emphasis: {
                    itemStyle: {
                        color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                            { offset: 0, color: colorScheme[1] },
                            { offset: 1, color: colorScheme[0] }
                        ])
                    }
                },
                label: {
                    show: true, // 条形图标签始终显示
                    position: 'right',
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    formatter: function(params) {
                        // 如果是合并图表（打分题），显示分值；否则显示百分比
                        if (isMergedChart) {
                            return parseFloat(params.value).toFixed(2);
                        } else {
                            return parseFloat(params.value).toFixed(1) + '%';
                        }
                    }
                },
                barCategoryGap: '60%'
            };
        });
        
        return {
            title: {
                text: titleText,
                left: 'center',
                top: 10,
                textStyle: {
                    fontSize: titleText.length > 60 ? 16 : 18,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    color: '#333',
                    lineHeight: 20
                },
                width: '90%',
                overflow: 'break'
            },
            tooltip: {
                trigger: 'axis',
                axisPointer: {
                    type: 'shadow'
                },
                formatter: (params) => {
                    let result = params[0].axisValue + '<br/>';
                    params.forEach(param => {
                        const colName = percentColumns[param.seriesIndex];
                        const optionName = sortedOptionNames[param.dataIndex];
                        const percentage = param.value;
                        
                        // 如果是合并图表（打分题），显示分值；否则显示百分比
                        if (isMergedChart) {
                            result += `${param.marker} ${param.seriesName}: ${parseFloat(param.value).toFixed(2)}`;
                        } else {
                            result += `${param.marker} ${param.seriesName}: ${parseFloat(param.value).toFixed(1)}%`;
                            
                            // 计算并显示样本数量
                            const sampleSize = this.getSampleSize(questionData, colName, optionName, percentage);
                            
                            if (sampleSize > 0) {
                                result += ` (n=${Math.round(sampleSize)})`;
                            }
                        }
                        
                        // 如果是合并列，显示每个源列的详细信息
                        const mergedInfo = this.getMergedColumnInfo(colName);
                        if (mergedInfo) {
                            const detailsKey = `__${colName}_details__`;
                            const optionData = questionData.options[optionName];
                            
                            if (optionData && optionData[detailsKey]) {
                                const details = optionData[detailsKey];
                                result += '<br/><span style="margin-left:20px;font-size:11px;color:#666;">└ 组成：</span>';
                                Object.keys(details).forEach(sourceCol => {
                                    const info = details[sourceCol];
                                    result += `<br/><span style="margin-left:30px;font-size:10px;color:#888;">${this.formatColumnName(sourceCol)}: ${Math.round(info.actualPeople)}人 (${info.percentage.toFixed(1)}% × ${Math.round(info.baseValue)})</span>`;
                                });
                            }
                        }
                        result += '<br/>';
                    });
                    return result;
                },
                backgroundColor: 'rgba(255, 255, 255, 0.95)',
                borderColor: '#ccc',
                borderWidth: 1,
                textStyle: {
                    color: '#333'
                }
            },
            legend: {
                data: percentColumns.map((col, index) => {
                    return this.formatColumnName(col);
                }),
                top: 70,
                left: 'center',
                textStyle: {
                    fontSize: 12,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif'
                }
            },
            grid: {
                left: '10%',
                right: '8%',
                bottom: 12,
                // 用像素而不是百分比：选项很多、图表加高时不会在顶部留出大片空白
                top: percentColumns.length > 1 ? 118 : 105,
                containLabel: true
            },
            xAxis: {
                type: 'value',
                min: isMergedChart ? 0 : undefined, // 打分题从0开始
                // 打分题至少到 5，0-10 分等更大量表按实际最大值取整
                max: isMergedChart ? (v => Math.max(5, Math.ceil(v.max))) : undefined,
                axisLine: {
                    show: this.getGridSettings(questionData.order).showAxisLine, // 横坐标轴线受showAxisLine控制
                    lineStyle: {
                        color: '#999'
                    }
                },
                axisTick: {
                    show: this.getGridSettings(questionData.order).showAxisTick, // 横坐标刻度线受showAxisTick控制
                    lineStyle: {
                        color: '#999'
                    }
                },
                axisLabel: {
                    show: this.getGridSettings(questionData.order).showNumericLabel, // 数字标签受showNumericLabel控制
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    formatter: function(value) {
                        // 如果是合并图表（打分题），显示分值；否则显示百分比
                        if (isMergedChart) {
                            return parseFloat(value).toFixed(1);
                        } else {
                            return parseFloat(value).toFixed(1) + '%';
                        }
                    }
                },
                splitLine: {
                    show: this.getGridSettings(questionData.order).showGrid,
                    lineStyle: {
                        type: 'dashed'
                    }
                }
            },
            yAxis: {
                type: 'category',
                inverse: true, // 按表中顺序从上往下排列选项
                data: sortedOptionNames,
                axisLabel: {
                    show: true, // 纵坐标选项标签始终显示
                    interval: 0,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    formatter: function(value) {
                        // 每行显示20个字，超过20个字换行
                        if (value.length > 20) {
                            const words = value.split('');
                            let result = '';
                            for (let i = 0; i < words.length; i += 20) {
                                result += words.slice(i, i + 20).join('') + '\n';
                            }
                            return result.trim();
                        }
                        return value;
                    },
                    fontSize: function(params) {
                        // 当选项字数大于20字时，字体改为12号
                        return params.value && params.value.length > 20 ? 12 : 14;
                    },
                    width: 300,
                    overflow: 'breakAll',
                    lineHeight: 14,
                    margin: 10
                },
                axisLine: {
                    show: true, // 纵坐标轴线始终显示
                    lineStyle: {
                        color: '#999'
                    }
                },
                axisTick: {
                    show: true, // 纵坐标刻度线始终显示
                    lineStyle: {
                        color: '#999'
                    }
                }
            },
            series: series
        };
    }
    
    // 生成折线图配置
    generateLineChartOption(questionData, optionNames, percentColumns, colorSchemes, isMergedChart = false) {
        // 处理长标题换行
        const titleText = this.processTitleText(questionData.question);
        
        // 如果开启降序排列，按第一列的值降序排序optionNames
        let sortedOptionNames = [...optionNames];
        if (this.isDescending && percentColumns.length > 0) {
            const firstCol = percentColumns[0];
            sortedOptionNames.sort((a, b) => {
                const valueA = questionData.options[a][firstCol] || 0;
                const valueB = questionData.options[b][firstCol] || 0;
                return valueB - valueA;
            });
        }
        
        const series = percentColumns.map((colName, colIndex) => {
            const colorScheme = colorSchemes[colIndex % colorSchemes.length];
            const totalPeople = questionData.totalPeople && questionData.totalPeople[colName];
            const formattedName = this.formatColumnName(colName);
            const seriesName = formattedName;
            
            return {
                name: seriesName,
                type: 'line',
                data: sortedOptionNames.map(optionName => {
                    return questionData.options[optionName][colName] || 0;
                }),
                smooth: true,
                lineStyle: {
                    width: 3,
                    color: colorScheme[0]
                },
                itemStyle: {
                    color: colorScheme[0],
                    borderWidth: 2,
                    borderColor: '#fff'
                },
                emphasis: {
                    focus: 'series',
                    itemStyle: {
                        borderWidth: 3,
                        shadowBlur: 10,
                        shadowColor: colorScheme[0]
                    }
                },
                label: {
                    show: true, // 柱状图标签始终显示
                    position: 'top',
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    formatter: function(params) {
                        return parseFloat(params.value).toFixed(1) + '%';
                    }
                }
            };
        });
        
        return {
            title: {
                text: titleText,
                left: 'center',
                top: 10,
                textStyle: {
                    fontSize: titleText.length > 60 ? 16 : 18,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    color: '#333',
                    lineHeight: 20
                },
                width: '90%',
                overflow: 'break'
            },
            tooltip: {
                trigger: 'axis',
                formatter: (params) => {
                    let result = params[0].axisValue + '<br/>';
                    params.forEach(param => {
                        const colName = percentColumns[param.seriesIndex];
                        const optionName = sortedOptionNames[param.dataIndex];
                        const percentage = param.value;
                        
                        result += `${param.marker} ${param.seriesName}: ${parseFloat(param.value).toFixed(1)}%`;
                        
                        // 计算并显示样本数量
                        const sampleSize = this.getSampleSize(questionData, colName, optionName, percentage);
                        
                        if (sampleSize > 0) {
                            result += ` (n=${Math.round(sampleSize)})`;
                        }
                        
                        // 如果是合并列，显示每个源列的详细信息
                        const mergedInfo = this.getMergedColumnInfo(colName);
                        if (mergedInfo) {
                            const detailsKey = `__${colName}_details__`;
                            const optionData = questionData.options[optionName];
                            
                            if (optionData && optionData[detailsKey]) {
                                const details = optionData[detailsKey];
                                result += '<br/><span style="margin-left:20px;font-size:11px;color:#666;">└ 组成：</span>';
                                Object.keys(details).forEach(sourceCol => {
                                    const info = details[sourceCol];
                                    result += `<br/><span style="margin-left:30px;font-size:10px;color:#888;">${this.formatColumnName(sourceCol)}: ${Math.round(info.actualPeople)}人 (${info.percentage.toFixed(1)}% × ${Math.round(info.baseValue)})</span>`;
                                });
                            }
                        }
                        result += '<br/>';
                    });
                    return result;
                },
                backgroundColor: 'rgba(255, 255, 255, 0.95)',
                borderColor: '#ccc',
                borderWidth: 1,
                textStyle: {
                    color: '#333'
                }
            },
            legend: {
                data: percentColumns.map((col, index) => {
                    return this.formatColumnName(col);
                }),
                top: 70,
                left: 'center',
                textStyle: {
                    fontSize: 12,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif'
                }
            },
            grid: {
                left: '11%',
                right: '9%',
                bottom: '3%',
                top: percentColumns.length > 1 ? '31%' : '28%',
                containLabel: true
            },
            xAxis: {
                type: 'category',
                data: sortedOptionNames,
                boundaryGap: false,
                axisLabel: {
                    show: true, // 选项标签始终显示，不受showAxisLabel控制
                    interval: 0,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    rotate: 0,
                    formatter: function(value) {
                        // 第一行超过5个字自动换行
                        // 除最后一行外，前面几行字数保持一致（都是5个字）
                        // 最后一行字数可以少于5个字
                        if (value.length > 5) {
                            const chars = value.split('');
                            const charsPerLine = 5;
                            const lines = [];
                            
                            // 按每行5个字进行分割
                            for (let i = 0; i < chars.length; i += charsPerLine) {
                                const line = chars.slice(i, i + charsPerLine).join('');
                                lines.push(line);
                            }
                            
                            // 用换行符连接所有行
                            return lines.join('\n');
                        }
                        return value;
                    },
                    fontSize: function(params) {
                        // 当选项字数大于20字时，字体改为12号
                        return params.value && params.value.length > 20 ? 12 : 14;
                    },
                    width: 80,
                    overflow: 'break',
                    lineHeight: 16,
                    margin: 10,
                    align: 'center',
                    verticalAlign: 'top'
                },
                axisLine: {
                    show: true, // 折线图x轴坐标轴线始终显示
                    lineStyle: {
                        color: '#999'
                    }
                }
            },
            yAxis: {
                type: 'value',
                name: '',
                nameTextStyle: {
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif'
                },
                axisLine: {
                    show: this.getGridSettings(questionData.order).showAxisLine, // y轴坐标轴线受showAxisLine控制
                    lineStyle: {
                        color: '#999'
                    }
                },
                axisLabel: {
                    show: this.getGridSettings(questionData.order).showNumericLabel, // 数字标签受showNumericLabel控制
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    formatter: function(value) {
                        return parseFloat(value).toFixed(1) + '%';
                    }
                },
                splitLine: {
                    show: this.getGridSettings(questionData.order).showGrid,
                    lineStyle: {
                        type: 'dashed'
                    }
                }
            },
            series: series
        };
    }
    
    // 生成饼图配置
    generatePieChartOption(questionData, optionNames, percentColumns, colorSchemes, isMergedChart = false) {
        // 处理长标题换行
        const titleText = this.processTitleText(questionData.question);
        
        // 饼图只显示第一个选中的列
        const colName = percentColumns[0];
        let data = optionNames.map((optionName, index) => {
            const colorScheme = colorSchemes[index % colorSchemes.length];
            return {
                name: optionName,
                value: questionData.options[optionName][colName] || 0,
                itemStyle: {
                    color: colorScheme[0] // 使用纯色而不是渐变色
                }
            };
        });
        
        // 如果开启降序排列，按value降序排序
        if (this.isDescending) {
            data.sort((a, b) => b.value - a.value);
        }
        
        return {
            title: {
                text: titleText,
                left: 'center',
                top: 20,
                textStyle: {
                    fontSize: 18,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    color: '#333'
                }
            },
            tooltip: {
                trigger: 'item',
                formatter: '{a} <br/>{b}: {c}%'
            },
            // 添加图例配置，显示列标签
            legend: {
                orient: 'horizontal',
                left: 'center',
                bottom: 10,
                data: percentColumns.map(col => this.formatColumnName(col)),
                textStyle: {
                    fontSize: 12,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif'
                }
            },
            series: [
                {
                    name: this.formatColumnName(colName),
                    type: 'pie',
                    radius: '50%',
                    center: ['50%', '60%'],
                    data: data,
                    // 添加标签显示配置 - 饼图标签始终显示，不受showNumericLabel控制
                    label: {
                        show: true, // 饼图标签始终显示
                        formatter: function(params) {
                            const name = params.name;
                            const value = params.value;
                            
                            // 智能换行：每行15个字（除最后一行外，前面几行字数都一样）
                            let formattedName = name;
                            if (name.length > 15) {
                                const chars = name.split('');
                                const charsPerLine = 15;
                                const lines = [];
                                
                                for (let i = 0; i < chars.length; i += charsPerLine) {
                                    const line = chars.slice(i, i + charsPerLine).join('');
                                    lines.push(line);
                                }
                                
                                formattedName = lines.join('\n');
                            }
                            
                            return formattedName + ': ' + value + '%';
                        },
                        fontSize: 12,
                        fontWeight: 'normal',
                        fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                        lineHeight: 16
                    },
                    // 添加引导线配置
                    labelLine: {
                        show: true,
                        length: 15,
                        length2: 10
                    },
                    emphasis: {
                        itemStyle: {
                            shadowBlur: 10,
                            shadowOffsetX: 0,
                            shadowColor: 'rgba(0, 0, 0, 0.5)'
                        }
                    }
                }
            ]
        };
    }
    
    // 生成面积图配置
    generateAreaChartOption(questionData, optionNames, percentColumns, colorSchemes, isMergedChart = false) {
        // 处理长标题换行
        const titleText = this.processTitleText(questionData.question);
        
        // 如果开启降序排列，按第一列的值降序排序optionNames
        let sortedOptionNames = [...optionNames];
        if (this.isDescending && percentColumns.length > 0) {
            const firstCol = percentColumns[0];
            sortedOptionNames.sort((a, b) => {
                const valueA = questionData.options[a][firstCol] || 0;
                const valueB = questionData.options[b][firstCol] || 0;
                return valueB - valueA;
            });
        }
        
        const series = percentColumns.map((colName, colIndex) => {
            const colorScheme = colorSchemes[colIndex % colorSchemes.length];
            const totalPeople = questionData.totalPeople && questionData.totalPeople[colName];
            const formattedName = this.formatColumnName(colName);
            const seriesName = formattedName;
            
            return {
                name: seriesName,
                type: 'line',
                data: sortedOptionNames.map(optionName => {
                    return questionData.options[optionName][colName] || 0;
                }),
                smooth: true,
                lineStyle: {
                    width: 2,
                    color: colorScheme[0]
                },
                itemStyle: {
                    color: colorScheme[0]
                },
                areaStyle: {
                    opacity: 0.6,
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: colorScheme[0] },
                        { offset: 1, color: colorScheme[1] }
                    ])
                },
                emphasis: {
                    focus: 'series'
                },
                label: {
                    show: true, // 面积图标签始终显示
                    position: 'top',
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    formatter: function(params) {
                        return parseFloat(params.value).toFixed(1) + '%';
                    }
                }
            };
        });
        
        return {
            title: {
                text: titleText,
                left: 'center',
                top: 10,
                textStyle: {
                    fontSize: titleText.length > 60 ? 16 : 18,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    color: '#333',
                    lineHeight: 20
                },
                width: '90%',
                overflow: 'break'
            },
            tooltip: {
                trigger: 'axis',
                axisPointer: {
                    type: 'cross'
                },
                formatter: (params) => {
                    let result = params[0].axisValue + '<br/>';
                    params.forEach(param => {
                        const colName = percentColumns[param.seriesIndex];
                        const optionName = sortedOptionNames[param.dataIndex];
                        const percentage = param.value;
                        
                        result += `${param.marker} ${param.seriesName}: ${parseFloat(param.value).toFixed(1)}%`;
                        
                        // 计算并显示样本数量
                        const sampleSize = this.getSampleSize(questionData, colName, optionName, percentage);
                        
                        if (sampleSize > 0) {
                            result += ` (n=${Math.round(sampleSize)})`;
                        }
                        
                        // 如果是合并列，显示每个源列的详细信息
                        const mergedInfo = this.getMergedColumnInfo(colName);
                        if (mergedInfo) {
                            const detailsKey = `__${colName}_details__`;
                            const optionData = questionData.options[optionName];
                            
                            if (optionData && optionData[detailsKey]) {
                                const details = optionData[detailsKey];
                                result += '<br/><span style="margin-left:20px;font-size:11px;color:#666;">└ 组成：</span>';
                                Object.keys(details).forEach(sourceCol => {
                                    const info = details[sourceCol];
                                    result += `<br/><span style="margin-left:30px;font-size:10px;color:#888;">${this.formatColumnName(sourceCol)}: ${Math.round(info.actualPeople)}人 (${info.percentage.toFixed(1)}% × ${Math.round(info.baseValue)})</span>`;
                                });
                            }
                        }
                        result += '<br/>';
                    });
                    return result;
                },
                backgroundColor: 'rgba(255, 255, 255, 0.95)',
                borderColor: '#ccc',
                borderWidth: 1,
                textStyle: {
                    color: '#333'
                }
            },
            legend: {
                data: percentColumns.map((col, index) => {
                    return this.formatColumnName(col);
                }),
                top: 70,
                left: 'center',
                textStyle: {
                    fontSize: 12,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif'
                }
            },
            grid: {
                left: '11%',
                right: '9%',
                bottom: '3%',
                top: percentColumns.length > 1 ? '28%' : '23%',
                containLabel: true
            },
            xAxis: {
                type: 'category',
                data: sortedOptionNames,
                boundaryGap: false,
                axisLabel: {
                    show: true, // 选项标签始终显示，不受showAxisLabel控制
                    interval: 0,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    rotate: 0,
                    formatter: function(value) {
                        // 第一行超过5个字自动换行
                        // 除最后一行外，前面几行字数保持一致（都是5个字）
                        // 最后一行字数可以少于5个字
                        if (value.length > 5) {
                            const chars = value.split('');
                            const charsPerLine = 5;
                            const lines = [];
                            
                            // 按每行5个字进行分割
                            for (let i = 0; i < chars.length; i += charsPerLine) {
                                const line = chars.slice(i, i + charsPerLine).join('');
                                lines.push(line);
                            }
                            
                            // 用换行符连接所有行
                            return lines.join('\n');
                        }
                        return value;
                    },
                    fontSize: function(params) {
                        // 当选项字数大于20字时，字体改为12号
                        return params.value && params.value.length > 20 ? 12 : 14;
                    },
                    width: 80,
                    overflow: 'break',
                    lineHeight: 16,
                    margin: 10,
                    align: 'center',
                    verticalAlign: 'top'
                },
                axisLine: {
                    show: true, // x轴坐标轴线始终显示
                    lineStyle: {
                        color: '#999'
                    }
                }
            },
            yAxis: {
                type: 'value',
                name: '',
                nameTextStyle: {
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif'
                },
                axisLine: {
                    show: this.getGridSettings(questionData.order).showAxisLine, // y轴坐标轴线受showAxisLine控制
                    lineStyle: {
                        color: '#999'
                    }
                },
                axisLabel: {
                    show: this.getGridSettings(questionData.order).showNumericLabel, // 数字标签受showNumericLabel控制
                    fontSize: 14,
                    fontWeight: 'normal',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    formatter: function(value) {
                        return parseFloat(value).toFixed(1) + '%';
                    }
                },
                splitLine: {
                    show: this.getGridSettings(questionData.order).showGrid,
                    lineStyle: {
                        type: 'dashed'
                    }
                }
            },
            series: series
        };
    }
    
    // 生成雷达图配置
    generateRadarChartOption(questionData, optionNames, percentColumns, colorSchemes, isMergedChart = false) {
        // 处理长标题换行
        const titleText = this.processTitleText(questionData.question);
        
        // 如果开启降序排列，按第一列的值降序排序optionNames
        let sortedOptionNames = [...optionNames];
        if (this.isDescending && percentColumns.length > 0) {
            const firstCol = percentColumns[0];
            sortedOptionNames.sort((a, b) => {
                const valueA = questionData.options[a][firstCol] || 0;
                const valueB = questionData.options[b][firstCol] || 0;
                return valueB - valueA;
            });
        }
        
        // 雷达图指标 - 显示完整文字，不截断
        const indicator = sortedOptionNames.map(name => ({
            name: name,
            max: 100
        }));
        
        const series = percentColumns.map((colName, colIndex) => {
            const colorScheme = colorSchemes[colIndex % colorSchemes.length];
            const totalPeople = questionData.totalPeople && questionData.totalPeople[colName];
            const formattedName = this.formatColumnName(colName);
            const seriesName = formattedName;
            
            return {
                name: seriesName,
                type: 'radar',
                data: [{
                    value: sortedOptionNames.map(optionName => {
                        return questionData.options[optionName][colName] || 0;
                    }),
                    name: seriesName,
                    lineStyle: {
                        width: 2,
                        color: colorScheme[0]
                    },
                    itemStyle: {
                        color: colorScheme[0]
                    },
                    areaStyle: {
                        opacity: 0.3,
                        color: colorScheme[0]
                    },
                    label: {
                        show: true, // 雷达图数字标签始终显示
                        formatter: function(params) {
                            return parseFloat(params.value).toFixed(1) + '%';
                        },
                        fontSize: 14,
                        fontWeight: 'normal',
                        fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif'
                    }
                }]
            };
        });
        
        return {
            title: {
                text: titleText,
                left: 'center',
                top: 10,
                textStyle: {
                    fontSize: titleText.length > 60 ? 16 : 18,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                    color: '#333',
                    lineHeight: 20
                },
                width: '90%',
                overflow: 'break'
            },
            tooltip: {
                trigger: 'item',
                formatter: (params) => {
                    let result = params.name + '<br/>';
                    params.value.forEach((val, index) => {
                        const optionName = sortedOptionNames[index];
                        const colName = percentColumns[params.seriesIndex];
                        const percentage = val;
                        
                        result += `${indicator[index].name}: ${parseFloat(val).toFixed(1)}%`;
                        
                        // 计算并显示样本数量
                        const sampleSize = this.getSampleSize(questionData, colName, optionName, percentage);
                        
                        if (sampleSize > 0) {
                            result += ` (n=${Math.round(sampleSize)})`;
                        }
                        
                        // 如果是合并列，显示每个源列的详细信息
                        const mergedInfo = this.getMergedColumnInfo(colName);
                        if (mergedInfo) {
                            const detailsKey = `__${colName}_details__`;
                            const optionData = questionData.options[optionName];
                            
                            if (optionData && optionData[detailsKey]) {
                                const details = optionData[detailsKey];
                                result += '<br/><span style="margin-left:20px;font-size:11px;color:#666;">└ 组成：</span>';
                                Object.keys(details).forEach(sourceCol => {
                                    const info = details[sourceCol];
                                    result += `<br/><span style="margin-left:30px;font-size:10px;color:#888;">${this.formatColumnName(sourceCol)}: ${Math.round(info.actualPeople)}人 (${info.percentage.toFixed(1)}% × ${Math.round(info.baseValue)})</span>`;
                                });
                            }
                        }
                        result += '<br/>';
                    });
                    return result;
                },
                backgroundColor: 'rgba(255, 255, 255, 0.95)',
                borderColor: '#ccc',
                borderWidth: 1,
                textStyle: {
                    color: '#333'
                }
            },
            legend: {
                data: percentColumns.map((col, index) => {
                    return this.formatColumnName(col);
                }),
                bottom: 10,
                left: 'center',
                textStyle: {
                    fontSize: 12,
                    fontWeight: 'bold',
                    fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif'
                }
            },
            radar: {
                indicator: indicator,
                center: ['50%', '50%'],
                radius: '58%',
                splitNumber: 5,
                name: {
                    formatter: function(value) {
                        // 智能换行：每行15个字（除最后一行外，前面几行字数都一样）
                        if (value && value.length > 15) {
                            const chars = value.split('');
                            const charsPerLine = 15;
                            const lines = [];
                            
                            for (let i = 0; i < chars.length; i += charsPerLine) {
                                const line = chars.slice(i, i + charsPerLine).join('');
                                lines.push(line);
                            }
                            
                            value = lines.join('\n');
                            return '{small|' + value + '}';
                        }
                        return '{normal|' + value + '}';
                    },
                    rich: {
                        normal: {
                            fontSize: 12,
                            fontWeight: 'normal',
                            fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                            color: '#333',
                            lineHeight: 16
                        },
                        small: {
                            fontSize: 12,
                            fontWeight: 'normal',
                            fontFamily: 'Microsoft YaHei, "微软雅黑", Arial, sans-serif',
                            color: '#333',
                            lineHeight: 16
                        }
                    },
                    // 支持文字换行
                    overflow: 'break',
                    width: 120
                },
                splitLine: {
                    show: true, // 雷达图网格线始终显示
                    lineStyle: {
                        color: ['#ddd', '#ddd', '#ddd', '#ddd', '#ddd']
                    }
                },
                splitArea: {
                    show: true,
                    areaStyle: {
                        color: ['rgba(114, 172, 209, 0.1)', 'rgba(114, 172, 209, 0.2)']
                    }
                },
                axisLine: {
                    show: true, // 雷达图坐标轴线始终显示
                    lineStyle: {
                        color: '#999'
                    }
                }
            },
            series: series
        };
    }
    
    // 清空所有列选择
    clearColumnSelection() {
        // 清空选择，然后选择第一个可用列
        this.selectedColumns = [];
        if (this.availableColumns.length > 0) {
            this.selectedColumns = [this.availableColumns[0]];
        }
    }
    
    // 合并选中的列
    mergeColumns(columnNames, mergedName) {
        if (!columnNames || columnNames.length < 2) {
            return null;
        }
        
        // 检查是否已存在同名的合并列
        const existingIndex = this.mergedColumns.findIndex(m => m.name === mergedName);
        if (existingIndex > -1) {
            // 更新现有的合并列
            this.mergedColumns[existingIndex] = {
                name: mergedName,
                columns: [...columnNames]
            };
        } else {
            // 添加新的合并列
            this.mergedColumns.push({
                name: mergedName,
                columns: [...columnNames]
            });
        }
        
        // 将合并列添加到可用列列表（如果还没有）
        if (!this.availableColumns.includes(mergedName)) {
            this.availableColumns.push(mergedName);
        }
        
        return mergedName;
    }
    
    // 删除合并列
    deleteMergedColumn(mergedName) {
        // 从合并列列表中删除
        const index = this.mergedColumns.findIndex(m => m.name === mergedName);
        if (index > -1) {
            this.mergedColumns.splice(index, 1);
        }
        
        // 从可用列列表中删除
        const colIndex = this.availableColumns.indexOf(mergedName);
        if (colIndex > -1) {
            this.availableColumns.splice(colIndex, 1);
        }
        
        // 从选中列列表中删除
        const selectedIndex = this.selectedColumns.indexOf(mergedName);
        if (selectedIndex > -1) {
            this.selectedColumns.splice(selectedIndex, 1);
            // 如果没有选中的列了，选择第一个可用列
            if (this.selectedColumns.length === 0 && this.availableColumns.length > 0) {
                this.selectedColumns = [this.availableColumns[0]];
            }
        }
    }
    
    // 检查是否是合并列
    isMergedColumn(columnName) {
        return this.mergedColumns.some(m => m.name === columnName);
    }
    
    // 获取合并列的原始列名
    getMergedColumnSources(columnName) {
        const merged = this.mergedColumns.find(m => m.name === columnName);
        return merged ? merged.columns : null;
    }
    
    // 获取合并列的完整信息
    getMergedColumnInfo(columnName) {
        return this.mergedColumns.find(m => m.name === columnName);
    }
    
    // 计算合并列的数据
    calculateMergedColumnData(data, mergedColumnName) {
        const sources = this.getMergedColumnSources(mergedColumnName);
        if (!sources) return data;
        
        // 获取问题列和选项列的名称
        const questionColumn = this.rawHeaders[0];
        const optionColumn = this.rawHeaders[1];
        
        // 按问题分组数据，并找到每个问题的"总体"行（第一行）
        const questionGroups = new Map();
        
        data.forEach(row => {
            const question = row[questionColumn];
            const option = row[optionColumn];
            
            if (!question || question === '') return;
            
            if (!questionGroups.has(question)) {
                questionGroups.set(question, {
                    totalRow: null,
                    rows: [],
                    sourceColumnPeople: {} // 存储每个源列的实际人数信息
                });
            }
            
            // 检查是否是"总体"行（整格精确匹配）
            if (this.isTotalOption(option)) {
                questionGroups.get(question).totalRow = row;
            }
            
            questionGroups.get(question).rows.push(row);
        });
        
        // 为每一行数据计算合并列的值
        return data.map(row => {
            const newRow = { ...row };
            const question = row[questionColumn];
            const option = row[optionColumn];
            
            if (!question || question === '') {
                newRow[mergedColumnName] = 0;
                return newRow;
            }
            
            const group = questionGroups.get(question);
            if (!group || !group.totalRow) {
                // 如果没有找到总体行，使用简单相加（兼容旧逻辑）
                let sum = 0;
                let hasValue = false;
                
                sources.forEach(sourceCol => {
                    const value = parseFloat(row[sourceCol]);
                    if (!isNaN(value) && isFinite(value)) {
                        sum += value;
                        hasValue = true;
                    }
                });
                
                newRow[mergedColumnName] = hasValue ? sum : 0;
                return newRow;
            }
            
            // 使用加权平均计算方式
            // 公式：合并百分比 = [(百分比₁ × 基数₁) + (百分比₂ × 基数₂) + ...] / (基数₁ + 基数₂ + ...) × 100
            // 其中：基数 = 每一题对应的第一行"总体"的数值
            
            let totalPeople = 0; // 总人数（各列实际人数之和）
            let totalBase = 0; // 总基数（各列总体基数之和）
            let hasValue = false;
            const sourceColumnDetails = {}; // 存储每个源列的详细信息
            
            sources.forEach(sourceCol => {
                // 当前选项的百分比（如45.5表示45.5%）
                const percentage = parseFloat(row[sourceCol]);
                
                // 该列在"总体"行（第一行）的数值，作为基数（总人数）
                const baseValue = this.resolveTotalCount(group.totalRow, sourceCol);
                
                if (!isNaN(percentage) && isFinite(percentage) && 
                    !isNaN(baseValue) && isFinite(baseValue) && baseValue > 0) {
                    // 计算实际人数 = 百分比 × 基数 / 100
                    const actualPeople = percentage * baseValue / 100;
                    totalPeople += actualPeople;
                    totalBase += baseValue;
                    hasValue = true;
                    
                    // 存储每个源列的详细信息
                    sourceColumnDetails[sourceCol] = {
                        percentage: percentage,
                        baseValue: baseValue,
                        actualPeople: actualPeople
                    };
                }
            });
            
            // 计算合并百分比 = (总人数 / 总基数) × 100
            if (hasValue && totalBase > 0) {
                newRow[mergedColumnName] = (totalPeople / totalBase) * 100;
                // 将源列详细信息存储到特殊字段中，用于后续显示
                newRow[`__${mergedColumnName}_details__`] = sourceColumnDetails;
            } else {
                newRow[mergedColumnName] = 0;
            }
            
            return newRow;
        });
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    // 默认配色（第一列深蓝色，其他列依次换色）
    static get COLOR_SCHEMES() {
        return [
            ['#0078D4', '#4A9EE0'], // 深蓝色渐变（第一列主色）
            ['#10B981', '#34D399'], // 绿色渐变（第二列）
            ['#F59E0B', '#FBBF24'], // 橙色渐变（第三列）
            ['#8B5CF6', '#A78BFA'], // 紫色渐变（第四列）
            ['#EF4444', '#F87171'], // 红色渐变（第五列）
            ['#06B6D4', '#22D3EE'], // 青色渐变（第六列）
            ['#EC4899', '#F472B6'], // 粉色渐变（第七列）
            ['#F97316', '#FB923C']  // 深橙色渐变（第八列）
        ];
    }

    // 单元格归一化：去掉所有空白并转小写，用于整格精确匹配
    normalizeCell(value) {
        if (value === undefined || value === null) return '';
        return String(value).replace(/\s+/g, '').toLowerCase();
    }

    // "总体"行：选项整格等于下列关键词之一（"全部都用过""Small"不算）
    isTotalOption(option) {
        const keywords = ['总体', '汇总', '合计', '总计', '全部', 'total', 'summary', 'all'];
        return keywords.includes(this.normalizeCell(option));
    }

    // "平均分"行：统计量，不是选项
    isAverageOption(option) {
        const keywords = ['平均分', '平均值', '平均数', '均值', '平均', 'mean', 'average', 'avg'];
        return keywords.includes(this.normalizeCell(option));
    }

    // 把单元格解析为数值，"35.2%" 解析为 35.2，空值或非数值返回 null
    parseNumber(value) {
        if (value === undefined || value === null || value === '') return null;
        const num = parseFloat(String(value).replace(/,/g, '').replace('%', '').trim());
        return isNaN(num) || !isFinite(num) ? null : num;
    }

    // 是否为整体人群列（如"整体人群 - 百分比""整体""参与人数-百分比"）
    isOverallColumn(columnName) {
        if (!columnName || this.isMergedColumn(columnName)) return false;
        const name = String(columnName);
        const prefix = this.getColumnPrefix(name) || name;
        return /整体|参与人数|总体|全体|^全部$|^total$|^overall$/i.test(prefix) && !/[?？]/.test(name);
    }

    // 总体行里某列的总人数。整体人群列在总体行写的是百分比（100%），这时改取同一行第 3 列（回答人数）
    resolveTotalCount(row, colName) {
        if (!row) return 0;
        const raw = row[colName];
        const value = this.parseNumber(raw);
        const hasPercent = String(raw ?? '').includes('%');
        const overall = this.isOverallColumn(colName);
        const firstDataColumn = this.rawHeaders && colName === this.rawHeaders[3];
        if (this.rawHeaders && this.rawHeaders.length > 2 &&
            ((hasPercent && (overall || firstDataColumn)) || (overall && value !== null && value <= 1))) {
            const count = this.parseNumber(row[this.rawHeaders[2]]);
            if (count !== null && count > 0) return count;
        }
        return value === null ? 0 : value;
    }

    // 提示框里的样本量：有同名"回答人数"列时直接读该选项的人数，否则用百分比乘总人数
    getSampleSize(questionData, colName, optionName, percentage) {
        if (this.rawData && this.rawHeaders && /百分比$/.test(colName)) {
            const peopleColumnName = colName.replace(/百分比$/, '回答人数');
            if (peopleColumnName !== colName && this.rawHeaders.includes(peopleColumnName)) {
                const questionColumn = this.rawHeaders[0];
                const optionColumn = this.rawHeaders[1];
                const matchingRow = this.rawData.find(row =>
                    row[questionColumn] === questionData.question &&
                    row[optionColumn] === optionName
                );
                const count = matchingRow ? this.parseNumber(matchingRow[peopleColumnName]) : null;
                if (count !== null && count > 0) return count;
            }
        }
        const totalPeople = questionData.totalPeople && questionData.totalPeople[colName];
        if (totalPeople && totalPeople > 0) {
            return (percentage * totalPeople) / 100;
        }
        return 0;
    }

    // 列名里的维度前缀："城市等级 - 一线" 取 "城市等级"，没有前缀返回空串
    getColumnPrefix(columnName) {
        const match = String(columnName || '').match(/^(.+?)\s+-\s+(.+)$/);
        return match ? match[1].trim() : '';
    }

    // 没有维度前缀的列按关键词兜底归组
    categorizeByKeyword(column) {
        const name = String(column);
        if (/整体|参与人数|总体|全体|^全部$|^total$|^overall$/i.test(name) && !/[?？]/.test(name)) return '整体';
        if (/收入/.test(name)) return '收入';
        if (/城市级别|城市等级|城市分级|城市线级|^(一线|新一线|二线|三线|四线|五线)/.test(name)) return '城市级别';
        if (/性别|^(男|女|男性|女性)$/.test(name)) return '性别';
        if (/年龄|\d+\s*岁/.test(name)) return '年龄';
        if (/学历|初中|高中|中专|大专|专科|本科|硕士|博士|研究生/.test(name)) return '学历';
        if (/职业/.test(name)) return '职业';
        if (/行业/.test(name)) return '行业';
        if (/区域|地区/.test(name)) return '区域';
        return '其他';
    }

    // 处理列名显示，将"参与人数-百分比"替换为"全国"
    formatColumnName(columnName) {
        if (!columnName) return '';
        
        // 如果列名是"参与人数-百分比"，替换为"全国"
        if (columnName === '参与人数-百分比') {
            return '全国';
        }
        
        return columnName;
    }
    
    // 处理趋势图横坐标列名显示，删除"整体 - "和"整体-"前缀
    formatTrendColumnName(columnName) {
        if (!columnName) return '';
        
        // 如果列名是"参与人数-百分比"，替换为"全国"
        if (columnName === '参与人数-百分比') {
            return '全国';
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
    
    // 处理标题文本，实现简单换行（第一行40字，后续行不超过第一行字数）
    processTitleText(title) {
        if (!title) return '';
        
        const firstLineMaxChars = 33; // 第一行最多33个字符
        
        // 如果标题长度小于等于33个字符，直接返回
        if (title.length <= firstLineMaxChars) {
            return title;
        }
        
        const lines = [];
        let remainingText = title;
        
        // 处理第一行（32字）
        const firstLine = remainingText.substring(0, firstLineMaxChars);
        lines.push(firstLine);
        remainingText = remainingText.substring(firstLineMaxChars);
        
        // 处理后续行（字数不超过第一行）
        const maxCharsPerLine = firstLine.length; // 后续行最多字符数等于第一行字符数
        
        while (remainingText.length > 0) {
            // 如果剩余文本长度小于等于每行最大字符数，直接作为最后一行
            if (remainingText.length <= maxCharsPerLine) {
                lines.push(remainingText);
                break;
            }
            
            // 在最大字符数处强制断开
            const line = remainingText.substring(0, maxCharsPerLine);
            lines.push(line);
            remainingText = remainingText.substring(maxCharsPerLine);
        }
        
        return lines.join('\n');
    }
    
    // 获取问题的选项列表
    getQuestionOptions(questionOrder) {
        const question = this.allQuestions.find(q => q.order === questionOrder);
        if (!question) return [];
        return question.optionOrder || Object.keys(question.options);
    }
    
    // 获取问题数据
    getQuestionData(questionOrder) {
        return this.allQuestions.find(q => q.order === questionOrder);
    }
    
    // 添加选项合并配置
    addMergedOption(questionOrder, mergedName, selectedOptions, hideOriginal = true) {
        if (!this.mergedOptions[questionOrder]) {
            this.mergedOptions[questionOrder] = [];
        }
        
        // 检查是否已存在同名合并选项
        const existingIndex = this.mergedOptions[questionOrder].findIndex(m => m.name === mergedName);
        if (existingIndex > -1) {
            // 更新现有配置
            this.mergedOptions[questionOrder][existingIndex] = {
                name: mergedName,
                options: selectedOptions,
                hideOriginal: hideOriginal
            };
        } else {
            // 添加新配置
            this.mergedOptions[questionOrder].push({
                name: mergedName,
                options: selectedOptions,
                hideOriginal: hideOriginal
            });
        }
    }
    
    // 删除选项合并配置
    deleteMergedOption(questionOrder, mergedName) {
        if (!this.mergedOptions[questionOrder]) return;
        
        this.mergedOptions[questionOrder] = this.mergedOptions[questionOrder].filter(
            m => m.name !== mergedName
        );
        
        // 如果该问题没有合并配置了，删除该问题的键
        if (this.mergedOptions[questionOrder].length === 0) {
            delete this.mergedOptions[questionOrder];
        }
    }
    
    // 清除某个问题的所有合并选项配置（复原功能）
    clearAllMergedOptions(questionOrder) {
        if (this.mergedOptions[questionOrder]) {
            delete this.mergedOptions[questionOrder];
        }
    }
    
    // 获取问题的合并选项配置
    getMergedOptions(questionOrder) {
        return this.mergedOptions[questionOrder] || [];
    }
    
    // 应用选项合并到问题数据
    applyOptionMerging(questionData, questionOrder) {
        const mergedConfigs = this.getMergedOptions(questionOrder);
        if (mergedConfigs.length === 0) {
            return questionData;
        }
        
        // 创建新的问题数据副本
        const newQuestionData = {
            ...questionData,
            options: { ...questionData.options },
            optionOrder: [...(questionData.optionOrder || [])]
        };
        
        // 处理每个合并配置
        mergedConfigs.forEach(config => {
            const { name, options, hideOriginal } = config;
            
            // 计算合并后的值（每列分别计算）
            const mergedValues = {};
            Object.keys(newQuestionData.options).forEach(optionName => {
                if (options.includes(optionName)) {
                    Object.keys(newQuestionData.options[optionName]).forEach(colName => {
                        if (!mergedValues[colName]) {
                            mergedValues[colName] = 0;
                        }
                        mergedValues[colName] += newQuestionData.options[optionName][colName] || 0;
                    });
                }
            });
            
            // 添加合并后的选项
            newQuestionData.options[name] = mergedValues;
            
            // 如果需要隐藏原选项，从optionOrder中移除
            if (hideOriginal) {
                newQuestionData.optionOrder = newQuestionData.optionOrder.filter(
                    opt => !options.includes(opt)
                );
            }
            
            // 将合并选项添加到optionOrder的开头
            if (!newQuestionData.optionOrder.includes(name)) {
                newQuestionData.optionOrder.unshift(name);
            }
        });
        
        return newQuestionData;
    }
    
    // 获取图表的颜色配置
    getChartColors(questionOrder, columnName) {
        if (!this.chartColors[questionOrder]) {
            return null;
        }
        return this.chartColors[questionOrder][columnName] || null;
    }
    
    // 设置图表的颜色配置
    setChartColor(questionOrder, columnName, colors) {
        if (!this.chartColors[questionOrder]) {
            this.chartColors[questionOrder] = {};
        }
        this.chartColors[questionOrder][columnName] = colors;
    }
    
    // 获取图表的网格线设置
    getGridSettings(questionOrder) {
        return this.chartGridSettings[questionOrder] || { showGrid: true, showAxisLine: true, showAxisTick: true, showAxisLabel: true, showNumericLabel: true };
    }
    
    // 设置图表的网格线显示
    setGridSettings(questionOrder, settings) {
        this.chartGridSettings[questionOrder] = settings;
    }
    
    // 设置重新计算占比的配置
    setRecalculatedOptions(questionOrder, selectedOptions) {
        this.recalculatedOptions[questionOrder] = {
            selectedOptions: selectedOptions,
            enabled: true
        };
    }
    
    // 获取重新计算占比的配置
    getRecalculatedOptions(questionOrder) {
        return this.recalculatedOptions[questionOrder] || null;
    }
    
    // 清除重新计算占比的配置
    clearRecalculatedOptions(questionOrder) {
        if (this.recalculatedOptions[questionOrder]) {
            delete this.recalculatedOptions[questionOrder];
        }
    }
    
    // 应用重新计算占比到问题数据
    applyRecalculatedPercentages(questionData, questionOrder) {
        const recalcConfig = this.getRecalculatedOptions(questionOrder);
        if (!recalcConfig || !recalcConfig.enabled) {
            return questionData;
        }
        
        const selectedOptions = recalcConfig.selectedOptions;
        if (!selectedOptions || selectedOptions.length === 0) {
            return questionData;
        }
        
        // 创建新的问题数据副本
        const newQuestionData = {
            ...questionData,
            options: {},
            optionOrder: [...selectedOptions] // 只保留选中的选项
        };
        
        // 对每一列分别重新计算占比
        this.selectedColumns.forEach(colName => {
            // 计算选中选项的总和
            let total = 0;
            selectedOptions.forEach(optionName => {
                if (questionData.options[optionName] && questionData.options[optionName][colName]) {
                    total += questionData.options[optionName][colName];
                }
            });
            
            // 重新计算每个选项的占比
            selectedOptions.forEach(optionName => {
                if (!newQuestionData.options[optionName]) {
                    newQuestionData.options[optionName] = {};
                }
                
                if (questionData.options[optionName] && questionData.options[optionName][colName]) {
                    const originalValue = questionData.options[optionName][colName];
                    // 重新计算占比：(原值 / 总和) * 100
                    newQuestionData.options[optionName][colName] = total > 0 ? (originalValue / total) * 100 : 0;
                } else {
                    newQuestionData.options[optionName][colName] = 0;
                }
            });
        });
        
        return newQuestionData;
    }
    
    // 获取所有打分题：表中带"平均分"行且有选项行的题，以及题干写明平均分值的题（如"满意度（平均3.6）"）。
    // 只有平均分、没有选项行的题是数值填空题，不算打分题。表中完全没有"平均分"行时，沿用题干包含"平均"的旧规则。
    getScoringQuestions() {
        const hasAverageRows = this.allQuestions.some(q => q.averages);
        return this.allQuestions.filter(q => {
            if (this.isAverageOnlyQuestion(q)) return false;
            if (q.averages) return true;
            return hasAverageRows ? /平均\s*\d/.test(q.question) : q.question.includes('平均');
        });
    }
    
    // 生成打分题分析图表（支持多列对比）
    renderMergedChart(selectedQuestions, chartType = 'barHorizontal', customTitle = '打分题分值分布') {
        if (!selectedQuestions || selectedQuestions.length === 0) {
            return null;
        }
        
        // 创建合并图表的容器ID
        const mergedChartId = 'merged-chart-container';
        
        // 准备合并数据 - 每个题目作为一个选项，每个列作为一个系列
        const mergedData = {
            question: customTitle || '打分题分值分布',
            order: -1,
            options: {},
            optionOrder: [],
            totalPeople: {},
            isScoringChart: true // 标记为打分题图表
        };
        
        // 为每个选中的列初始化totalPeople
        this.selectedColumns.forEach(colName => {
            mergedData.totalPeople[colName] = 5; // 设置为5，因为打分题通常是1-5分
        });
        
        // 收集所有选中题目的数据
        selectedQuestions.forEach(questionOrder => {
            const questionData = this.getQuestionData(questionOrder);
            if (!questionData) {
                console.warn(`未找到问题数据: questionOrder=${questionOrder}`);
                return;
            }
            
            console.log('处理题目:', questionData.question);
            
            // 处理题干：只保留冒号后的内容
            let optionName = questionData.question;
            
            // 先去掉平均分值部分
            optionName = questionData.question
                .replace(/[（(]平均\s*\d+\.?\d*[）)]/g, '')
                .replace(/平均\s*\d+\.?\d*/g, '')
                .trim();
            
            // 如果包含冒号，只保留冒号后的内容
            const colonIndex = optionName.indexOf('：');
            if (colonIndex !== -1) {
                optionName = optionName.substring(colonIndex + 1).trim();
            } else {
                // 尝试英文冒号
                const colonIndexEn = optionName.indexOf(':');
                if (colonIndexEn !== -1) {
                    optionName = optionName.substring(colonIndexEn + 1).trim();
                }
            }
            
            console.log('选项名称:', optionName);
            
            mergedData.optionOrder.push(optionName);
            
            // 为每个列计算该题目的加权平均分
            mergedData.options[optionName] = {};
            
            this.selectedColumns.forEach(colName => {
                // 表中有"平均分"行时直接使用
                if (questionData.averages && questionData.averages[colName] !== undefined) {
                    mergedData.options[optionName][colName] = questionData.averages[colName];
                    return;
                }
                
                // 尝试根据选项分值和占比计算加权平均分
                const calculatedScore = this.calculateWeightedScore(questionData, colName);
                
                if (calculatedScore !== null) {
                    // 如果成功计算出加权平均分，使用计算结果
                    mergedData.options[optionName][colName] = calculatedScore;
                    console.log(`  ${colName}: ${calculatedScore.toFixed(2)} (加权平均分)`);
                } else {
                    // 否则计算该题目所有选项的平均值
                    const optionValues = Object.values(questionData.options).map(opt => opt[colName] || 0);
                    const avgValue = optionValues.length > 0 
                        ? optionValues.reduce((sum, val) => sum + val, 0) / optionValues.length 
                        : 0;
                    mergedData.options[optionName][colName] = avgValue;
                    console.log(`  ${colName}: ${avgValue.toFixed(2)} (简单平均值)`);
                }
            });
        });
        
        console.log('打分题分析数据:', mergedData);
        
        return {
            chartId: mergedChartId,
            data: mergedData
        };
    }
    
    // 根据选项分值和占比计算加权平均分
    calculateWeightedScore(questionData, columnName) {
        if (!questionData || !questionData.options) {
            return null;
        }
        
        // 定义常见的打分选项及其对应分值
        const scoreMapping = {
            // 1-5分制
            '非常不满意': 1, '很不满意': 1, '非常不同意': 1, '完全不同意': 1, '非常不合理': 1,
            '不满意': 2, '不同意': 2, '不合理': 2,
            '一般': 3, '中立': 3, '普通': 3,
            '满意': 4, '同意': 4, '合理': 4,
            '非常满意': 5, '很满意': 5, '非常同意': 5, '完全同意': 5, '非常合理': 5,
            
            // 推荐度
            '肯定不会': 1, '绝对不会': 1,
            '可能不会': 2, '不太会': 2,
            '不确定': 3, '说不准': 3,
            '可能会': 4, '会': 4,
            '肯定会': 5, '绝对会': 5,
            
            // 频率
            '从不': 1, '从来不': 1,
            '很少': 2, '偶尔': 2,
            '有时': 3, '一般': 3,
            '经常': 4, '常常': 4,
            '总是': 5, '一直': 5,
            
            // 程度
            '非常低': 1, '很低': 1,
            '较低': 2, '比较低': 2,
            '中等': 3, '一般': 3,
            '较高': 4, '比较高': 4,
            '非常高': 5, '很高': 5
        };
        
        let totalWeightedScore = 0;
        let totalPercentage = 0;
        let hasValidData = false;
        
        // 遍历所有选项，计算加权分值
        Object.entries(questionData.options).forEach(([optionName, columnData]) => {
            // 获取该选项在指定列的占比
            const percentage = columnData[columnName];
            
            if (percentage === undefined || percentage === null || isNaN(percentage)) {
                return;
            }
            
            // 尝试从选项名称中匹配分值
            let score = null;
            
            // 1. 先尝试精确匹配
            if (scoreMapping[optionName] !== undefined) {
                score = scoreMapping[optionName];
            }
            
            // 2. 尝试模糊匹配（包含关键词）
            if (score === null) {
                for (const [key, value] of Object.entries(scoreMapping)) {
                    if (optionName.includes(key)) {
                        score = value;
                        break;
                    }
                }
            }
            
            // 3. 尝试从选项名称中提取数字（如"1分"、"2"等）
            if (score === null) {
                const numberMatch = optionName.match(/(\d+)\s*分?/);
                if (numberMatch) {
                    const num = parseInt(numberMatch[1]);
                    if (num >= 1 && num <= 5) {
                        score = num;
                    }
                }
            }
            
            if (score !== null) {
                totalWeightedScore += score * percentage;
                totalPercentage += percentage;
                hasValidData = true;
                console.log(`    选项"${optionName}": 分值=${score}, 占比=${percentage.toFixed(1)}%, 加权=${(score * percentage).toFixed(2)}`);
            }
        });
        
        // 如果有有效数据且总占比大于0，返回加权平均分
        if (hasValidData && totalPercentage > 0) {
            const weightedAverage = totalWeightedScore / totalPercentage;
            console.log(`    总加权分值=${totalWeightedScore.toFixed(2)}, 总占比=${totalPercentage.toFixed(1)}%, 加权平均分=${weightedAverage.toFixed(2)}`);
            return weightedAverage;
        }
        
        return null;
    }
    
    // 打开选项趋势图弹窗
    openOptionTrendModal(questionOrder) {
        const questionData = this.getQuestionData(questionOrder);
        if (!questionData) {
            console.error('未找到问题数据:', questionOrder);
            return;
        }
        
        // 创建弹窗HTML
        const modalHtml = `
            <div id="optionTrendModal" class="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50" onclick="if(event.target.id === 'optionTrendModal') app.closeOptionTrendModal()">
                <div class="bg-white rounded-2xl shadow-2xl w-11/12 max-w-6xl max-h-[90vh] overflow-hidden" onclick="event.stopPropagation()">
                    <!-- 标题栏 -->
                    <div class="bg-gradient-to-r from-blue-600 to-cyan-600 px-6 py-4 flex items-center justify-between">
                        <div class="flex items-center space-x-3 flex-1">
                            <i class="fas fa-chart-line text-2xl text-white"></i>
                            <input type="text" 
                                   id="trendChartTitle-${questionOrder}"
                                   placeholder="输入自定义标题（可选）"
                                   value="${this.trendChartTitles[questionOrder] || ''}"
                                   class="flex-1 px-4 py-2 bg-white bg-opacity-20 text-white placeholder-white placeholder-opacity-70 rounded-lg border-2 border-white border-opacity-30 focus:border-opacity-100 focus:outline-none focus:ring-2 focus:ring-white focus:ring-opacity-50 transition-all"
                                   onchange="app.updateTrendChartTitle(${questionOrder}, this.value)">
                        </div>
                        <button onclick="app.closeOptionTrendModal()" class="text-white hover:text-gray-200 transition-colors ml-4">
                            <i class="fas fa-times text-2xl"></i>
                        </button>
                    </div>
                    
                    <!-- 内容区 -->
                    <div class="p-6 overflow-y-auto max-h-[calc(90vh-80px)]">
                        <!-- 题目标题 -->
                        <div class="bg-gradient-to-r from-blue-50 to-cyan-50 rounded-lg p-4 mb-6">
                            <h4 class="text-lg font-bold text-gray-800 mb-2">
                                <i class="fas fa-question-circle text-blue-600 mr-2"></i>题目
                            </h4>
                            <p class="text-gray-700">${this.escapeHtml(questionData.question)}</p>
                        </div>
                        
                        <!-- 选项选择区 -->
                        <div class="bg-white rounded-lg border-2 border-blue-200 p-4 mb-6">
                            <div class="flex items-center justify-between mb-3">
                                <h4 class="text-base font-bold text-gray-800">
                                    <i class="fas fa-list text-blue-600 mr-2"></i>选择要查看趋势的选项
                                </h4>
                                <div class="flex items-center space-x-2">
                                    <label class="flex items-center space-x-2 px-3 py-2 bg-gradient-to-r from-green-50 to-emerald-50 rounded-lg cursor-pointer hover:from-green-100 hover:to-emerald-100 transition-colors border-2 border-green-300">
                                        <input type="checkbox" 
                                               id="showSumTrend"
                                               class="w-4 h-4 text-green-600 rounded focus:ring-2 focus:ring-green-500" 
                                               onchange="app.updateOptionTrendChart(${questionOrder})">
                                        <span class="text-sm font-bold text-green-700">
                                            <i class="fas fa-plus-circle mr-1"></i>显示加总趋势
                                        </span>
                                    </label>
                                </div>
                            </div>
                            <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
                                ${questionData.optionOrder.map(optionName => `
                                    <label class="flex items-center space-x-2 px-3 py-2 bg-gray-50 rounded-lg cursor-pointer hover:bg-blue-50 transition-colors border-2 border-transparent hover:border-blue-300">
                                        <input type="checkbox" 
                                               class="option-trend-checkbox w-4 h-4 text-blue-600 rounded focus:ring-2 focus:ring-blue-500" 
                                               value="${this.escapeHtml(optionName)}"
                                               onchange="app.updateOptionTrendChart(${questionOrder})">
                                        <span class="text-sm text-gray-700">${this.escapeHtml(optionName)}</span>
                                    </label>
                                `).join('')}
                            </div>
                            <p class="text-xs text-gray-500 mt-3">
                                <i class="fas fa-info-circle mr-1"></i>可以选择多个选项进行对比，勾选"显示加总趋势"可查看所有选中选项的加总值
                            </p>
                        </div>
                        
                        <!-- 趋势图容器 -->
                        <div class="bg-white rounded-lg border-2 border-blue-200 p-4">
                            <div id="optionTrendChart" style="width: 100%; height: 500px;"></div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // 添加到页面
        const existingModal = document.getElementById('optionTrendModal');
        if (existingModal) {
            existingModal.remove();
        }
        document.body.insertAdjacentHTML('beforeend', modalHtml);
        
        // 初始化图表（空图表）
        this.initOptionTrendChart(questionOrder);
    }
    
    // 初始化选项趋势图
    initOptionTrendChart(questionOrder) {
        const container = document.getElementById('optionTrendChart');
        if (!container) return;
        
        const chart = echarts.init(container);
        this.charts['optionTrendChart'] = chart;
        
        // 显示提示信息
        chart.setOption({
            title: {
                text: '请选择要查看的选项',
                left: 'center',
                top: 'center',
                textStyle: {
                    fontSize: 18,
                    color: '#999'
                }
            }
        });
    }
    
    // 更新选项趋势图
    updateOptionTrendChart(questionOrder) {
        const questionData = this.getQuestionData(questionOrder);
        if (!questionData) return;
        
        // 获取选中的选项
        const checkboxes = document.querySelectorAll('.option-trend-checkbox:checked');
        const selectedOptions = Array.from(checkboxes).map(cb => cb.value);
        
        // 检查是否显示加总趋势
        const showSumTrend = document.getElementById('showSumTrend')?.checked || false;
        
        if (selectedOptions.length === 0 && !showSumTrend) {
            // 如果没有选中任何选项，显示提示
            this.initOptionTrendChart(questionOrder);
            return;
        }
        
        const chart = this.charts['optionTrendChart'];
        if (!chart) return;
        
        // 对列进行时间排序
        const sortedColumns = this.sortColumnsByTime(this.selectedColumns);
        
        // 准备数据 - 使用排序后的列，并使用formatTrendColumnName删除"整体 - "前缀
        const xAxisData = sortedColumns.map(col => this.formatTrendColumnName(col));
        
        // 颜色方案
        const colors = [
            '#0078D4', '#10B981', '#F59E0B', '#8B5CF6', 
            '#EF4444', '#06B6D4', '#EC4899', '#F97316'
        ];
        
        // 为每个选中的选项创建一个系列
        const series = selectedOptions.map((optionName, index) => {
            const data = sortedColumns.map(colName => {
                return questionData.options[optionName][colName] || 0;
            });
            
            return {
                name: optionName,
                type: 'line',
                data: data,
                smooth: true,
                symbol: 'circle',
                symbolSize: 8,
                lineStyle: {
                    width: 3
                },
                itemStyle: {
                    color: colors[index % colors.length]
                },
                emphasis: {
                    focus: 'series',
                    itemStyle: {
                        borderColor: '#fff',
                        borderWidth: 2,
                        shadowBlur: 10,
                        shadowColor: 'rgba(0,0,0,0.3)'
                    }
                },
                label: {
                    show: true,
                    position: 'top',
                    fontSize: 12,
                    fontWeight: 'bold',
                    formatter: '{c}%'
                }
            };
        });
        
        // 如果勾选了"显示加总趋势"，添加加总系列
        if (showSumTrend && selectedOptions.length > 0) {
            const sumData = sortedColumns.map(colName => {
                let sum = 0;
                selectedOptions.forEach(optionName => {
                    sum += questionData.options[optionName][colName] || 0;
                });
                return sum;
            });
            
            series.push({
                name: '加总',
                type: 'line',
                data: sumData,
                smooth: true,
                symbol: 'diamond',
                symbolSize: 10,
                lineStyle: {
                    width: 4,
                    type: 'solid'
                },
                itemStyle: {
                    color: '#FF6B6B',
                    borderColor: '#fff',
                    borderWidth: 2
                },
                emphasis: {
                    focus: 'series',
                    itemStyle: {
                        borderWidth: 3,
                        shadowBlur: 15,
                        shadowColor: 'rgba(255,107,107,0.5)'
                    }
                },
                label: {
                    show: true,
                    position: 'top',
                    fontSize: 13,
                    fontWeight: 'bold',
                    color: '#FF6B6B',
                    formatter: function(params) {
                        return parseFloat(params.value).toFixed(1) + '%';
                    }
                },
                z: 10 // 确保加总线在最上层
            });
        }
        
        // 准备图例数据
        const legendData = [...selectedOptions];
        if (showSumTrend && selectedOptions.length > 0) {
            legendData.push('加总');
        }
        
        // 设置图表配置
        const option = {
            title: {
                text: this.trendChartTitles[questionOrder] || '选项趋势对比',
                left: 'center',
                top: 10,
                textStyle: {
                    fontSize: 18,
                    fontWeight: 'bold',
                    color: '#333'
                }
            },
            tooltip: {
                trigger: 'axis',
                axisPointer: {
                    type: 'cross',
                    label: {
                        backgroundColor: '#6a7985'
                    }
                },
                formatter: (params) => {
                    let result = params[0].axisValue + '<br/>';
                    params.forEach(param => {
                        result += `${param.marker} ${param.seriesName}: ${parseFloat(param.value).toFixed(1)}%<br/>`;
                    });
                    return result;
                },
                backgroundColor: 'rgba(255, 255, 255, 0.95)',
                borderColor: '#ccc',
                borderWidth: 1,
                textStyle: {
                    color: '#333'
                }
            },
            legend: {
                data: legendData,
                top: 50,
                left: 'center',
                textStyle: {
                    fontSize: 12,
                    fontWeight: 'bold'
                },
                type: 'scroll',
                pageButtonPosition: 'end'
            },
            grid: {
                left: '3%',
                right: '4%',
                bottom: '3%',
                top: legendData.length > 4 ? '25%' : '20%',
                containLabel: true
            },
            xAxis: {
                type: 'category',
                data: xAxisData,
                boundaryGap: false,
                axisLabel: {
                    fontSize: 12,
                    fontWeight: 'bold',
                    color: '#333',
                    interval: 0, // 显示所有标签
                    rotate: 0
                },
                axisLine: {
                    lineStyle: {
                        color: '#ccc'
                    }
                }
            },
            yAxis: {
                type: 'value',
                name: '占比 (%)',
                nameTextStyle: {
                    fontSize: 12,
                    fontWeight: 'bold',
                    color: '#666'
                },
                axisLabel: {
                    formatter: '{value}%',
                    fontSize: 11,
                    color: '#666'
                },
                axisLine: {
                    lineStyle: {
                        color: '#ccc'
                    }
                },
                splitLine: {
                    lineStyle: {
                        type: 'dashed',
                        color: '#e5e5e5'
                    }
                }
            },
            series: series
        };
        
        chart.setOption(option, true);
        
        // 响应式调整
        window.addEventListener('resize', () => {
            if (chart) {
                chart.resize();
            }
        });
    }
    
    // 对列名按时间顺序排序
    sortColumnsByTime(columns) {
        // 创建列名副本
        const sortedColumns = [...columns];
        
        // 定义排序函数
        sortedColumns.sort((a, b) => {
            // 提取年份和季度信息
            const extractYearQuarter = (colName) => {
                // 匹配格式：24年Q2, 25年Q3, 参与人数 - 24年Q2 等
                const match = colName.match(/(\d{2})年Q(\d)/);
                if (match) {
                    const year = parseInt(match[1]);
                    const quarter = parseInt(match[2]);
                    // 返回一个可比较的数值：年份*10 + 季度
                    return year * 10 + quarter;
                }
                // 如果没有匹配到，返回一个很大的数，放在最后
                return 9999;
            };
            
            const timeA = extractYearQuarter(a);
            const timeB = extractYearQuarter(b);
            
            return timeA - timeB;
        });
        
        return sortedColumns;
    }
    
    // 关闭选项趋势图弹窗
    closeOptionTrendModal() {
        const modal = document.getElementById('optionTrendModal');
        if (modal) {
            // 销毁图表
            if (this.charts['optionTrendChart']) {
                this.charts['optionTrendChart'].dispose();
                delete this.charts['optionTrendChart'];
            }
            modal.remove();
        }
    }
}