---
name: doubao-api
description: "Doubao (Volcano Engine) API client for chat completions and image generation. Invoke when user wants to call Doubao/Seedream API, generate images, or chat with Doubao models."
---

# Doubao API

火山引擎 Doubao API 调用封装，支持**聊天补全**和**图像生成**两种模式。

## 环境配置

使用前需设置环境变量（可写入 `.env` 文件或提前 export）：

```bash
export DOUBAO_API_KEY="your-api-key"
export DOUBAO_API_URL="https://ark.cn-beijing.volces.com/api/v3"
```

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DOUBAO_API_KEY` | 火山引擎 API 密钥 | 必须设置 |
| `DOUBAO_API_URL` | API 基础地址 | `https://ark.cn-beijing.volces.com/api/v3` |
| `DOUBAO_MOCK_EN=true` | 离线 mock 模式（仅图像生成） | `false` |
| `DOUBAO_DEBUG=1` | 开启调试输出 | `0` |

## 模式一：聊天补全 (Chat Completions)

### 使用方式

```python
from doubao_client import chat_complete

response = chat_complete(
    prompt="你好，请介绍一下你自己",
    model="doubao-seed-2-0-code-preview-260215",
    system_prompt="你是一个友好的AI助手",
    temperature=0.7,
    max_tokens=2048,
)
print(response)
```

### 参数说明

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `prompt` | str | 是 | 用户输入的提示词 |
| `model` | str | 否 | 模型名称，默认 `doubao-seed-2-0-code-preview-260215` |
| `system_prompt` | str | 否 | 系统提示词 |
| `temperature` | float | 否 | 采样温度，0-2，默认 0.7 |
| `max_tokens` | int | 否 | 最大生令牌数，默认 2048 |
| `api_key` | str | 否 | 覆盖环境变量的 API Key |
| `api_url` | str | 否 | 覆盖环境变量的 API URL |

### 返回值

字符串类型，直接返回 AI 的回复内容。

### 常用聊天模型

| 模型 | 说明 | 状态 |
|------|------|------|
| `doubao-seed-2-0-code-preview-260215` | 代码预览模型 | ✅ 已测试可用 |
| `doubao-seed-2-0-pro-260215` | Pro 模型 | 需测试 |
| `doubao-1.5-ui-tars-250328` | UI 任务模型 | 需测试 |

## 模式二：图像生成 (Image Generation / Seedream 4.5)

### 使用方式

```python
from doubao_client import generate_image

paths = generate_image(
    prompt="一只可爱的橙色猫咪，像素风格",
    reference_image_paths=["/path/to/ref.png"],  # 可选
    aspect_ratio="1:1",
    sequential=True,  # 生成多张连贯图像
    out_dir="./output",
    out_prefix="cat",
)
print("生成的文件:", paths)
```

### 参数说明

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `prompt` | str | 是 | 图像描述词 |
| `reference_image_paths` | list[str] | 否 | 参考图路径（本地或URL） |
| `aspect_ratio` | str | 否 | 宽高比，默认 `1:1` |
| `sequential` | bool | 否 | 启用连续图像生成，默认 `False` |
| `out_dir` | str | 是 | 输出目录 |
| `out_prefix` | str | 是 | 输出文件前缀 |
| `api_key` | str | 否 | 覆盖环境变量的 API Key |
| `api_url` | str | 否 | 覆盖环境变量的 API URL |

### 支持的宽高比

| 值 | 像素尺寸 |
|----|----------|
| `1:1` | 4096x4096 |
| `4:3` | 3840x2880 |
| `3:4` | 2880x3840 |
| `16:9` | 3840x2160 |
| `9:16` | 2160x3840 |
| `3:2` | 3840x2560 |
| `2:3` | 2560x3840 |

### 返回值

返回生成的图像文件路径列表（`.png` 格式）。

## 完整使用示例

```python
import os
from pathlib import Path

os.environ["DOUBAO_API_KEY"] = "your-api-key-here"
os.environ["DOUBAO_API_URL"] = "https://ark.cn-beijing.volces.com/api/v3"
os.environ["DOUBAO_DEBUG"] = "1"  # 开启调试

from doubao_client import chat_complete, generate_image

# 聊天示例
answer = chat_complete(
    prompt="用一句话形容天空",
    model="doubao-seed-2-0-code-preview-260215",
    temperature=0.9,
)
print(f"AI说: {answer}")

# 图像生成示例
output_dir = Path("./test_output")
output_dir.mkdir(exist_ok=True)

images = generate_image(
    prompt="一只像素风格的可爱柴犬，透明背景",
    aspect_ratio="1:1",
    out_dir=output_dir,
    out_prefix="shiba",
)
print(f"生成了 {len(images)} 张图像")
```

## 错误处理

所有函数在出错时会抛出 `DoubaoError` 异常，包含错误码和人类可读的消息：

```python
from doubao_client import DoubaoError, chat_complete

try:
    result = chat_complete(prompt="你好")
except DoubaoError as e:
    print(f"错误码: {e.code}")
    print(f"错误信息: {e.message}")
```

### 错误码

| 错误码 | 说明 |
|--------|------|
| `E_NO_KEY` | 未设置 DOUBAO_API_KEY |
| `E_NO_URL` | 未设置 DOUBAO_API_URL |
| `E_NETWORK` | 网络请求失败 |
| `E_HTTP_xxx` | HTTP 状态码错误 |
| `E_NO_DATA` | 响应无数据 |
| `E_BAD_RATIO` | 不支持的宽高比 |
| `E_TOO_MANY_REFS` | 参考图超过14张 |
| `E_REF_NOT_FOUND` | 参考图文件不存在 |

## 直接调用脚本

```bash
# 聊天模式
python doubao_client.py --chat --prompt "你好"

# 图像生成模式
python doubao_client.py --image --prompt "一只猫" --out-dir ./out --prefix test

# 带参考图的图像生成
python doubao_client.py --image --prompt "画成卡通风格" --reference ./photo.jpg --out-dir ./out --prefix cartoon
```

## API 状态

| 服务 | 状态 | 说明 |
|------|------|------|
| 图像生成 (Seedream 4.5) | ✅ 可用 | `doubao-seedream-4-5-251128` |
| 聊天补全 | ✅ 可用 | `doubao-seed-2-0-code-preview-260215` |
