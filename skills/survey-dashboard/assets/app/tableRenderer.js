export class TableRenderer {
    constructor() {
        this.container = null;
    }
    
    renderTable(data, headers, currentPage, rowsPerPage) {
        this.container = document.getElementById('tableContainer');
        
        if (!data || data.length === 0) {
            this.container.innerHTML = '<p class="text-center text-gray-500 py-8">暂无数据</p>';
            return;
        }
        
        const startIndex = (currentPage - 1) * rowsPerPage;
        const endIndex = Math.min(startIndex + rowsPerPage, data.length);
        const pageData = data.slice(startIndex, endIndex);
        
        let html = '<table class="data-table">';
        
        html += '<thead><tr>';
        headers.forEach(header => {
            html += `<th>${this.escapeHtml(header)}</th>`;
        });
        html += '</tr></thead>';
        
        html += '<tbody>';
        pageData.forEach((row, index) => {
            html += `<tr class="fade-in" style="animation-delay: ${index * 0.05}s">`;
            headers.forEach(header => {
                const value = row[header];
                const formattedValue = this.formatCellValue(value);
                html += `<td>${formattedValue}</td>`;
            });
            html += '</tr>';
        });
        html += '</tbody>';
        
        html += '</table>';
        
        this.container.innerHTML = html;
    }
    
    formatCellValue(value) {
        if (value === null || value === undefined || value === '') {
            return '<span class="text-gray-400">-</span>';
        }
        
        if (typeof value === 'number') {
            if (Number.isInteger(value)) {
                return `<span class="font-semibold text-indigo-600">${value.toLocaleString()}</span>`;
            } else {
                return `<span class="font-semibold text-indigo-600">${value.toFixed(1)}</span>`;
            }
        }
        
        if (typeof value === 'string' && value.length > 50) {
            return `<span title="${this.escapeHtml(value)}">${this.escapeHtml(value.substring(0, 50))}...</span>`;
        }
        
        return this.escapeHtml(String(value));
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}