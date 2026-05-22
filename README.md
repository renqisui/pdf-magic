# PDF Magic - AI PDF Processing Tool

## 快速开始

```bash
# 基本使用（提取文本）
python3 pdf_magic.py 你的文件.pdf

# 提取文本 + AI摘要（需要设置API Key）
PDFMAGIC_API_KEY=你的key python3 pdf_magic.py 你的文件.pdf --summary

# 提取表格
python3 pdf_magic.py 你的文件.pdf --tables --output markdown

# 全部功能
python3 pdf_magic.py 你的文件.pdf --summary --tables --output json
```

## 环境变量配置（可选）

设置以下环境变量可启用AI摘要功能：

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `PDFMAGIC_API_KEY` | API密钥 | (必填才能用AI) |
| `PDFMAGIC_AI_PROVIDER` | AI提供商 | `deepseek` |
| `PDFMAGIC_BASE_URL` | API地址 | `https://api.deepseek.com` |
| `PDFMAGIC_MODEL` | 模型名 | `deepseek-chat` |
| `PDFMAGIC_TEMPERATURE` | 创意温度 | `0.3` |

### 推荐配置

**DeepSeek（便宜好用）：**
```bash
export PDFMAGIC_API_KEY=你的DeepSeek key
export PDFMAGIC_BASE_URL=https://api.deepseek.com
export PDFMAGIC_MODEL=deepseek-chat
```

**OpenAI：**
```bash
export PDFMAGIC_API_KEY=你的OpenAI key
export PDFMAGIC_BASE_URL=https://api.openai.com/v1
export PDFMAGIC_MODEL=gpt-4o-mini
```

## 输出格式

### `--output text`（默认）
可读的终端报告格式。

### `--output json`
结构化JSON，适合程序调用。

### `--output markdown`
Markdown格式，可直接复制到Notion/飞书等。

## 技术栈

- Python 3
- PyMuPDF (PDF解析)
- pdfplumber (表格提取)
- DeepSeek/OpenAI API (AI摘要)

## 安装

```bash
pip install pymupdf pdfplumber openai
```
