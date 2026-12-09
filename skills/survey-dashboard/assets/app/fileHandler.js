export class FileHandler {
    constructor() {
        this.supportedFormats = ['.xlsx', '.xls', '.csv'];
    }
    
    async readFile(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            
            reader.onload = (e) => {
                try {
                    const data = new Uint8Array(e.target.result);
                    const workbook = XLSX.read(data, { type: 'array' });
                    
                    const firstSheetName = workbook.SheetNames[0];
                    const worksheet = workbook.Sheets[firstSheetName];
                    
                    const jsonData = XLSX.utils.sheet_to_json(worksheet, { 
                        header: 1,
                        defval: '',
                        raw: false
                    });
                    
                    if (jsonData.length === 0) {
                        reject(new Error('文件为空'));
                        return;
                    }
                    
                    // 将表头中的"参与人数"替换为"整体"，去掉双表头拼接留下的"生成时间：… - "前缀
                    const headers = jsonData[0].map(header => {
                        if (typeof header === 'string') {
                            return header.replace(/^生成时间[:：].*?\s-\s/, '').replace(/参与人数/g, '整体');
                        }
                        return header;
                    });
                    const rows = jsonData.slice(1);
                    
                    const formattedData = rows.map(row => {
                        const obj = {};
                        headers.forEach((header, index) => {
                            obj[header] = row[index] !== undefined ? row[index] : '';
                        });
                        return obj;
                    }).filter(row => {
                        return Object.values(row).some(val => val !== '');
                    });
                    
                    resolve({
                        data: formattedData,
                        headers: headers,
                        sheetName: firstSheetName
                    });
                } catch (error) {
                    reject(error);
                }
            };
            
            reader.onerror = () => {
                reject(new Error('文件读取失败'));
            };
            
            reader.readAsArrayBuffer(file);
        });
    }
    
    validateFile(file) {
        const fileName = file.name.toLowerCase();
        const isValidFormat = this.supportedFormats.some(format => 
            fileName.endsWith(format)
        );
        
        if (!isValidFormat) {
            throw new Error('不支持的文件格式');
        }
        
        const maxSize = 10 * 1024 * 1024;
        if (file.size > maxSize) {
            throw new Error('文件大小超过10MB限制');
        }
        
        return true;
    }
}