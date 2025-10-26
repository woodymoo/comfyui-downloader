/**
 * ComfyUI Model Downloader - Frontend JavaScript
 * 
 * Handles model loading, SSE connection, UI interactions, and download management.
 */

class ModelDownloader {
    constructor() {
        this.models = {};
        this.selectedModels = new Set();
        this.sseConnection = null;
        this.isDownloading = false;
        this.isFetchingSizes = false;
        
        this.init();
    }
    
    init() {
        this.setupEventListeners();
        this.loadModels();
        this.connectSSE();
    }
    
    setupEventListeners() {
        // Control buttons
        document.getElementById('fetch-sizes-btn').addEventListener('click', () => this.fetchSizes());
        document.getElementById('select-all-btn').addEventListener('click', () => this.selectAll());
        document.getElementById('deselect-all-btn').addEventListener('click', () => this.deselectAll());
        document.getElementById('download-btn').addEventListener('click', () => this.downloadModels());
        document.getElementById('stop-download-btn').addEventListener('click', () => this.stopDownload());
        
        // Modal close
        document.querySelector('.close').addEventListener('click', () => this.closeModal());
        window.addEventListener('click', (e) => {
            if (e.target === document.getElementById('model-modal')) {
                this.closeModal();
            }
        });
    }
    
    async loadModels() {
        try {
            const response = await fetch('/api/models');
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            this.models = await response.json();
            this.renderModelTree();
            this.updateStats();
        } catch (error) {
            console.error('Error loading models:', error);
            this.showError('Failed to load models: ' + error.message);
        }
    }
    
    renderModelTree() {
        const container = document.getElementById('model-tree');
        container.innerHTML = '';
        
        // Check if models data has error
        if (this.models.error) {
            container.innerHTML = `<div class="error">Error loading models: ${this.models.error}</div>`;
            return;
        }
        
        // Check if models_by_directory exists
        if (!this.models.models_by_directory) {
            container.innerHTML = '<div class="error">No models data available</div>';
            return;
        }
        
        let totalModels = 0;
        let totalSize = 0;
        
        for (const [directory, models] of Object.entries(this.models.models_by_directory)) {
            const data = {
                count: models.length,
                models: models
            };
            const directoryNode = this.createDirectoryNode(directory, data);
            container.appendChild(directoryNode);
            
            totalModels += data.count;
            
            // Calculate total size for this directory
            for (const model of data.models) {
                if (model.size && model.size !== 'Unknown' && model.size !== '-') {
                    const sizeBytes = typeof model.size === 'number' ? model.size : this.parseSizeToBytes(model.size);
                    if (sizeBytes > 0) {
                        totalSize += sizeBytes;
                    }
                }
            }
        }
        
        // Update header stats
        document.getElementById('total-models').textContent = totalModels;
        document.getElementById('total-size').textContent = this.formatSize(totalSize);
    }
    
    createDirectoryNode(directory, data) {
        const directoryDiv = document.createElement('div');
        directoryDiv.className = 'directory-node';
        
        // Calculate directory total size
        let dirSize = 0;
        for (const model of data.models) {
            if (model.size && model.size !== 'Unknown' && model.size !== '-') {
                const sizeBytes = typeof model.size === 'number' ? model.size : this.parseSizeToBytes(model.size);
                if (sizeBytes > 0) {
                    dirSize += sizeBytes;
                }
            }
        }
        
        const header = document.createElement('div');
        header.className = 'directory-header';
        header.innerHTML = `
            <span class="directory-toggle">▶</span>
            <span class="directory-name">${directory}/</span>
            <span class="directory-count">${data.count} models</span>
            <span class="directory-size">${this.formatSize(dirSize)}</span>
        `;
        
        const modelsContainer = document.createElement('div');
        modelsContainer.className = 'directory-models';
        
        // Add models
        for (const model of data.models) {
            const modelItem = this.createModelItem(model);
            modelsContainer.appendChild(modelItem);
        }
        
        // Toggle functionality
        header.addEventListener('click', () => {
            const isExpanded = header.classList.contains('expanded');
            if (isExpanded) {
                header.classList.remove('expanded');
                header.querySelector('.directory-toggle').classList.remove('expanded');
                modelsContainer.classList.remove('expanded');
            } else {
                header.classList.add('expanded');
                header.querySelector('.directory-toggle').classList.add('expanded');
                modelsContainer.classList.add('expanded');
            }
        });
        
        directoryDiv.appendChild(header);
        directoryDiv.appendChild(modelsContainer);
        
        return directoryDiv;
    }
    
    createModelItem(model) {
        const item = document.createElement('div');
        item.className = 'model-item';
        
        const statusClass = model.status === 'downloaded' ? 'downloaded' : 'missing';
        const sizeDisplay = model.size ? this.formatSize(model.size) : 'Unknown';
        
        item.innerHTML = `
            <input type="checkbox" class="model-checkbox" data-model="${model.name}" data-directory="${model.directory}">
            <span class="model-name">${model.name}</span>
            <span class="model-size">${sizeDisplay}</span>
            <span class="model-status ${statusClass}">${model.status}</span>
            <div class="model-actions">
                <button class="model-action info" data-model="${model.name}">
                    <i class="fas fa-info-circle"></i>
                </button>
            </div>
        `;
        
        // Checkbox event
        const checkbox = item.querySelector('.model-checkbox');
        checkbox.addEventListener('change', (e) => {
            this.toggleModelSelection(model.name, e.target.checked);
        });
        
        // Info button event
        const infoBtn = item.querySelector('.model-action.info');
        infoBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            this.showModelDetails(model);
        });
        
        return item;
    }
    
    toggleModelSelection(modelName, selected) {
        if (selected) {
            this.selectedModels.add(modelName);
        } else {
            this.selectedModels.delete(modelName);
        }
        
        this.updateStats();
        this.updateDownloadButton();
    }
    
    updateStats() {
        document.getElementById('selected-count').textContent = this.selectedModels.size;
        
        // Calculate selected size
        let selectedSize = 0;
        if (this.models.models_by_directory) {
            for (const [directory, models] of Object.entries(this.models.models_by_directory)) {
                for (const model of models) {
                    if (this.selectedModels.has(model.name)) {
                        if (model.size && model.size !== 'Unknown' && model.size !== '-') {
                            const sizeBytes = typeof model.size === 'number' ? model.size : this.parseSizeToBytes(model.size);
                            if (sizeBytes > 0) {
                                selectedSize += sizeBytes;
                            }
                        }
                    }
                }
            }
        }
        
        document.getElementById('total-size').textContent = this.formatSize(selectedSize);
    }
    
    updateDownloadButton() {
        const downloadBtn = document.getElementById('download-btn');
        downloadBtn.disabled = this.selectedModels.size === 0 || this.isDownloading;
    }
    
    async fetchSizes() {
        if (this.isFetchingSizes) return;
        
        this.isFetchingSizes = true;
        const btn = document.getElementById('fetch-sizes-btn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Fetching...';
        
        try {
            const response = await fetch('/api/fetch-sizes', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            this.showProgress('Fetching model sizes...');
        } catch (error) {
            console.error('Error fetching sizes:', error);
            this.showError('Failed to fetch sizes: ' + error.message);
        } finally {
            this.isFetchingSizes = false;
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-search"></i> Fetch Model Sizes';
        }
    }
    
    selectAll() {
        this.selectedModels.clear();
        
        if (this.models.models_by_directory) {
            for (const [directory, models] of Object.entries(this.models.models_by_directory)) {
                for (const model of models) {
                    this.selectedModels.add(model.name);
                }
            }
        }
        
        this.updateCheckboxes();
        this.updateStats();
        this.updateDownloadButton();
    }
    
    deselectAll() {
        this.selectedModels.clear();
        this.updateCheckboxes();
        this.updateStats();
        this.updateDownloadButton();
    }
    
    updateCheckboxes() {
        document.querySelectorAll('.model-checkbox').forEach(checkbox => {
            checkbox.checked = this.selectedModels.has(checkbox.dataset.model);
        });
    }
    
    async downloadModels() {
        if (this.selectedModels.size === 0 || this.isDownloading) return;
        
        this.isDownloading = true;
        this.updateDownloadButton();
        
        const selectedModelsList = [];
        if (this.models.models_by_directory) {
            for (const [directory, models] of Object.entries(this.models.models_by_directory)) {
                for (const model of models) {
                    if (this.selectedModels.has(model.name)) {
                        selectedModelsList.push({
                            name: model.name,
                            directory: model.directory,
                            url: model.url
                        });
                    }
                }
            }
        }
        
        try {
            const response = await fetch('/api/download', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ models: selectedModelsList })
            });
            
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            this.showProgress('Starting download...');
            document.getElementById('stop-download-btn').disabled = false;
        } catch (error) {
            console.error('Error starting download:', error);
            this.showError('Failed to start download: ' + error.message);
            this.isDownloading = false;
            this.updateDownloadButton();
        }
    }
    
    async stopDownload() {
        try {
            await fetch('/api/download/stop', { method: 'POST' });
            this.isDownloading = false;
            this.updateDownloadButton();
            document.getElementById('stop-download-btn').disabled = true;
        } catch (error) {
            console.error('Error stopping download:', error);
        }
    }
    
    connectSSE() {
        this.sseConnection = new EventSource('/api/progress');
        
        this.sseConnection.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                this.handleSSEMessage(data);
            } catch (error) {
                console.error('Error parsing SSE message:', error);
            }
        };
        
        this.sseConnection.onerror = (error) => {
            console.error('SSE connection error:', error);
            // Attempt to reconnect after 3 seconds
            setTimeout(() => {
                if (this.sseConnection.readyState === EventSource.CLOSED) {
                    this.connectSSE();
                }
            }, 3000);
        };
    }
    
    handleSSEMessage(data) {
        switch (data.type) {
            case 'size_progress':
                this.updateSizeProgress(data.data);
                break;
            case 'sizes_complete':
                this.handleSizesComplete(data.data);
                break;
            case 'download_start':
                this.handleDownloadStart(data.data);
                break;
            case 'download_progress':
                this.handleDownloadProgress(data.data);
                break;
            case 'download_complete':
                this.handleDownloadComplete(data.data);
                break;
            case 'download_error':
                this.handleDownloadError(data.data);
                break;
            case 'download_finished':
                this.handleDownloadFinished(data.data);
                break;
            case 'hfd_progress':
                this.handleHFDProgress(data.data);
                break;
            case 'hfd_progress_update':
                this.handleHFDProgressUpdate(data.data);
                break;
            case 'keepalive':
                // Ignore keepalive messages
                break;
        }
    }
    
    updateSizeProgress(data) {
        const progress = (data.current / data.total) * 100;
        this.showProgress(`Fetching sizes: ${data.current}/${data.total} (${progress.toFixed(1)}%)`);
    }
    
    handleSizesComplete(data) {
        this.hideProgress();
        this.loadModels(); // Reload to show updated sizes
        this.showSuccess('Size fetching completed!');
    }
    
    handleDownloadStart(data) {
        this.showProgress(`Starting download: ${data.model}`);
    }
    
    handleDownloadProgress(data) {
        if (data.status === 'downloading') {
            this.showProgress(`Downloading ${data.model}: ${data.progress.toFixed(1)}%`);
        } else if (data.status === 'skipped') {
            this.showProgress(`Skipped: ${data.model} (already exists)`);
        }
    }
    
    handleDownloadComplete(data) {
        this.showSuccess(`Downloaded: ${data.model}`);
    }
    
    handleDownloadError(data) {
        this.showError(`Download failed: ${data.model} - ${data.error}`);
    }
    
    handleDownloadFinished(data) {
        this.isDownloading = false;
        this.updateDownloadButton();
        document.getElementById('stop-download-btn').disabled = true;
        this.hideProgress();
        
        const stats = data.stats;
        this.showDownloadStatus(stats);
        this.loadModels(); // Reload to show updated status
    }
    
    handleHFDProgress(data) {
        // Handle general HFD progress updates
        if (data && Object.keys(data).length > 0) {
            for (const [modelName, progressInfo] of Object.entries(data)) {
                this.updateHFDProgress(modelName, progressInfo);
            }
            // Update download queue display
            this.updateDownloadQueue(data);
        }
    }
    
    handleHFDProgressUpdate(data) {
        // Handle individual HFD progress updates
        if (data && data.model) {
            this.updateHFDProgress(data.model, data);
        }
    }
    
    updateHFDProgress(modelName, progressInfo) {
        if (progressInfo.status === 'downloading') {
            const progress = progressInfo.progress || 0;
            this.showProgress(`Downloading ${modelName}: ${progress.toFixed(1)}%`, progress);
        } else if (progressInfo.status === 'completed') {
            this.showSuccess(`Downloaded: ${modelName}`);
            this.hideProgress();
            // Reload models to update status
            this.loadModels();
        } else if (progressInfo.status === 'error') {
            this.showError(`Download failed: ${modelName} - ${progressInfo.error_message || 'Unknown error'}`);
            this.hideProgress();
        } else if (progressInfo.status === 'pending') {
            this.showProgress(`Preparing download: ${modelName}`, 0);
        }
    }
    
    updateDownloadQueue(progressData) {
        const queueContainer = document.getElementById('download-queue');
        const queueList = document.getElementById('queue-list');
        
        if (!queueContainer || !queueList) return;
        
        const queueSize = progressData.queue_size || 0;
        const activeDownloads = progressData.active_downloads || {};
        const activeKeys = Object.keys(activeDownloads);
        
        if (queueSize > 0 || activeKeys.length > 0) {
            queueContainer.style.display = 'block';
            
            let html = '';
            
            // Show active downloads
            activeKeys.forEach(modelName => {
                const info = activeDownloads[modelName];
                const progress = info.progress || 0;
                const speed = info.speed || 0;
                const downloaded = info.downloaded_bytes || 0;
                const total = info.total_bytes || 0;
                
                html += `
                    <div class="queue-item active">
                        <div class="queue-item-header">
                            <div class="queue-item-name">${modelName}</div>
                            <div class="queue-item-status">Downloading</div>
                        </div>
                        <div class="queue-item-progress">
                            Progress: ${progress.toFixed(1)}% 
                            (${this.formatSize(downloaded)} / ${this.formatSize(total)})
                            | Speed: ${this.formatSize(speed)}/s
                        </div>
                    </div>
                `;
            });
            
            // Show queued count
            if (queueSize > 0) {
                html += `
                    <div class="queue-item queued">
                        <div class="queue-item-header">
                            <div class="queue-item-name">Queued Models</div>
                            <div class="queue-item-status">${queueSize} waiting</div>
                        </div>
                        <div class="queue-item-progress">
                            These models will start downloading automatically
                        </div>
                    </div>
                `;
            }
            
            queueList.innerHTML = html;
        } else {
            queueContainer.style.display = 'none';
        }
    }
    
    showDownloadStatus(stats) {
        const statusDiv = document.getElementById('download-status');
        document.getElementById('status-total').textContent = stats.total;
        document.getElementById('status-downloaded').textContent = stats.downloaded;
        document.getElementById('status-skipped').textContent = stats.skipped;
        document.getElementById('status-failed').textContent = stats.failed;
        
        statusDiv.style.display = 'block';
    }
    
    showModelDetails(model) {
        document.getElementById('detail-name').textContent = model.name;
        document.getElementById('detail-size').textContent = model.size ? this.formatSize(model.size) : 'Unknown';
        document.getElementById('detail-directory').textContent = model.directory;
        document.getElementById('detail-status').textContent = model.status;
        document.getElementById('detail-workflow').textContent = model.workflow || 'N/A';
        document.getElementById('detail-node-type').textContent = model.node_type || 'N/A';
        document.getElementById('detail-url').href = model.url;
        
        document.getElementById('model-modal').style.display = 'block';
    }
    
    closeModal() {
        document.getElementById('model-modal').style.display = 'none';
    }
    
    showProgress(message, percentage = null) {
        const container = document.getElementById('progress-container');
        const text = document.getElementById('progress-text');
        const percentageEl = document.getElementById('progress-percentage');
        const progressFill = document.getElementById('progress-fill');
        
        text.textContent = message;
        
        if (percentage !== null) {
            percentageEl.textContent = `${percentage.toFixed(1)}%`;
            if (progressFill) {
                progressFill.style.width = `${percentage}%`;
            }
        } else {
            percentageEl.textContent = '0%';
            if (progressFill) {
                progressFill.style.width = '0%';
            }
        }
        
        container.style.display = 'block';
    }
    
    hideProgress() {
        document.getElementById('progress-container').style.display = 'none';
    }
    
    showSuccess(message) {
        // Simple success notification (could be enhanced with toast notifications)
        console.log('Success:', message);
    }
    
    showError(message) {
        // Simple error notification (could be enhanced with toast notifications)
        console.error('Error:', message);
        alert(message); // Fallback to alert for now
    }
    
    // Utility functions
    parseSizeToBytes(sizeStr) {
        if (!sizeStr || sizeStr === 'Unknown' || sizeStr === '-') return 0;
        
        const units = { 'B': 1, 'KB': 1024, 'MB': 1024*1024, 'GB': 1024*1024*1024, 'TB': 1024*1024*1024*1024 };
        const match = sizeStr.match(/^([\d.]+)\s*([A-Z]+)$/);
        
        if (match) {
            const value = parseFloat(match[1]);
            const unit = match[2];
            return value * (units[unit] || 0);
        }
        
        return 0;
    }
    
    formatSize(bytes) {
        if (bytes === 0) return '0 B';
        
        const units = ['B', 'KB', 'MB', 'GB', 'TB'];
        let i = 0;
        while (bytes >= 1024 && i < units.length - 1) {
            bytes /= 1024;
            i++;
        }
        
        return `${bytes.toFixed(1)} ${units[i]}`;
    }
}

// Initialize the application when the DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new ModelDownloader();
});
