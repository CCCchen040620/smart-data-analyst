# -*- coding: utf-8 -*-
"""
智能数据分析助手 - Smart Data Analyst
基于大模型(DeepSeek)的自然语言数据分析工具
上传 Excel/CSV 文件，用聊天方式完成数据清洗、统计分析、图表生成
"""

import os
import json
import traceback
import re
from io import BytesIO

import pandas as pd
import plotly.express as px
import plotly.io as pio
from flask import Flask, render_template, request, jsonify, send_file
from openai import OpenAI

# ============================================================
# 配置
# ============================================================
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 最大 16MB 上传
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# DeepSeek API 配置 - 请在环境变量中设置 DEEPSEEK_API_KEY
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "your-api-key-here")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"

client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)

# 存储已加载的数据（简单起见用全局字典，生产环境建议用 session 或数据库）
data_store = {}

SYSTEM_PROMPT = """你是一个数据分析助手。用户上传了数据文件，你需要根据用户的问题生成 Python 代码来分析和回答问题。

## 可用的数据
当前数据已加载到 DataFrame `df` 中，你可以直接使用。变量 `data_info` 包含了数据的列名、类型和基本统计信息。

## 可用的库
- pandas (已 import 为 pd)
- numpy (已 import 为 np)
- plotly.express (已 import 为 px，用于生成交互式图表)

## 代码规范
1. 所有代码必须用 Markdown 代码块包裹，格式为 ```python ... ```
2. 代码必须是完整可执行的
3. 图表相关的代码：使用 plotly.express 生成图表，将 fig 对象赋值给变量 _chart_fig，不要调用 fig.show()
   - 例如: _chart_fig = px.bar(df.groupby('category')['value'].sum().reset_index(), x='category', y='value', title='按类别统计')
   - 图表需要合适的标题、轴标签
4. 分析结果：将最终发现和结论存储在 _result_text 变量中（字符串）
   - 例如: _result_text = "分析完成：共3个类别，最高销售额的类别是A，达到500万元"
5. 不要使用 input()、print() 等交互语句
6. 不要调用 df.head() 查看数据——使用 data_info 即可了解数据结构
7. 生成的代码要简洁高效"""

RETRY_PROMPT = """上次生成的代码执行时报错了，错误信息如下：

```
{error}
```

请根据错误信息修正代码，确保代码能正确执行。同样将代码放在 ```python ... ``` 中。"""


# ============================================================
# 核心逻辑：代码生成 + 安全执行
# ============================================================
def get_data_info(df):
    """获取数据摘要信息"""
    info = {
        "shape": df.shape,
        "columns": list(df.columns),
        "dtypes": df.dtypes.astype(str).to_dict(),
        "missing": df.isnull().sum().to_dict(),
        "sample_head": df.head(3).to_dict(orient="records"),
        "numeric_columns": list(df.select_dtypes(include=['number']).columns),
        "numeric_stats": {}
    }
    # 数值列的基本统计
    for col in info["numeric_columns"][:10]:  # 最多10列
        info["numeric_stats"][col] = {
            "mean": round(df[col].mean(), 2) if pd.notna(df[col].mean()) else None,
            "min": round(df[col].min(), 2) if pd.notna(df[col].min()) else None,
            "max": round(df[col].max(), 2) if pd.notna(df[col].max()) else None,
            "unique": int(df[col].nunique())
        }
    return info


def call_deepseek(messages, temperature=0.3, max_trials=3):
    """调用 DeepSeek API，带重试"""
    for trial in range(max_trials):
        try:
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=messages,
                temperature=temperature,
                max_tokens=4096
            )
            return response.choices[0].message.content
        except Exception as e:
            if trial == max_trials - 1:
                raise
            print(f"API 调用失败，重试 {trial + 1}/{max_trials}: {e}")
    return None


def extract_code(response_text):
    """从 LLM 响应中提取 Python 代码块"""
    pattern = r'```python\s*\n(.*?)```'
    matches = re.findall(pattern, response_text, re.DOTALL)
    if not matches:
        # 尝试匹配无语言标记的代码块
        pattern = r'```\s*\n(.*?)```'
        matches = re.findall(pattern, response_text, re.DOTALL)
    return matches[0].strip() if matches else None


def execute_code(code, df, session_id):
    """在受限环境中执行代码，捕获输出和图表"""
    exec_globals = {
        "pd": pd,
        "np": __import__("numpy"),
        "px": px,
        "df": df.copy(),  # 使用副本避免修改原始数据
        "data_info": get_data_info(df),
        "_chart_fig": None,
        "_result_text": ""
    }

    try:
        exec(code, exec_globals)
        chart_fig = exec_globals.get("_chart_fig")
        result_text = exec_globals.get("_result_text", "")

        chart_html = None
        if chart_fig is not None:
            chart_html = pio.to_html(chart_fig, full_html=False, include_plotlyjs='cdn')

        return {
            "success": True,
            "result_text": result_text or "代码执行完成",
            "chart_html": chart_html
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "traceback": traceback.format_exc()
        }


def run_analysis(df, user_query, session_id, max_retries=3):
    """
    完整的分析流程：
    1. 调用 LLM 生成代码
    2. 执行代码
    3. 如果失败，将错误反馈给 LLM 重试
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"数据摘要：{json.dumps(get_data_info(df), ensure_ascii=False)}\n\n用户问题：{user_query}"}
    ]

    for attempt in range(max_retries + 1):
        response = call_deepseek(messages)
        if not response:
            return {"success": False, "error": "API 调用失败，请检查 API Key"}

        code = extract_code(response)
        if not code:
            return {"success": False, "error": "未能从响应中提取代码", "raw_response": response}

        result = execute_code(code, df, session_id)

        if result["success"]:
            result["code"] = code
            result["attempts"] = attempt + 1
            return result

        # 代码执行失败，将错误反馈给 LLM
        if attempt < max_retries:
            messages.append({"role": "assistant", "content": response})
            messages.append({"role": "user", "content": RETRY_PROMPT.format(error=result["error"])})

    result["code"] = code
    result["attempts"] = max_retries + 1
    return result


# ============================================================
# Flask 路由
# ============================================================
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    """上传数据文件"""
    if 'file' not in request.files:
        return jsonify({"error": "未找到文件"}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "未选择文件"}), 400

    filename = file.filename
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

    try:
        file.save(filepath)

        # 读取文件
        if filename.endswith('.csv'):
            df = pd.read_csv(filepath)
        elif filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(filepath)
        else:
            return jsonify({"error": "不支持的文件格式，请上传 CSV 或 Excel 文件"}), 400

        # 存储在全局字典中
        import hashlib
        session_id = hashlib.md5(filename.encode()).hexdigest()[:8]
        data_store[session_id] = {
            "df": df,
            "filename": filename
        }

        info = get_data_info(df)

        return jsonify({
            "session_id": session_id,
            "filename": filename,
            "info": info
        })

    except Exception as e:
        return jsonify({"error": f"文件读取失败: {str(e)}"}), 500


@app.route('/analyze', methods=['POST'])
def analyze():
    """分析数据"""
    data = request.json
    session_id = data.get("session_id")
    query = data.get("query", "").strip()

    if not session_id or session_id not in data_store:
        return jsonify({"error": "请先上传数据文件"}), 400
    if not query:
        return jsonify({"error": "请输入问题"}), 400

    df = data_store[session_id]["df"]

    result = run_analysis(df, query, session_id)

    return jsonify(result)


@app.route('/download_data/<session_id>')
def download_data(session_id):
    """下载处理后的数据"""
    if session_id not in data_store:
        return jsonify({"error": "会话不存在"}), 404

    df = data_store[session_id]["df"]
    output = BytesIO()
    df.to_csv(output, index=False, encoding='utf-8-sig')
    output.seek(0)

    return send_file(
        output,
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'processed_data_{session_id}.csv'
    )


def check_api_key():
    """启动前检查 API Key"""
    if DEEPSEEK_API_KEY == "your-api-key-here":
        print("=" * 60)
        print("⚠️  警告：未设置 DeepSeek API Key！")
        print("请设置环境变量：")
        print("  Windows PowerShell: $env:DEEPSEEK_API_KEY='your-key'")
        print("  Windows CMD:         set DEEPSEEK_API_KEY=your-key")
        print("=" * 60)


if __name__ == '__main__':
    check_api_key()
    print("\n🚀 智能数据分析助手启动中...")
    print("📂 访问地址: http://127.0.0.1:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)