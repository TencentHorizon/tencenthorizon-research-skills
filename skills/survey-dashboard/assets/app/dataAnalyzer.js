export class DataAnalyzer {
    constructor() {
        this.numericColumns = [];
        this.textColumns = [];
    }
    
    getBasicStats(data, headers) {
        if (!data || !headers) {
            return {
                totalRows: 0,
                totalCols: 0,
                numericCols: 0,
                textCols: 0
            };
        }
        
        this.categorizeColumns(data, headers);
        
        return {
            totalRows: data.length,
            totalCols: headers.length,
            numericCols: this.numericColumns.length,
            textCols: this.textColumns.length
        };
    }
    
    categorizeColumns(data, headers) {
        this.numericColumns = [];
        this.textColumns = [];
        
        headers.forEach(header => {
            const values = data.map(row => row[header]).filter(val => val !== '' && val !== null && val !== undefined);
            
            if (values.length === 0) {
                this.textColumns.push(header);
                return;
            }
            
            const numericValues = values.filter(val => !isNaN(parseFloat(val)) && isFinite(val));
            const numericRatio = numericValues.length / values.length;
            
            if (numericRatio > 0.8) {
                this.numericColumns.push(header);
            } else {
                this.textColumns.push(header);
            }
        });
    }
    
    analyzeData(data, headers) {
        this.renderColumnStats(data, headers);
        this.renderNumericStats(data);
    }
    
    renderColumnStats(data, headers) {
        const container = document.getElementById('columnStats');
        if (!container) return;
        
        let html = '';
        
        headers.forEach((header, index) => {
            const values = data.map(row => row[header]).filter(val => val !== '' && val !== null && val !== undefined);
            const uniqueValues = new Set(values);
            const isNumeric = this.numericColumns.includes(header);
            
            const colors = ['blue', 'cyan', 'sky', 'indigo', 'teal'];
            const color = colors[index % colors.length];
            
            html += `
                <div class="stat-item ${color}">
                    <div class="flex items-center justify-between">
                        <div class="flex-1">
                            <h4 class="font-bold text-gray-800 mb-1">${this.escapeHtml(header)}</h4>
                            <div class="flex items-center space-x-4 text-sm text-gray-600">
                                <span><i class="fas fa-database mr-1"></i>总数: ${values.length}</span>
                                <span><i class="fas fa-star mr-1"></i>唯一值: ${uniqueValues.size}</span>
                                <span><i class="fas fa-tag mr-1"></i>类型: ${isNumeric ? '数值' : '文本'}</span>
                            </div>
                        </div>
                        <div class="text-3xl ${isNumeric ? 'text-blue-500' : 'text-green-500'}">
                            <i class="fas ${isNumeric ? 'fa-hashtag' : 'fa-font'}"></i>
                        </div>
                    </div>
                </div>
            `;
        });
        
        container.innerHTML = html;
    }
    
    renderNumericStats(data) {
        const container = document.getElementById('numericStats');
        if (!container) return;
        
        if (this.numericColumns.length === 0) {
            container.innerHTML = '<p class="text-center text-gray-500 py-8">没有数值列可供分析</p>';
            return;
        }
        
        let html = '';
        
        this.numericColumns.forEach(column => {
            const values = data.map(row => {
                const val = row[column];
                return parseFloat(val);
            }).filter(val => !isNaN(val) && isFinite(val));
            
            if (values.length === 0) return;
            
            const stats = this.calculateStatistics(values);
            
            html += `
                <div class="numeric-stat-card">
                    <h4>
                        <i class="fas fa-chart-line text-indigo-600 mr-2"></i>
                        ${this.escapeHtml(column)}
                    </h4>
                    <div class="stat-grid">
                        <div class="stat-value">
                            <div class="stat-label">最小值</div>
                            <div class="stat-number">${stats.min.toFixed(1)}</div>
                        </div>
                        <div class="stat-value">
                            <div class="stat-label">最大值</div>
                            <div class="stat-number">${stats.max.toFixed(1)}</div>
                        </div>
                        <div class="stat-value">
                            <div class="stat-label">平均值</div>
                            <div class="stat-number">${stats.mean.toFixed(1)}</div>
                        </div>
                        <div class="stat-value">
                            <div class="stat-label">中位数</div>
                            <div class="stat-number">${stats.median.toFixed(1)}</div>
                        </div>
                        <div class="stat-value">
                            <div class="stat-label">总和</div>
                            <div class="stat-number">${stats.sum.toFixed(1)}</div>
                        </div>
                        <div class="stat-value">
                            <div class="stat-label">标准差</div>
                            <div class="stat-number">${stats.stdDev.toFixed(1)}</div>
                        </div>
                    </div>
                </div>
            `;
        });
        
        container.innerHTML = html;
    }
    
    calculateStatistics(values) {
        const sorted = [...values].sort((a, b) => a - b);
        const sum = values.reduce((acc, val) => acc + val, 0);
        const mean = sum / values.length;
        
        const median = values.length % 2 === 0
            ? (sorted[values.length / 2 - 1] + sorted[values.length / 2]) / 2
            : sorted[Math.floor(values.length / 2)];
        
        const variance = values.reduce((acc, val) => acc + Math.pow(val - mean, 2), 0) / values.length;
        const stdDev = Math.sqrt(variance);
        
        return {
            min: Math.min(...values),
            max: Math.max(...values),
            mean: mean,
            median: median,
            sum: sum,
            stdDev: stdDev
        };
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}