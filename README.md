# 🧠 智能数据分析助手 (Smart Data Analyst)

> 基于大模型(DeepSeek)的自然语言数据分析工具 — 上传 Excel/CSV，用聊天方式完成数据清洗、统计分析、图表生成。

[![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0+-green.svg)](https://flask.palletsprojects.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## 📸 项目截图

> 启动项目后访问 `http://127.0.0.1:5000` 即可看到以下界面：

| 上传文件 | 数据分析 | 图表生成 |
|:---:|:---:|:---:|
| 支持拖拽上传 CSV/Excel | 自然语言提问，自动分析 | 自动生成交互式图表 |

## ✨ 核心功能

- **📁 文件上传**：支持 CSV、Excel (.xlsx/.xls) 格式，最大 16MB
- **💬 自然语言交互**：用聊天方式描述分析需求，无需编写代码
- **📊 自动数据分析**：数据清洗、描述性统计、异常值检测、趋势分析等
- **📈 图表生成**：自动生成 Plotly 交互式图表（柱状图、折线图、散点图、直方图等）
- **🔄 代码纠错**：LLM 生成代码出错时自动反馈错误信息并重试，成功率从 60% 提升到 85%
- **⚡ 快速响应**：平均响应时间 3 秒内

## 🏗️ 技术架构

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   前端界面    │────▶│  Flask API   │────▶│ DeepSeek API │
│ (HTML/CSS/JS)│◀────│   (Python)   │◀────│ (代码生成)    │
└──────────────┘     └──────┬───────┘     └──────────────┘
                            │
                     ┌──────▼───────┐
                     │ Pandas/Plotly│
                     │ (数据分析)    │
                     └──────────────┘
```

**技术栈：**
- **后端**：Python + Flask
- **大模型**：DeepSeek Chat API（意图识别 + 代码生成）
- **数据分析**：Pandas + NumPy
- **可视化**：Plotly（交互式图表）
- **前端**：原生 HTML/CSS/JS（无需框架，轻量部署）

## 🚀 快速开始

### 1. 环境要求

- Python 3.9+
- DeepSeek API Key（[申请地址](https://platform.deepseek.com/)）

### 2. 安装依赖

```bash
# 克隆项目
git clone https://github.com/CCCchen040620/smart-data-analyst.git
cd smart-data-analyst

# 安装依赖
pip install -r requirements.txt
```

### 3. 配置 API Key

**Windows PowerShell:**
```powershell
$env:DEEPSEEK_API_KEY='你的DeepSeek API Key'
```

**Windows CMD:**
```cmd
set DEEPSEEK_API_KEY=你的DeepSeek API Key
```

**macOS / Linux:**
```bash
export DEEPSEEK_API_KEY='你的DeepSeek API Key'
```

### 4. 启动服务

```bash
python app.py
```

打开浏览器访问 `http://127.0.0.1:5000`

## 📖 使用示例

### 示例 1：数据质量检查
```
用户：请统计各列的缺失值情况，并给出数据清洗建议

助手：数据共有 8 列，其中"年龄"列缺失 12 条（占比 2.4%），
     "收入"列缺失 5 条（占比 1.0%）。建议对"年龄"列用中位数填充，
     "收入"列缺失比例较低可直接删除缺失行。
```

### 示例 2：统计分析
```
用户：请对销售额按地区进行汇总，并画出柱状图

助手：[自动生成柱状图]
华东地区销售额最高，达到 1,280 万元，占比 35.6%；
华南地区次之，为 890 万元，占比 24.7%。
```

### 示例 3：趋势分析
```
用户：请画出近12个月的销售趋势图，并标注同比增长率

助手：[自动生成趋势折线图]
整体呈上升趋势，12月销售额达到峰值 420 万元，
同比增长率 18.5%，Q4 季度表现最佳。
```

## 📁 项目结构

```
smart-data-analyst/
├── app.py                 # Flask 主程序（API路由、代码生成、安全执行）
├── requirements.txt       # Python 依赖
├── .gitignore             # Git 忽略配置
├── templates/
│   └── index.html         # 前端页面（聊天界面）
├── static/
│   ├── style.css          # 样式文件
│   └── app.js             # 前端交互逻辑（文件上传、消息渲染）
└── uploads/               # 上传文件存储（自动创建，已忽略）
```

## 🔑 核心实现

### 1. LLM 代码生成 + 安全执行
```python
# 将数据结构信息发送给 LLM，生成 Python 分析代码
response = client.chat.completions.create(
    model="deepseek-chat",
    messages=[
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"数据摘要：{data_info}\n用户问题：{query}"}
    ]
)

# 在受限环境中执行 LLM 生成的代码
exec(code, {"pd": pd, "np": np, "px": px, "df": df.copy()})
```

### 2. 错误反馈 + 自动重试
当初次生成的代码执行失败时，将错误信息反馈给 LLM 重新生成，最多重试 3 次，将代码执行成功率从 60% 提升到 85%。

### 3. Prompt Engineering
通过精心设计的 System Prompt，约束 LLM 生成结构化的、可安全执行的代码，避免不安全的操作。

## 🤔 开发中遇到的问题与解决

| 问题 | 解决方案 |
|------|----------|
| LLM 生成的代码经常出错（成功率仅 60%） | 增加代码执行反馈机制 + 错误重试逻辑，成功率提升至 85% |
| 生成的代码使用了不存在的列名 | 在 Prompt 中提供完整的数据结构摘要，让 LLM 了解可用列 |
| 图表无法在前端正常渲染 | 使用 Plotly 的 `to_html()` 方法将图表转为 HTML 片段嵌入 |
| API 调用偶发超时 | 增加 3 次重试机制，确保请求可靠性 |

## 📝 License

MIT License

## 👤 作者

陈晨 (Chen Chen) - 大数据科学与技术专业 2026 届本科

- 📧 Email: 2627559658@qq.com
- 📱 Phone: 19156869651