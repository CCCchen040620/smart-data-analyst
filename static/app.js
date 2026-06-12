// 智能数据分析助手 - 前端交互逻辑

let currentSessionId = null;

// ============================================================
// 文件上传
// ============================================================
const uploadArea = document.getElementById('uploadArea');
const fileInput = document.getElementById('fileInput');
const uploadStatus = document.getElementById('uploadStatus');
const uploadStatusText = document.getElementById('uploadStatusText');

uploadArea.addEventListener('click', () => fileInput.click());

uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.classList.add('drag-over');
});

uploadArea.addEventListener('dragleave', () => {
    uploadArea.classList.remove('drag-over');
});

uploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadArea.classList.remove('drag-over');
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        handleFile(files[0]);
    }
});

fileInput.addEventListener('change', () => {
    if (fileInput.files.length > 0) {
        handleFile(fileInput.files[0]);
    }
});

async function handleFile(file) {
    // 验证文件类型
    const validTypes = ['.csv', '.xlsx', '.xls'];
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!validTypes.includes(ext)) {
        alert('不支持的文件格式，请上传 CSV 或 Excel 文件');
        return;
    }

    // 显示上传状态
    uploadArea.style.display = 'none';
    uploadStatus.style.display = 'flex';
    uploadStatusText.textContent = '正在上传和解析文件...';

    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });

        const result = await response.json();

        if (result.error) {
            alert('上传失败: ' + result.error);
            resetUpload();
            return;
        }

        currentSessionId = result.session_id;
        showDataSummary(result);
        showChat();

    } catch (err) {
        alert('上传出错: ' + err.message);
        resetUpload();
    }
}

function showDataSummary(result) {
    document.getElementById('uploadStatus').style.display = 'none';
    document.getElementById('dataSummary').style.display = 'block';
    document.getElementById('dataFilename').textContent = result.filename;

    const info = result.info;
    const grid = document.getElementById('summaryGrid');
    let html = '';

    html += `<div class="summary-item"><div class="label">数据行数</div><div class="value">${info.shape[0].toLocaleString()} 行</div></div>`;
    html += `<div class="summary-item"><div class="label">数据列数</div><div class="value">${info.shape[1]} 列</div></div>`;
    html += `<div class="summary-item"><div class="label">缺失值总数</div><div class="value">${Object.values(info.missing).reduce((a,b) => a+b, 0)}</div></div>`;

    // 列名
    html += `<div class="summary-item" style="grid-column: span 2;"><div class="label">数据列</div><div class="value" style="font-size:12px;">${info.columns.join(', ')}</div></div>`;

    grid.innerHTML = html;
}

function showChat() {
    document.getElementById('chatSection').style.display = 'block';
    const chatMessages = document.getElementById('chatMessages');

    // 欢迎消息
    chatMessages.innerHTML = '';
    addAssistantMessage('✅ 数据已加载成功！你可以开始提问了。试试下方的快捷问题，或者输入你自己的分析需求。');
}

function resetUpload() {
    uploadArea.style.display = '';
    uploadStatus.style.display = 'none';
    document.getElementById('dataSummary').style.display = 'none';
    document.getElementById('chatSection').style.display = 'none';
    currentSessionId = null;
    if (fileInput) fileInput.value = '';
}

function resetData() {
    resetUpload();
}

// ============================================================
// 聊天交互
// ============================================================
function sendQuick(question) {
    document.getElementById('chatInput').value = question;
    sendQuery();
}

async function sendQuery() {
    const input = document.getElementById('chatInput');
    const query = input.value.trim();

    if (!query) return;
    if (!currentSessionId) {
        alert('请先上传数据文件');
        return;
    }

    // 添加用户消息
    addUserMessage(query);
    input.value = '';
    input.style.height = 'auto';

    // 禁用发送按钮
    const sendBtn = document.getElementById('sendBtn');
    sendBtn.disabled = true;
    sendBtn.textContent = '思考中...';

    // 添加加载动画
    const loadingId = addLoadingMessage();

    try {
        const response = await fetch('/analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: currentSessionId,
                query: query
            })
        });

        const result = await response.json();

        // 移除加载动画
        removeLoadingMessage(loadingId);

        if (result.error) {
            addAssistantMessage('❌ ' + result.error, true);
        } else {
            // 显示结果
            let content = '';

            if (result.result_text) {
                content += `<p>${escapeHtml(result.result_text)}</p>`;
            }

            if (result.attempts && result.attempts > 1) {
                content += `<p><small style="color:#999;">（代码经过 ${result.attempts} 次尝试后成功执行）</small></p>`;
            }

            if (result.code && result.attempts > 1) {
                // 只有重试过才显示代码
            }

            if (result.chart_html) {
                // 先添加文本结果
                if (content) {
                    addAssistantMessage(content);
                }
                // 再添加图表
                addChartMessage(result.chart_html);
            } else {
                addAssistantMessage(content || '分析完成');
            }
        }

    } catch (err) {
        removeLoadingMessage(loadingId);
        addAssistantMessage('❌ 网络请求失败: ' + err.message, true);
    }

    // 恢复发送按钮
    sendBtn.disabled = false;
    sendBtn.textContent = '发送';
}

// ============================================================
// 消息渲染
// ============================================================
function addUserMessage(text) {
    const messages = document.getElementById('chatMessages');
    const div = document.createElement('div');
    div.className = 'message user';
    div.innerHTML = `<div class="bubble">${escapeHtml(text)}</div>`;
    messages.appendChild(div);
    scrollToBottom();
}

function addAssistantMessage(content, isError = false) {
    const messages = document.getElementById('chatMessages');
    const div = document.createElement('div');
    div.className = 'message assistant';
    div.innerHTML = `
        <div class="avatar">🤖</div>
        <div class="bubble${isError ? ' error-msg' : ''}">${content}</div>
    `;
    messages.appendChild(div);
    scrollToBottom();
}

function addChartMessage(chartHtml) {
    const messages = document.getElementById('chatMessages');
    const div = document.createElement('div');
    div.className = 'message assistant';
    div.innerHTML = `
        <div class="avatar">📊</div>
        <div class="bubble">
            <div class="chart-container">${chartHtml}</div>
        </div>
    `;
    messages.appendChild(div);
    scrollToBottom();
}

function addLoadingMessage() {
    const messages = document.getElementById('chatMessages');
    const id = 'loading-' + Date.now();
    const div = document.createElement('div');
    div.id = id;
    div.className = 'message assistant';
    div.innerHTML = `
        <div class="avatar">🤖</div>
        <div class="bubble">
            <div class="typing-dots">
                <span></span><span></span><span></span>
            </div>
        </div>
    `;
    messages.appendChild(div);
    scrollToBottom();
    return id;
}

function removeLoadingMessage(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

function scrollToBottom() {
    const messages = document.getElementById('chatMessages');
    messages.scrollTop = messages.scrollHeight;
}

// ============================================================
// 工具函数
// ============================================================
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML.replace(/\n/g, '<br>');
}

// 键盘快捷键：Enter 发送，Shift+Enter 换行
document.getElementById('chatInput').addEventListener('keydown', function(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendQuery();
    }
});

// 自动调整 textarea 高度
document.getElementById('chatInput').addEventListener('input', function() {
    this.style.height = 'auto';
    this.style.height = Math.min(this.scrollHeight, 120) + 'px';
});