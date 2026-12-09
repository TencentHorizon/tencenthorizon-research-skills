import { FileHandler } from "./fileHandler.js";
import { DataAnalyzer } from "./dataAnalyzer.js";
import { ChartRenderer } from "./chartRenderer.js";
import { TableRenderer } from "./tableRenderer.js";
import { IntelligentAnalyzer } from "./intelligentAnalyzer.js";

class ExcelAnalyzerApp {
    constructor() {
        this.data = null;
        this.headers = [];
        this.currentPage = 1;
        this.rowsPerPage = 20;
        this.filteredData = null;
        this.pendingDownload = null; // 存储待下载的图表信息
        this.mergedChartData = null; // 存储合并图表的数据
        
        this.fileHandler = new FileHandler();
        this.dataAnalyzer = new DataAnalyzer();
        this.chartRenderer = new ChartRenderer();
        this.tableRenderer = new TableRenderer();
        this.intelligentAnalyzer = new IntelligentAnalyzer();
        
        this.init();
    }
    
    init() {
        this.setupEventListeners();
        this.setupDragAndDrop();
        this.loadPreloadedData();
    }
    
    // 加载预先内联到页面中的数据（由 build_report.py 注入 window.__SURVEY_DATA__）
    loadPreloadedData() {
        const pre = window.__SURVEY_DATA__;
        if (!pre || !pre.data || !pre.data.length) return;
        try {
            this.data = pre.data;
            this.headers = pre.headers;
            this.filteredData = pre.data;
            this.displayData();
            this.hideUploadArea();
        } catch (err) {
            console.error("预加载数据失败:", err);
        }
    }
    
    setupEventListeners() {
        const fileInput = document.getElementById('fileInput');
        const tabButtons = document.querySelectorAll('.tab-btn');
        
        fileInput.addEventListener('change', (e) => this.handleFileSelect(e));
        
        tabButtons.forEach(btn => {
            btn.addEventListener('click', (e) => this.switchTab(e.target.closest('.tab-btn').dataset.tab));
        });
    }
    
    setupDragAndDrop() {
        const uploadArea = document.getElementById('uploadArea');
        
        uploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadArea.classList.add('border-indigo-500', 'bg-indigo-50');
        });
        
        uploadArea.addEventListener('dragleave', () => {
            uploadArea.classList.remove('border-indigo-500', 'bg-indigo-50');
        });
        
        uploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadArea.classList.remove('border-indigo-500', 'bg-indigo-50');
            
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                this.processFile(files[0]);
            }
        });
    }
    
    async handleFileSelect(event) {
        const file = event.target.files[0];
        if (file) {
            await this.processFile(file);
        }
    }
    
    async processFile(file) {
        this.showLoading(true);
        
        try {
            const result = await this.fileHandler.readFile(file);
            this.data = result.data;
            this.headers = result.headers;
            this.filteredData = this.data;
            
            this.displayData();
            this.hideUploadArea();
            this.showLoading(false);
            
            this.showNotification('文件上传成功！', 'success');
        } catch (error) {
            console.error('文件处理错误:', error);
            alert('文件读取失败，请确保文件格式正确！');
            this.showLoading(false);
        }
    }
    
    displayData() {
        this.updateStatsCards();
        this.renderTable();
        this.renderPagination();
        this.setupTableSearch();
        this.dataAnalyzer.analyzeData(this.data, this.headers);
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        setTimeout(() => {
            this.switchTab('charts');
        }, 100);
    }
    
    updateStatsCards() {
        const stats = this.dataAnalyzer.getBasicStats(this.data, this.headers);
        
        document.getElementById('totalRows').textContent = stats.totalRows;
        document.getElementById('totalCols').textContent = stats.totalCols;
        
        document.getElementById('statsCards').classList.remove('hidden');
        document.getElementById('tabsContainer').classList.remove('hidden');
    }
    
    switchTab(tabName) {
        const tabs = document.querySelectorAll('.tab-content');
        const buttons = document.querySelectorAll('.tab-btn');
        
        tabs.forEach(tab => {
            tab.classList.remove('active');
            tab.classList.add('hidden');
        });
        
        buttons.forEach(btn => {
            btn.classList.remove('active');
        });
        
        // 检查是否有数据，如果没有数据，不切换标签页
        if (!this.data && tabName !== 'charts') {
            this.showNotification('请先上传数据文件', 'error');
            return;
        }
        
        document.getElementById(tabName).classList.remove('hidden');
        document.getElementById(tabName).classList.add('active');
        
        // 只有在不是首页（有数据的情况下）才隐藏首页提示信息
        if (this.data) {
            const homePageNotice = document.getElementById('homePageNotice');
            if (homePageNotice) {
                homePageNotice.style.display = 'none';
            }
        }
        
        if (tabName === 'dataTable' && this.data) {
            this.renderTable();
            this.renderPagination();
        }
        
        if (tabName === 'charts' && this.data) {
            setTimeout(() => {
                const chartTypeTabsContainer = document.getElementById('chartTypeTabsContainer');
                if (chartTypeTabsContainer) {
                    this.chartRenderer.renderChartTypeTabs(chartTypeTabsContainer);
                }
                const columnTabsContainer = document.getElementById('columnTabsContainer');
                if (columnTabsContainer) {
                    this.chartRenderer.renderColumnTabs(columnTabsContainer);
                }
                this.chartRenderer.renderAllCharts(this.data, this.headers);
            }, 100);
        }
        
        // 切换到简要分析标签页时，更新分析内容
        if (tabName === 'statistics' && this.data) {
            setTimeout(() => {
                this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
            }, 100);
        }
    }
    
    toggleColumn(columnName) {
        if (!this.data) return;
        
        console.log('切换列:', columnName);
        
        this.chartRenderer.toggleColumn(columnName);
        
        const columnTabsContainer = document.getElementById('columnTabsContainer');
        if (columnTabsContainer) {
            this.chartRenderer.renderColumnTabs(columnTabsContainer);
        }
        
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        const selectedColumns = this.chartRenderer.selectedColumns;
        this.showColumnChangeNotification(`已选择 ${selectedColumns.length} 列进行对比`);
        
        // 如果存在合并图表，自动更新合并图表
        if (this.mergedChartData) {
            this.updateMergedChartColumns();
        }
    }
    
    selectChartType(chartType) {
        if (!this.data) return;
        
        console.log('切换图表类型:', chartType);
        
        this.chartRenderer.setChartType(chartType);
        
        const chartTypeTabsContainer = document.getElementById('chartTypeTabsContainer');
        if (chartTypeTabsContainer) {
            this.chartRenderer.renderChartTypeTabs(chartTypeTabsContainer);
        }
        
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        const chartTypeNames = {
            'bar': '柱状图',
            'barHorizontal': '条形图',
            'line': '折线图',
            'pie': '饼图',
            'area': '面积图',
            'radar': '雷达图'
        };
        this.showNotification(`已切换到 ${chartTypeNames[chartType]}`, 'success');
    }
    
    // 切换降序排列
    toggleDescending() {
        if (!this.data) return;
        
        this.chartRenderer.toggleDescending();
        
        const chartTypeTabsContainer = document.getElementById('chartTypeTabsContainer');
        if (chartTypeTabsContainer) {
            this.chartRenderer.renderChartTypeTabs(chartTypeTabsContainer);
        }
        
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        const isDescending = this.chartRenderer.getDescending();
        this.showNotification(isDescending ? '已切换到降序排列' : '已切换到原始顺序', 'success');
    }
    
    // 搜索图表
    searchCharts(keyword) {
        if (!this.data) return;
        
        console.log('搜索图表:', keyword);
        
        this.chartRenderer.setSearchKeyword(keyword);
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
    }
    
    // 清空图表搜索
    clearChartSearch() {
        if (!this.data) return;
        
        this.chartRenderer.setSearchKeyword('');
        
        const searchInput = document.getElementById('chartSearchInput');
        if (searchInput) {
            searchInput.value = '';
        }
        
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        this.showNotification('已清空搜索', 'success');
    }
    
    // 清空列选择
    clearColumnSelection() {
        if (!this.data) return;
        
        this.chartRenderer.clearColumnSelection();
        
        const columnTabsContainer = document.getElementById('columnTabsContainer');
        if (columnTabsContainer) {
            this.chartRenderer.renderColumnTabs(columnTabsContainer);
        }
        
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        this.showNotification('已清空列选择，重置为默认列', 'success');
    }
    
    // 切换分类标签页
    switchCategory(category) {
        if (!this.data) return;
        
        // 设置当前激活的分类
        this.chartRenderer.activeCategory = category;
        
        // 重新渲染列选择器
        const columnTabsContainer = document.getElementById('columnTabsContainer');
        if (columnTabsContainer) {
            this.chartRenderer.renderColumnTabs(columnTabsContainer);
        }
    }
    
    // 搜索简要分析
    searchAnalysis(keyword) {
        if (!this.data) return;
        
        console.log('搜索简要分析:', keyword);
        
        this.intelligentAnalyzer.setSearchKeyword(keyword);
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        if (keyword && keyword.trim() !== '') {
            this.showNotification(`正在搜索"${keyword}"`, 'success');
        }
    }
    
    // 清空简要分析搜索
    clearAnalysisSearch() {
        if (!this.data) return;
        
        this.intelligentAnalyzer.setSearchKeyword('');
        
        const searchInput = document.getElementById('analysisSearchInput');
        if (searchInput) {
            searchInput.value = '';
        }
        
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        this.showNotification('已清空搜索', 'success');
    }
    
    // 打开下载弹窗
    downloadChart(chartId, questionTitle) {
        // 生成默认文件名
        const timestamp = new Date().toISOString().slice(0, 10).replace(/-/g, '');
        const safeTitle = questionTitle
            .replace(/[<>:"/\\|?*]/g, '')
            .substring(0, 30);
        const defaultFileName = `${safeTitle}_${timestamp}`;
        
        // 存储待下载信息
        this.pendingDownload = { chartId, questionTitle };
        
        // 设置默认文件名
        document.getElementById('downloadFileName').value = defaultFileName;
        
        // 显示弹窗
        document.getElementById('downloadPathModal').classList.remove('hidden');
    }
    
    // 关闭下载弹窗
    closeDownloadModal() {
        document.getElementById('downloadPathModal').classList.add('hidden');
        this.pendingDownload = null;
    }
    
    // 确认下载
    confirmDownload() {
        if (!this.pendingDownload) return;
        
        const fileName = document.getElementById('downloadFileName').value.trim();
        if (!fileName) {
            this.showNotification('请输入文件名', 'error');
            return;
        }
        
        // 执行实际下载
        this.chartRenderer.downloadChart(
            this.pendingDownload.chartId, 
            fileName
        );
        
        // 关闭弹窗
        this.closeDownloadModal();
    }
    
    showColumnChangeNotification(columnName) {
        const notification = document.createElement('div');
        notification.className = 'fixed top-20 right-6 bg-[#0078D4] text-white px-6 py-3 rounded-lg shadow-lg z-50 flex items-center space-x-2 fade-in';
        notification.innerHTML = `
            <i class="fas fa-check-circle"></i>
            <span>已切换到: <strong>${this.escapeHtml(columnName)}</strong></span>
        `;
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.opacity = '0';
            notification.style.transform = 'translateY(-20px)';
            notification.style.transition = 'all 0.3s ease-out';
            setTimeout(() => {
                document.body.removeChild(notification);
            }, 300);
        }, 3000);
    }
    
    showNotification(message, type = 'success') {
        const bgColor = type === 'success' ? 'bg-[#0078D4]' : 'bg-[#0078D4]';
        const icon = type === 'success' ? 'fa-check-circle' : 'fa-exclamation-circle';
        
        const notification = document.createElement('div');
        notification.className = `fixed top-20 right-6 ${bgColor} text-white px-6 py-3 rounded-lg shadow-lg z-50 flex items-center space-x-2 fade-in`;
        notification.innerHTML = `
            <i class="fas ${icon}"></i>
            <span>${this.escapeHtml(message)}</span>
        `;
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.opacity = '0';
            notification.style.transform = 'translateY(-20px)';
            notification.style.transition = 'all 0.3s ease-out';
            setTimeout(() => {
                if (notification.parentNode) {
                    document.body.removeChild(notification);
                }
            }, 300);
        }, 3000);
    }
    
    showDownloadSuccessNotification(fileName) {
        const downloadPath = '浏览器选择的保存位置或默认下载文件夹';
        
        const notification = document.createElement('div');
        notification.className = 'fixed top-20 right-6 bg-gradient-to-r from-[#0078D4] to-[#005A9E] text-white px-6 py-4 rounded-lg shadow-2xl z-50 fade-in max-w-md';
        notification.innerHTML = `
            <div class="flex items-start space-x-3">
                <i class="fas fa-check-circle text-2xl mt-1"></i>
                <div class="flex-1">
                    <div class="font-bold text-lg mb-1">图表下载成功！</div>
                    <div class="text-sm opacity-90 mb-2">
                        <i class="fas fa-file-image mr-1"></i>文件名: <strong>${this.escapeHtml(fileName)}</strong>
                    </div>
                    <div class="text-xs opacity-80 bg-white bg-opacity-20 rounded px-2 py-1">
                        <i class="fas fa-folder-open mr-1"></i>保存位置: ${downloadPath}
                    </div>
                    <div class="text-xs opacity-70 mt-2">
                        <i class="fas fa-info-circle mr-1"></i>提示: 按 Ctrl+J (Windows) 或 Cmd+Shift+J (Mac) 可查看下载记录
                    </div>
                </div>
                <button onclick="this.parentElement.parentElement.remove()" class="text-white hover:text-gray-200 transition-colors">
                    <i class="fas fa-times"></i>
                </button>
            </div>
        `;
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            if (notification.parentNode) {
                notification.style.opacity = '0';
                notification.style.transform = 'translateY(-20px)';
                notification.style.transition = 'all 0.3s ease-out';
                setTimeout(() => {
                    if (notification.parentNode) {
                        document.body.removeChild(notification);
                    }
                }, 300);
            }
        }, 5000);
    }
    
    getOperatingSystem() {
        const userAgent = window.navigator.userAgent;
        const platform = window.navigator.platform;
        const macosPlatforms = ['Macintosh', 'MacIntel', 'MacPPC', 'Mac68K'];
        const windowsPlatforms = ['Win32', 'Win64', 'Windows', 'WinCE'];
        const iosPlatforms = ['iPhone', 'iPad', 'iPod'];
        
        if (macosPlatforms.indexOf(platform) !== -1) {
            return 'Mac';
        } else if (iosPlatforms.indexOf(platform) !== -1) {
            return 'iOS';
        } else if (windowsPlatforms.indexOf(platform) !== -1) {
            return 'Windows';
        } else if (/Android/.test(userAgent)) {
            return 'Android';
        } else if (/Linux/.test(platform)) {
            return 'Linux';
        }
        
        return 'Unknown';
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    renderTable() {
        if (!this.filteredData || this.filteredData.length === 0) return;
        this.tableRenderer.renderTable(this.filteredData, this.headers, this.currentPage, this.rowsPerPage);
    }
    
    renderPagination() {
        if (!this.filteredData) return;
        
        const totalPages = Math.ceil(this.filteredData.length / this.rowsPerPage);
        const container = document.getElementById('paginationContainer');
        
        if (!container) return;
        
        let html = '';
        
        // 上一页按钮
        html += `<button class="pagination-btn ${this.currentPage === 1 ? 'opacity-50 cursor-not-allowed' : ''}" 
                        onclick="app.goToPage(${this.currentPage - 1})" 
                        ${this.currentPage === 1 ? 'disabled' : ''}>
                    <i class="fas fa-chevron-left"></i>
                </button>`;
        
        // 页码按钮
        const maxVisiblePages = 5;
        let startPage = Math.max(1, this.currentPage - Math.floor(maxVisiblePages / 2));
        let endPage = Math.min(totalPages, startPage + maxVisiblePages - 1);
        
        if (endPage - startPage < maxVisiblePages - 1) {
            startPage = Math.max(1, endPage - maxVisiblePages + 1);
        }
        
        if (startPage > 1) {
            html += `<button class="pagination-btn" onclick="app.goToPage(1)">1</button>`;
            if (startPage > 2) {
                html += `<span class="px-2 text-gray-500">...</span>`;
            }
        }
        
        for (let i = startPage; i <= endPage; i++) {
            html += `<button class="pagination-btn ${i === this.currentPage ? 'active' : ''}" 
                            onclick="app.goToPage(${i})">${i}</button>`;
        }
        
        if (endPage < totalPages) {
            if (endPage < totalPages - 1) {
                html += `<span class="px-2 text-gray-500">...</span>`;
            }
            html += `<button class="pagination-btn" onclick="app.goToPage(${totalPages})">${totalPages}</button>`;
        }
        
        // 下一页按钮
        html += `<button class="pagination-btn ${this.currentPage === totalPages ? 'opacity-50 cursor-not-allowed' : ''}" 
                        onclick="app.goToPage(${this.currentPage + 1})" 
                        ${this.currentPage === totalPages ? 'disabled' : ''}>
                    <i class="fas fa-chevron-right"></i>
                </button>`;
        
        container.innerHTML = html;
    }
    
    goToPage(page) {
        const totalPages = Math.ceil(this.filteredData.length / this.rowsPerPage);
        if (page < 1 || page > totalPages) return;
        
        this.currentPage = page;
        this.renderTable();
        this.renderPagination();
    }
    
    setupTableSearch() {
        const searchInput = document.getElementById('searchInput');
        if (!searchInput) return;
        
        searchInput.addEventListener('input', (e) => {
            const keyword = e.target.value.toLowerCase().trim();
            
            if (keyword === '') {
                this.filteredData = this.data;
            } else {
                this.filteredData = this.data.filter(row => {
                    return Object.values(row).some(value => {
                        return String(value).toLowerCase().includes(keyword);
                    });
                });
            }
            
            this.currentPage = 1;
            this.renderTable();
            this.renderPagination();
        });
    }
    
    exportToExcel() {
        if (!this.data || this.data.length === 0) {
            alert('没有数据可导出');
            return;
        }
        
        const ws = XLSX.utils.json_to_sheet(this.data);
        const wb = XLSX.utils.book_new();
        XLSX.utils.book_append_sheet(wb, ws, '数据表');
        
        const timestamp = new Date().toISOString().slice(0, 10).replace(/-/g, '');
        const fileName = `数据导出_${timestamp}.xlsx`;
        
        XLSX.writeFile(wb, fileName);
        
        this.showNotification('数据导出成功！', 'success');
    }
    
    hideUploadArea() {
        document.getElementById('preprocessingArea').style.display = 'none';
        const homePageNotice = document.getElementById('homePageNotice');
        if (homePageNotice) {
            homePageNotice.style.display = 'none';
        }
    }
    
    showLoading(show) {
        const overlay = document.getElementById('loadingOverlay');
        if (show) {
            overlay.classList.remove('hidden');
        } else {
            overlay.classList.add('hidden');
        }
    }
    
    clearData() {
        if (!confirm('确定要清空所有数据吗？')) return;
        
        this.data = null;
        this.headers = [];
        this.filteredData = null;
        this.currentPage = 1;
        
        // 显示首页内容
        document.getElementById('preprocessingArea').style.display = 'grid';
        document.getElementById('statsCards').classList.add('hidden');
        document.getElementById('tabsContainer').classList.add('hidden');
        document.getElementById('fileInput').value = '';
        
        // 显示首页提示信息
        const homePageNotice = document.getElementById('homePageNotice');
        if (homePageNotice) {
            homePageNotice.style.display = 'block';
        }
        
        // 隐藏所有标签页内容，确保只显示首页内容
        const tabs = document.querySelectorAll('.tab-content');
        tabs.forEach(tab => {
            tab.classList.remove('active');
            tab.classList.add('hidden');
        });
        
        // 清空图表容器和分析内容
        const chartsContent = document.getElementById('chartsContent');
        if (chartsContent) {
            chartsContent.innerHTML = '';
        }
        
        const tableContainer = document.getElementById('tableContainer');
        if (tableContainer) {
            tableContainer.innerHTML = '<p class="text-center text-gray-500 py-8">暂无数据</p>';
        }
        
        const intelligentSummary = document.getElementById('intelligentSummary');
        if (intelligentSummary) {
            intelligentSummary.innerHTML = '<p class="text-sm">正在分析数据...</p>';
        }
        
        const questionAnalyses = document.getElementById('questionAnalyses');
        if (questionAnalyses) {
            questionAnalyses.innerHTML = '<p class="text-center text-gray-500 py-8">正在加载分析内容...</p>';
        }
        
        // 重置图表渲染器状态
        this.chartRenderer.reset();
        
        this.showNotification('数据已清空，返回首页', 'success');
    }
    
    // 合并选中的列
    mergeSelectedColumns() {
        if (!this.data) {
            this.showNotification('请先上传数据文件', 'error');
            return;
        }
        
        const selectedColumns = this.chartRenderer.selectedColumns;
        
        if (selectedColumns.length < 2) {
            this.showNotification('请至少选择2列进行合并', 'error');
            return;
        }
        
        // 弹出对话框让用户输入合并后的列名
        const defaultName = `合并列_${selectedColumns.join('+')}`;
        const mergedName = prompt('请输入合并后的列名:', defaultName);
        
        if (!mergedName || mergedName.trim() === '') {
            this.showNotification('合并操作已取消', 'error');
            return;
        }
        
        // 执行合并
        const result = this.chartRenderer.mergeColumns(selectedColumns, mergedName.trim());
        
        if (result) {
            // 更新UI
            const columnTabsContainer = document.getElementById('columnTabsContainer');
            if (columnTabsContainer) {
                this.chartRenderer.renderColumnTabs(columnTabsContainer);
            }
            
            // 清空当前选择，选择新合并的列
            this.chartRenderer.selectedColumns = [result];
            
            // 重新渲染图表
            this.chartRenderer.renderAllCharts(this.data, this.headers);
            
            // 更新简要分析
            this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
            
            this.showNotification(`已成功合并为"${result}"`, 'success');
        } else {
            this.showNotification('合并失败', 'error');
        }
    }
    
    // 删除合并列
    deleteMergedColumn(mergedName) {
        if (!this.data) return;
        
        if (!confirm(`确定要删除合并列"${mergedName}"吗？`)) {
            return;
        }
        
        // 执行删除
        this.chartRenderer.deleteMergedColumn(mergedName);
        
        // 更新UI
        const columnTabsContainer = document.getElementById('columnTabsContainer');
        if (columnTabsContainer) {
            this.chartRenderer.renderColumnTabs(columnTabsContainer);
        }
        
        // 重新渲染图表
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        this.showNotification(`已删除合并列"${mergedName}"`, 'success');
    }
    
    // 打开选项合并弹窗
    openOptionMergeModal(questionOrder) {
        if (!this.data) return;
        
        const questionData = this.chartRenderer.getQuestionData(questionOrder);
        if (!questionData) {
            this.showNotification('未找到题目数据', 'error');
            return;
        }
        
        const options = this.chartRenderer.getQuestionOptions(questionOrder);
        const existingMerged = this.chartRenderer.getMergedOptions(questionOrder);
        
        // 显示弹窗
        const modal = document.getElementById('optionMergeModal');
        const modalTitle = document.getElementById('optionMergeModalTitle');
        const optionCheckboxContainer = document.getElementById('optionCheckboxContainer');
        const mergedOptionsList = document.getElementById('mergedOptionsList');
        
        if (!modal || !modalTitle || !optionCheckboxContainer || !mergedOptionsList) {
            this.showNotification('弹窗元素未找到', 'error');
            return;
        }
        
        // 设置标题
        modalTitle.textContent = questionData.question;
        
        // 生成选项复选框
        let checkboxHtml = '<div class="grid grid-cols-2 gap-3">';
        options.forEach(option => {
            checkboxHtml += `
                <label class="flex items-center space-x-2 p-3 bg-gray-50 rounded-lg hover:bg-blue-50 cursor-pointer transition-colors">
                    <input type="checkbox" value="${this.escapeHtml(option)}" class="option-checkbox w-4 h-4 text-blue-600 rounded focus:ring-2 focus:ring-blue-500">
                    <span class="text-sm text-gray-700">${this.escapeHtml(option)}</span>
                </label>
            `;
        });
        checkboxHtml += '</div>';
        optionCheckboxContainer.innerHTML = checkboxHtml;
        
        // 显示已有的合并选项
        this.renderMergedOptionsList(questionOrder);
        
        // 存储当前问题ID
        modal.dataset.questionOrder = questionOrder;
        
        // 显示弹窗
        modal.classList.remove('hidden');
    }
    
    // 渲染已合并选项列表
    renderMergedOptionsList(questionOrder) {
        const mergedOptionsList = document.getElementById('mergedOptionsList');
        if (!mergedOptionsList) return;
        
        const existingMerged = this.chartRenderer.getMergedOptions(questionOrder);
        
        if (existingMerged.length === 0) {
            mergedOptionsList.innerHTML = '<p class="text-sm text-gray-500 text-center py-4">暂无合并选项</p>';
            return;
        }
        
        let html = '<div class="space-y-2">';
        existingMerged.forEach((merged, index) => {
            html += `
                <div class="bg-gradient-to-r from-purple-50 to-pink-50 rounded-lg p-3 border border-purple-200">
                    <div class="flex items-center justify-between">
                        <div class="flex-1">
                            <div class="font-semibold text-purple-700 mb-1">${this.escapeHtml(merged.name)}</div>
                            <div class="text-xs text-gray-600">
                                <i class="fas fa-layer-group mr-1"></i>
                                包含: ${merged.options.map(o => this.escapeHtml(o)).join(', ')}
                            </div>
                            <div class="text-xs text-gray-500 mt-1">
                                <i class="fas ${merged.hideOriginal ? 'fa-eye-slash' : 'fa-eye'} mr-1"></i>
                                ${merged.hideOriginal ? '已隐藏原选项' : '保留原选项'}
                            </div>
                        </div>
                        <button onclick="app.deleteOptionMerge(${questionOrder}, '${this.escapeHtml(merged.name).replace(/'/g, "\\'")}')" 
                                class="ml-3 px-3 py-1 bg-red-500 text-white text-xs rounded hover:bg-red-600 transition-colors">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        
        mergedOptionsList.innerHTML = html;
    }
    
    // 关闭选项合并弹窗
    closeOptionMergeModal() {
        const modal = document.getElementById('optionMergeModal');
        if (modal) {
            modal.classList.add('hidden');
        }
    }
    
    // 确认选项合并
    confirmOptionMerge() {
        const modal = document.getElementById('optionMergeModal');
        const questionOrder = parseInt(modal.dataset.questionOrder);
        const mergedName = document.getElementById('mergedOptionName').value.trim();
        const hideOriginal = document.getElementById('hideOriginalOptions').checked;
        
        // 获取选中的选项
        const checkboxes = document.querySelectorAll('.option-checkbox:checked');
        const selectedOptions = Array.from(checkboxes).map(cb => cb.value);
        
        if (selectedOptions.length < 2) {
            this.showNotification('请至少选择2个选项进行合并', 'error');
            return;
        }
        
        if (!mergedName) {
            this.showNotification('请输入合并后的选项名称', 'error');
            return;
        }
        
        // 添加合并配置
        this.chartRenderer.addMergedOption(questionOrder, mergedName, selectedOptions, hideOriginal);
        
        // 重新渲染图表
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        // 更新已合并列表
        this.renderMergedOptionsList(questionOrder);
        
        // 清空输入
        document.getElementById('mergedOptionName').value = '';
        document.querySelectorAll('.option-checkbox').forEach(cb => cb.checked = false);
        
        this.showNotification(`已成功合并为"${mergedName}"`, 'success');
    }
    
    // 删除选项合并
    deleteOptionMerge(questionOrder, mergedName) {
        if (!confirm(`确定要删除合并选项"${mergedName}"吗？`)) {
            return;
        }
        
        this.chartRenderer.deleteMergedOption(questionOrder, mergedName);
        
        // 重新渲染图表
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        // 更新已合并列表
        this.renderMergedOptionsList(questionOrder);
        
        this.showNotification(`已删除合并选项"${mergedName}"`, 'success');
    }
    
    // 清除所有选项合并（复原功能）
    clearAllOptionMerges(questionOrder) {
        const existingMerged = this.chartRenderer.getMergedOptions(questionOrder);
        
        if (existingMerged.length === 0) {
            this.showNotification('当前题目没有合并选项', 'error');
            return;
        }
        
        if (!confirm(`确定要清除该题目的所有合并选项吗？\n\n将清除 ${existingMerged.length} 个合并选项，恢复到原始状态。`)) {
            return;
        }
        
        this.chartRenderer.clearAllMergedOptions(questionOrder);
        
        // 重新渲染图表
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        // 更新已合并列表
        this.renderMergedOptionsList(questionOrder);
        
        this.showNotification('已清除所有合并选项，恢复到原始状态', 'success');
    }
    
    // 切换单个图表的类型
    switchIndividualChartType(questionOrder, chartType) {
        if (!this.data) {
            this.showNotification('请先上传数据文件', 'error');
            return;
        }
        
        console.log('切换单个图表类型:', questionOrder, chartType);
        
        // 设置单个图表的类型
        this.chartRenderer.setIndividualChartType(questionOrder, chartType);
        
        // 更新按钮状态
        this.updateIndividualChartTypeButtons(questionOrder, chartType);
        
        // 更新网格线控制选项的显示
        this.updateGridControlsVisibility(questionOrder, chartType);
        
        // 重新渲染该图表
        const chartId = `question-chart-${questionOrder}`;
        const questionData = this.chartRenderer.getQuestionData(questionOrder);
        if (questionData) {
            // 获取当前选择的列
            const percentColumns = this.chartRenderer.selectedColumns;
            
            // 先销毁现有图表
            if (this.chartRenderer.charts[chartId]) {
                this.chartRenderer.charts[chartId].dispose();
            }
            
            // 重新渲染图表
            this.chartRenderer.renderSingleQuestionChart(chartId, questionData, percentColumns);
        }
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        const chartTypeName = this.chartRenderer.getChartTypeName(chartType);
        this.showNotification(`已切换到${chartTypeName}`, 'success');
    }
    
    // 更新单个图表类型选择器状态
    updateIndividualChartTypeButtons(questionOrder, activeChartType) {
        // 更新下拉菜单的选中值
        const select = document.getElementById(`chartTypeSelect-${questionOrder}`);
        if (select) {
            select.value = activeChartType;
        }
        
        // 更新网格线和坐标轴控制的显示/隐藏（只控制axisControls，不控制gridControls）
        const axisControls = document.getElementById(`axisControls-${questionOrder}`);
        if (axisControls) {
            if (activeChartType === 'bar' || activeChartType === 'barHorizontal' || activeChartType === 'line' || activeChartType === 'area') {
                axisControls.classList.remove('hidden');
            } else {
                axisControls.classList.add('hidden');
            }
        }
        
        // 保留原来的按钮更新逻辑以防万一（向后兼容）
        const buttons = document.querySelectorAll(`.chart-type-btn-${questionOrder}`);
        buttons.forEach(button => {
            const buttonType = button.getAttribute('data-type');
            if (buttonType === activeChartType) {
                button.classList.add('active');
            } else {
                button.classList.remove('active');
            }
        });
    }
    
    // 更新网格线控制选项的显示
    updateGridControlsVisibility(questionOrder, chartType) {
        const axisControls = document.getElementById(`axisControls-${questionOrder}`);
        if (axisControls) {
            if (chartType === 'bar' || chartType === 'barHorizontal' || chartType === 'line' || chartType === 'area') {
                axisControls.classList.remove('hidden');
            } else {
                axisControls.classList.add('hidden');
            }
        }
    }
    
    // 打开颜色选择弹窗
    openColorPickerModal(questionOrder) {
        if (!this.data) {
            this.showNotification('请先上传数据文件', 'error');
            return;
        }
        
        const questionData = this.chartRenderer.getQuestionData(questionOrder);
        if (!questionData) {
            this.showNotification('未找到题目数据', 'error');
            return;
        }
        
        const selectedColumns = this.chartRenderer.selectedColumns;
        
        // 创建弹窗HTML
        let modalHTML = `
            <div id="colorPickerModal" class="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
                <div class="bg-white rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
                    <div class="sticky top-0 bg-gradient-to-r from-blue-500 to-cyan-600 text-white p-6 rounded-t-2xl z-10">
                        <div class="flex items-center justify-between">
                            <div class="flex-1">
                                <h3 class="text-2xl font-bold flex items-center mb-2">
                                    <i class="fas fa-palette mr-3"></i>
                                    颜色设置
                                </h3>
                                <p class="text-sm opacity-90">${this.escapeHtml(questionData.question)}</p>
                            </div>
                            <button onclick="app.closeColorPickerModal()" class="text-white hover:text-gray-200 transition-colors">
                                <i class="fas fa-times text-2xl"></i>
                            </button>
                        </div>
                    </div>
                    
                    <div class="p-6">
                        <div class="space-y-4">
        `;
        
        selectedColumns.forEach((colName, index) => {
            const currentColors = this.chartRenderer.getChartColors(questionOrder, colName);
            const defaultColor1 = currentColors ? currentColors[0] : '#0078D4';
            const defaultColor2 = currentColors ? currentColors[1] : '#4A9EE0';
            
            modalHTML += `
                <div class="bg-gradient-to-r from-gray-50 to-blue-50 rounded-lg p-4 border-2 border-gray-200">
                    <h4 class="font-bold text-gray-800 mb-3 flex items-center">
                        <i class="fas fa-chart-bar text-blue-600 mr-2"></i>
                        ${this.escapeHtml(this.chartRenderer.formatColumnName(colName))}
                    </h4>
                    <div class="grid grid-cols-2 gap-4">
                        <div>
                            <label class="block text-sm font-semibold text-gray-700 mb-2">
                                起始颜色
                            </label>
                            <div class="flex items-center space-x-2">
                                <input type="color" 
                                       id="color1-${questionOrder}-${index}" 
                                       value="${defaultColor1}"
                                       class="w-16 h-10 rounded border-2 border-gray-300 cursor-pointer">
                                <input type="text" 
                                       id="colorText1-${questionOrder}-${index}" 
                                       value="${defaultColor1}"
                                       class="flex-1 px-3 py-2 border-2 border-gray-300 rounded-lg text-sm font-mono"
                                       onchange="document.getElementById('color1-${questionOrder}-${index}').value = this.value">
                            </div>
                        </div>
                        <div>
                            <label class="block text-sm font-semibold text-gray-700 mb-2">
                                结束颜色
                            </label>
                            <div class="flex items-center space-x-2">
                                <input type="color" 
                                       id="color2-${questionOrder}-${index}" 
                                       value="${defaultColor2}"
                                       class="w-16 h-10 rounded border-2 border-gray-300 cursor-pointer">
                                <input type="text" 
                                       id="colorText2-${questionOrder}-${index}" 
                                       value="${defaultColor2}"
                                       class="flex-1 px-3 py-2 border-2 border-gray-300 rounded-lg text-sm font-mono"
                                       onchange="document.getElementById('color2-${questionOrder}-${index}').value = this.value">
                            </div>
                        </div>
                    </div>
                    <div class="mt-3 flex items-center justify-between">
                        <div class="text-xs text-gray-500">
                            <i class="fas fa-info-circle mr-1"></i>
                            颜色将以渐变方式显示
                        </div>
                        <button onclick="app.resetColumnColor(${questionOrder}, '${colName.replace(/'/g, "\\'")}', ${index})" 
                                class="px-3 py-1 bg-gray-200 text-gray-700 text-xs rounded hover:bg-gray-300 transition-colors">
                            <i class="fas fa-undo mr-1"></i>重置
                        </button>
                    </div>
                </div>
            `;
        });
        
        modalHTML += `
                        </div>
                        
                        <div class="flex space-x-3 mt-6">
                            <button onclick="app.confirmColorPicker(${questionOrder})" 
                                    class="flex-1 bg-gradient-to-r from-blue-600 to-cyan-600 text-white font-semibold py-3 rounded-lg hover:from-blue-700 hover:to-cyan-700 transition-all duration-300 transform hover:scale-105 shadow-lg">
                                <i class="fas fa-check mr-2"></i>确认应用
                            </button>
                            <button onclick="app.closeColorPickerModal()" 
                                    class="flex-1 bg-gray-200 text-gray-700 font-semibold py-3 rounded-lg hover:bg-gray-300 transition-all duration-300">
                                <i class="fas fa-times mr-2"></i>取消
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // 添加到页面
        const existingModal = document.getElementById('colorPickerModal');
        if (existingModal) {
            existingModal.remove();
        }
        document.body.insertAdjacentHTML('beforeend', modalHTML);
        
        // 同步颜色选择器和文本框
        selectedColumns.forEach((colName, index) => {
            const colorInput1 = document.getElementById(`color1-${questionOrder}-${index}`);
            const colorText1 = document.getElementById(`colorText1-${questionOrder}-${index}`);
            const colorInput2 = document.getElementById(`color2-${questionOrder}-${index}`);
            const colorText2 = document.getElementById(`colorText2-${questionOrder}-${index}`);
            
            if (colorInput1 && colorText1) {
                colorInput1.addEventListener('input', () => {
                    colorText1.value = colorInput1.value;
                });
            }
            if (colorInput2 && colorText2) {
                colorInput2.addEventListener('input', () => {
                    colorText2.value = colorInput2.value;
                });
            }
        });
    }
    
    // 关闭颜色选择弹窗
    closeColorPickerModal() {
        const modal = document.getElementById('colorPickerModal');
        if (modal) {
            modal.remove();
        }
    }
    
    // 确认颜色选择
    confirmColorPicker(questionOrder) {
        const selectedColumns = this.chartRenderer.selectedColumns;
        
        selectedColumns.forEach((colName, index) => {
            const color1 = document.getElementById(`color1-${questionOrder}-${index}`).value;
            const color2 = document.getElementById(`color2-${questionOrder}-${index}`).value;
            
            this.chartRenderer.setChartColor(questionOrder, colName, [color1, color2]);
        });
        
        // 重新渲染图表
        const chartId = `question-chart-${questionOrder}`;
        const questionData = this.chartRenderer.getQuestionData(questionOrder);
        if (questionData) {
            const percentColumns = this.chartRenderer.selectedColumns;
            
            if (this.chartRenderer.charts[chartId]) {
                this.chartRenderer.charts[chartId].dispose();
            }
            
            this.chartRenderer.renderSingleQuestionChart(chartId, questionData, percentColumns);
        }
        
        this.closeColorPickerModal();
        this.showNotification('颜色设置已应用', 'success');
    }
    
    // 重置列颜色
    resetColumnColor(questionOrder, colName, index) {
        const defaultColors = [
            ['#0078D4', '#4A9EE0'],
            ['#10B981', '#34D399'],
            ['#F59E0B', '#FBBF24'],
            ['#8B5CF6', '#A78BFA'],
            ['#EF4444', '#F87171'],
            ['#06B6D4', '#22D3EE'],
            ['#EC4899', '#F472B6'],
            ['#F97316', '#FB923C']
        ];
        
        const defaultColor = defaultColors[index % defaultColors.length];
        
        document.getElementById(`color1-${questionOrder}-${index}`).value = defaultColor[0];
        document.getElementById(`colorText1-${questionOrder}-${index}`).value = defaultColor[0];
        document.getElementById(`color2-${questionOrder}-${index}`).value = defaultColor[1];
        document.getElementById(`colorText2-${questionOrder}-${index}`).value = defaultColor[1];
        
        this.showNotification('已重置为默认颜色', 'success');
    }
    
    // 切换网格线显示
    toggleGridLines(questionOrder, show) {
        const settings = this.chartRenderer.getGridSettings(questionOrder);
        settings.showGrid = show;
        this.chartRenderer.setGridSettings(questionOrder, settings);
        
        // 重新渲染图表
        const chartId = `question-chart-${questionOrder}`;
        const questionData = this.chartRenderer.getQuestionData(questionOrder);
        if (questionData) {
            const percentColumns = this.chartRenderer.selectedColumns;
            
            if (this.chartRenderer.charts[chartId]) {
                this.chartRenderer.charts[chartId].dispose();
            }
            
            this.chartRenderer.renderSingleQuestionChart(chartId, questionData, percentColumns);
        }
        
        this.showNotification(show ? '已显示网格线' : '已隐藏网格线', 'success');
    }
    
    // 切换坐标轴显示
    toggleAxisLabels(questionOrder, show) {
        const settings = this.chartRenderer.getGridSettings(questionOrder);
        // 控制数字标签（百分比）
        settings.showNumericLabel = show;
        // 控制刻度线（条形图的横坐标刻度线受此控制）
        settings.showAxisTick = show;
        // 控制y轴坐标轴线
        settings.showAxisLine = show;
        // 选项标签始终显示，不受showAxisLabel控制
        this.chartRenderer.setGridSettings(questionOrder, settings);
        
        // 重新渲染图表
        const chartId = `question-chart-${questionOrder}`;
        const questionData = this.chartRenderer.getQuestionData(questionOrder);
        if (questionData) {
            const percentColumns = this.chartRenderer.selectedColumns;
            
            if (this.chartRenderer.charts[chartId]) {
                this.chartRenderer.charts[chartId].dispose();
            }
            
            this.chartRenderer.renderSingleQuestionChart(chartId, questionData, percentColumns);
        }
        
        this.showNotification(show ? '已显示坐标轴' : '已隐藏坐标轴', 'success');
    }
    
    // 打开重新计算占比弹窗
    openRecalculateModal(questionOrder) {
        if (!this.data) return;
        
        const questionData = this.chartRenderer.getQuestionData(questionOrder);
        if (!questionData) {
            this.showNotification('未找到题目数据', 'error');
            return;
        }
        
        const options = this.chartRenderer.getQuestionOptions(questionOrder);
        const recalcConfig = this.chartRenderer.getRecalculatedOptions(questionOrder);
        
        // 显示弹窗
        const modal = document.getElementById('recalculateModal');
        const modalTitle = document.getElementById('recalculateModalTitle');
        const checkboxContainer = document.getElementById('recalculateCheckboxContainer');
        
        if (!modal || !modalTitle || !checkboxContainer) {
            this.showNotification('弹窗元素未找到', 'error');
            return;
        }
        
        // 设置标题
        modalTitle.textContent = questionData.question;
        
        // 生成选项复选框
        let checkboxHtml = '<div class="grid grid-cols-2 gap-3">';
        options.forEach(option => {
            const isChecked = recalcConfig && recalcConfig.selectedOptions ? 
                recalcConfig.selectedOptions.includes(option) : true;
            checkboxHtml += `
                <label class="flex items-center space-x-2 p-3 bg-gray-50 rounded-lg hover:bg-blue-50 cursor-pointer transition-colors">
                    <input type="checkbox" value="${this.escapeHtml(option)}" 
                           ${isChecked ? 'checked' : ''}
                           class="recalculate-checkbox w-4 h-4 text-blue-600 rounded focus:ring-2 focus:ring-blue-500">
                    <span class="text-sm text-gray-700">${this.escapeHtml(option)}</span>
                </label>
            `;
        });
        checkboxHtml += '</div>';
        checkboxContainer.innerHTML = checkboxHtml;
        
        // 存储当前问题ID
        modal.dataset.questionOrder = questionOrder;
        
        // 显示弹窗
        modal.classList.remove('hidden');
    }
    
    // 关闭重新计算占比弹窗
    closeRecalculateModal() {
        const modal = document.getElementById('recalculateModal');
        if (modal) {
            modal.classList.add('hidden');
        }
    }
    
    // 全选重新计算选项
    selectAllRecalculateOptions() {
        const checkboxes = document.querySelectorAll('.recalculate-checkbox');
        checkboxes.forEach(cb => cb.checked = true);
    }
    
    // 清空重新计算选项
    deselectAllRecalculateOptions() {
        const checkboxes = document.querySelectorAll('.recalculate-checkbox');
        checkboxes.forEach(cb => cb.checked = false);
    }
    
    // 确认重新计算
    confirmRecalculate() {
        const modal = document.getElementById('recalculateModal');
        const questionOrder = parseInt(modal.dataset.questionOrder);
        
        // 获取选中的选项
        const checkboxes = document.querySelectorAll('.recalculate-checkbox:checked');
        const selectedOptions = Array.from(checkboxes).map(cb => cb.value);
        
        if (selectedOptions.length === 0) {
            this.showNotification('请至少选择1个选项', 'error');
            return;
        }
        
        // 设置重新计算配置
        this.chartRenderer.setRecalculatedOptions(questionOrder, selectedOptions);
        
        // 重新渲染图表
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        // 关闭弹窗
        this.closeRecalculateModal();
        
        this.showNotification(`已应用 Rebase（基于${selectedOptions.length}个选项）`, 'success');
    }
    
    // 恢复原始占比
    resetRecalculate() {
        const modal = document.getElementById('recalculateModal');
        const questionOrder = parseInt(modal.dataset.questionOrder);
        
        if (!confirm('确定要恢复原始占比吗？')) {
            return;
        }
        
        // 清除重新计算配置
        this.chartRenderer.clearRecalculatedOptions(questionOrder);
        
        // 重新渲染图表
        this.chartRenderer.renderAllCharts(this.data, this.headers);
        
        // 更新简要分析
        this.intelligentAnalyzer.renderAnalysis(this.chartRenderer);
        
        // 关闭弹窗
        this.closeRecalculateModal();
        
        this.showNotification('已恢复原始占比', 'success');
    }
    
    // 打开合并图表弹窗
    openMergeChartModal() {
        const modal = document.getElementById('mergeChartModal');
        if (!modal) return;
        
        // 获取所有打分题（带"平均分"行的题，或题干写明平均分的题）
        const scoringQuestions = this.chartRenderer.getScoringQuestions();
        
        if (scoringQuestions.length === 0) {
            this.showNotification('没有找到打分题（带"平均分"行或题干含"平均"的题目）', 'error');
            return;
        }
        
        // 生成题目复选框
        const checkboxContainer = document.getElementById('mergeChartCheckboxContainer');
        let checkboxHtml = '<div class="space-y-2">';
        scoringQuestions.forEach(q => {
            checkboxHtml += `
                <label class="flex items-start space-x-3 p-3 bg-white rounded-lg hover:bg-blue-50 cursor-pointer transition-colors border border-gray-200 hover:border-blue-300">
                    <input type="checkbox" value="${q.order}" 
                           class="merge-chart-checkbox w-5 h-5 text-blue-600 rounded focus:ring-2 focus:ring-blue-500 mt-0.5">
                    <span class="text-sm text-gray-700 flex-1">${this.escapeHtml(q.question)}</span>
                </label>
            `;
        });
        checkboxHtml += '</div>';
        checkboxContainer.innerHTML = checkboxHtml;
        
        // 显示弹窗
        modal.classList.remove('hidden');
    }
    
    // 关闭合并图表弹窗
    closeMergeChartModal() {
        const modal = document.getElementById('mergeChartModal');
        if (modal) {
            modal.classList.add('hidden');
        }
    }
    
    // 全选合并题目
    selectAllMergeQuestions() {
        const checkboxes = document.querySelectorAll('.merge-chart-checkbox');
        checkboxes.forEach(cb => cb.checked = true);
    }
    
    // 清空合并题目选择
    deselectAllMergeQuestions() {
        const checkboxes = document.querySelectorAll('.merge-chart-checkbox');
        checkboxes.forEach(cb => cb.checked = false);
    }
    
    // 确认生成打分题分析
    confirmMergeChart() {
        // 获取选中的题目
        const checkboxes = document.querySelectorAll('.merge-chart-checkbox:checked');
        const selectedQuestions = Array.from(checkboxes).map(cb => parseInt(cb.value));
        
        if (selectedQuestions.length < 2) {
            this.showNotification('请至少选择2个题目', 'error');
            return;
        }
        
        // 获取自定义标题
        const customTitleInput = document.getElementById('mergeChartTitle');
        const customTitle = customTitleInput ? customTitleInput.value.trim() : '打分题分值分布';
        
        // 生成打分题分析图表
        const mergedChartResult = this.chartRenderer.renderMergedChart(
            selectedQuestions, 
            'barHorizontal', 
            customTitle || '打分题分值分布'
        );
        
        if (!mergedChartResult) {
            this.showNotification('生成打分题分析失败', 'error');
            return;
        }
        
        // 关闭弹窗
        this.closeMergeChartModal();
        
        // 切换到可视化展示标签页
        this.switchTab('charts');
        
        // 在图表区域顶部插入打分题分析图表
        const chartsContent = document.getElementById('chartsContent');
        if (!chartsContent) return;
        
        // 获取所有选中的列
        const selectedColumns = this.chartRenderer.selectedColumns;
        
        // 创建打分题分析图表容器
        const mergedChartContainer = document.createElement('div');
        mergedChartContainer.id = 'mergedChartSection';
        mergedChartContainer.className = 'mb-8';
        
        // 根据题目数量动态计算图表高度
        // 每个题目大约需要70px高度，最小400px，最大800px
        const dynamicHeight = Math.min(Math.max(selectedQuestions.length * 70, 400), 800);
        
        mergedChartContainer.innerHTML = `
            <div class="bg-gradient-to-r from-blue-500 to-cyan-600 rounded-2xl shadow-2xl p-6 mb-6">
                <div class="flex items-center justify-between mb-4">
                    <div class="flex items-center space-x-3">
                        <i class="fas fa-chart-line text-4xl text-white"></i>
                        <div>
                            <h2 class="text-2xl font-bold text-white">${this.escapeHtml(customTitle || '打分题分值分布')}</h2>
                            <p class="text-sm text-white opacity-90">已选择 ${selectedQuestions.length} 个题目，${selectedColumns.length} 个数据列进行对比</p>
                        </div>
                    </div>
                    <button onclick="app.removeMergedChart()" 
                            class="px-4 py-2 bg-white bg-opacity-20 hover:bg-opacity-30 text-white rounded-lg transition-all duration-300 flex items-center space-x-2">
                        <i class="fas fa-times"></i>
                        <span>关闭</span>
                    </button>
                </div>
                <div class="bg-white rounded-xl p-6">
                    <div id="${mergedChartResult.chartId}" class="w-full" style="height: ${dynamicHeight}px;"></div>
                </div>
            </div>
        `;
        
        // 插入到图表区域顶部
        chartsContent.insertBefore(mergedChartContainer, chartsContent.firstChild);
        
        // 保存打分题分析数据
        this.mergedChartData = {
            chartId: mergedChartResult.chartId,
            data: mergedChartResult.data,
            selectedQuestions: selectedQuestions
        };
        
        // 渲染打分题分析图表（显示所有选中的列）
        setTimeout(() => {
            this.chartRenderer.renderSingleQuestionChart(
                mergedChartResult.chartId,
                mergedChartResult.data,
                selectedColumns // 显示所有选中的列
            );
        }, 100);
        
        this.showNotification(`已生成打分题分析（${selectedQuestions.length}个题目，${selectedColumns.length}列对比）`, 'success');
    }
    
    // 切换合并图表的列
    switchMergedChartColumn(columnName) {
        if (!this.mergedChartData) return;
        
        // 更新按钮状态
        const buttons = document.querySelectorAll('.merged-column-tab');
        buttons.forEach(btn => {
            if (btn.dataset.column === columnName) {
                btn.classList.add('bg-blue-600', 'text-white');
                btn.classList.remove('bg-gray-200', 'text-gray-700');
            } else {
                btn.classList.remove('bg-blue-600', 'text-white');
                btn.classList.add('bg-gray-200', 'text-gray-700');
            }
        });
        
        // 重新渲染图表，只显示选中的列
        const chartId = this.mergedChartData.chartId;
        if (this.chartRenderer.charts[chartId]) {
            this.chartRenderer.charts[chartId].dispose();
        }
        
        this.chartRenderer.renderSingleQuestionChart(
            chartId,
            this.mergedChartData.data,
            [columnName] // 只显示选中的列
        );
        
        this.showNotification(`已切换到: ${this.chartRenderer.formatColumnName(columnName)}`, 'success');
    }
    
    // 移除合并图表
    removeMergedChart() {
        const mergedChartSection = document.getElementById('mergedChartSection');
        if (mergedChartSection) {
            mergedChartSection.remove();
            this.mergedChartData = null; // 清空保存的数据
            this.showNotification('已移除合并图表', 'success');
        }
    }
    
    // 更新打分题分析的列选项卡（当用户切换列选择时自动调用）
    updateMergedChartColumns() {
        if (!this.mergedChartData) return;
        
        const selectedColumns = this.chartRenderer.selectedColumns;
        
        // 如果没有选中的列，移除打分题分析
        if (selectedColumns.length === 0) {
            this.removeMergedChart();
            return;
        }
        
        // 重新生成打分题分析数据
        const customTitle = document.querySelector('#mergedChartSection h2')?.textContent || '打分题分值分布';
        const mergedChartResult = this.chartRenderer.renderMergedChart(
            this.mergedChartData.selectedQuestions,
            'barHorizontal',
            customTitle
        );
        
        if (!mergedChartResult) {
            this.removeMergedChart();
            return;
        }
        
        // 更新保存的数据
        this.mergedChartData.chartId = mergedChartResult.chartId;
        this.mergedChartData.data = mergedChartResult.data;
        
        // 查找打分题分析容器
        const mergedChartSection = document.getElementById('mergedChartSection');
        if (!mergedChartSection) return;
        
        // 根据题目数量动态计算图表高度
        const dynamicHeight = Math.min(Math.max(this.mergedChartData.selectedQuestions.length * 70, 400), 800);
        
        // 更新打分题分析容器的内容
        mergedChartSection.innerHTML = `
            <div class="bg-gradient-to-r from-blue-500 to-cyan-600 rounded-2xl shadow-2xl p-6 mb-6">
                <div class="flex items-center justify-between mb-4">
                    <div class="flex items-center space-x-3">
                        <i class="fas fa-chart-line text-4xl text-white"></i>
                        <div>
                            <h2 class="text-2xl font-bold text-white">${this.escapeHtml(customTitle)}</h2>
                            <p class="text-sm text-white opacity-90">已选择 ${this.mergedChartData.selectedQuestions.length} 个题目，${selectedColumns.length} 个数据列进行对比</p>
                        </div>
                    </div>
                    <button onclick="app.removeMergedChart()" 
                            class="px-4 py-2 bg-white bg-opacity-20 hover:bg-opacity-30 text-white rounded-lg transition-all duration-300 flex items-center space-x-2">
                        <i class="fas fa-times"></i>
                        <span>关闭</span>
                    </button>
                </div>
                <div class="bg-white rounded-xl p-6">
                    <div id="${mergedChartResult.chartId}" class="w-full" style="height: ${dynamicHeight}px;"></div>
                </div>
            </div>
        `;
        
        // 重新渲染图表（显示所有选中的列）
        setTimeout(() => {
            this.chartRenderer.renderSingleQuestionChart(
                mergedChartResult.chartId,
                mergedChartResult.data,
                selectedColumns // 显示所有选中的列
            );
        }, 100);
        
        this.showNotification(`打分题分析已更新（${selectedColumns.length}列对比）`, 'success');
    }
    
    // 打开选项趋势图弹窗
    openOptionTrendModal(questionOrder) {
        this.chartRenderer.openOptionTrendModal(questionOrder);
    }
    
    // 更新选项趋势图
    updateOptionTrendChart(questionOrder) {
        this.chartRenderer.updateOptionTrendChart(questionOrder);
    }
    
    // 更新趋势图标题
    updateTrendChartTitle(questionOrder, title) {
        this.chartRenderer.trendChartTitles[questionOrder] = title;
        this.chartRenderer.updateOptionTrendChart(questionOrder);
    }
    
    // 关闭选项趋势图弹窗
    closeOptionTrendModal() {
        this.chartRenderer.closeOptionTrendModal();
    }
    
}

const app = new ExcelAnalyzerApp();
window.app = app;