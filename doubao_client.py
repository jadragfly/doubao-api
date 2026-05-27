#!/usr/bin/env python3
"""
Doubao (Volcano Engine) API Client
支持聊天补全和图像生成两种模式
"""
from __future__ import annotations

import base64
import os
import sys
import time
import json
from pathlib import Path
from typing import Iterable, Optional

import requests

DEBUG = os.environ.get("DOUBAO_DEBUG", "0") == "1"

def _debug(msg: str) -> None:
    if DEBUG:
        print(f"[DEBUG] {msg}", file=sys.stderr)

SIZE_MAPPING = {
    "1:1": "1920x1920",
    "4:3": "1920x1440",
    "3:4": "1440x1920",
    "16:9": "2560x1440",
    "9:16": "1440x2560",
    "3:2": "1920x1280",
    "2:3": "1280x1920",
}

DEFAULT_AR = "1:1"
MOCK_DELAY_S = 0.2

DOUBAO_INGRESS_PREFIXES = ("https://ark.cn-beijing",)

class DoubaoError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message

def _mock_enabled() -> bool:
    return os.environ.get("DOUBAO_MOCK_EN", "").lower() == "true"

def _resolve_size(aspect_ratio: str | None) -> str:
    if not aspect_ratio:
        return SIZE_MAPPING[DEFAULT_AR]
    if aspect_ratio in SIZE_MAPPING:
        return SIZE_MAPPING[aspect_ratio]
    if "x" in aspect_ratio.lower():
        return aspect_ratio
    raise DoubaoError(
        "E_BAD_RATIO",
        f"Unknown aspect_ratio {aspect_ratio!r}. Use one of {sorted(SIZE_MAPPING)} or literal pixel string.",
    )

def _to_data_uri(path: str) -> str:
    p = Path(path)
    if not p.exists():
        raise DoubaoError("E_REF_NOT_FOUND", f"Reference image does not exist: {path}")
    suffix = p.suffix.lower().lstrip(".")
    mime_map = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp", "gif": "gif"}
    mime = mime_map.get(suffix, "png")
    encoded = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:image/{mime};base64,{encoded}"

def _normalize_images(refs: Iterable[str] | None) -> list[str]:
    if not refs:
        return []
    out = []
    for ref in refs:
        ref = str(ref)
        if ref.startswith(("http://", "https://", "data:")):
            out.append(ref)
        else:
            out.append(_to_data_uri(ref))
    if len(out) > 14:
        raise DoubaoError("E_TOO_MANY_REFS", f"Max 14 reference images, got {len(out)}.")
    return out

DEFAULT_CHAT_MODEL = "doubao-seed-2-0-code-preview-260215"

def _resolve_chat_model(api_base_url: str, model: str | None) -> str:
    if model:
        return model
    return DEFAULT_CHAT_MODEL

def _resolve_image_model(api_base_url: str) -> str:
    if any(api_base_url.startswith(p) for p in DOUBAO_INGRESS_PREFIXES):
        return "doubao-seedream-4-5-251128"
    return "seedream-4-5-251128"

def _download(url: str, out_path: Path) -> None:
    try:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        out_path.write_bytes(r.content)
    except Exception as exc:
        raise DoubaoError("E_DOWNLOAD", f"Failed to download {url}: {exc}") from exc

def _write_synthetic_mock(out_path: Path, width: int = 1024, height: int = 1024) -> None:
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (width, height), (0, 255, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = width // 2, height // 2
    body_r = min(width, height) // 4
    draw.ellipse(
        (cx - body_r, cy - body_r, cx + body_r, cy + body_r),
        fill=(255, 180, 80),
        outline=(60, 30, 0),
        width=4,
    )
    eye_r = body_r // 6
    for ox in (-body_r // 3, body_r // 3):
        draw.ellipse(
            (cx + ox - eye_r, cy - eye_r, cx + ox + eye_r, cy + eye_r),
            fill=(30, 30, 30),
        )
    img.save(out_path, format="PNG")

def chat_complete(
    prompt: str,
    model: str | None = None,
    system_prompt: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = 2048,
    api_key: str | None = None,
    api_url: str | None = None,
) -> str:
    """
    调用 Doubao Chat API 进行聊天补全

    Args:
        prompt: 用户输入的提示词
        model: 模型名称，默认 doubao-seed-2-0-code-preview-260215
        system_prompt: 系统提示词
        temperature: 采样温度
        max_tokens: 最大生令牌数
        api_key: 覆盖环境变量的 API Key
        api_url: 覆盖环境变量的 API URL

    Returns:
        AI 的回复内容（字符串）
    """
    _key = api_key or os.environ.get("DOUBAO_API_KEY", "").strip()
    _url = api_url or os.environ.get("DOUBAO_API_URL", "").strip()

    if not _key:
        raise DoubaoError("E_NO_KEY", "DOUBAO_API_KEY environment variable is not set.")
    if not _url:
        raise DoubaoError("E_NO_URL", "DOUBAO_API_URL environment variable is not set.")

    resolved_model = _resolve_chat_model(_url, model)
    endpoint = _url.rstrip("/") + "/chat/completions"

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    body = {
        "model": resolved_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {_key}",
    }

    _debug(f"[chat] POST {endpoint}  model={resolved_model}")

    try:
        resp = requests.post(endpoint, json=body, headers=headers, timeout=300)
    except requests.RequestException as exc:
        raise DoubaoError("E_NETWORK", f"Network call failed: {exc}") from exc

    if not resp.ok:
        raise DoubaoError(f"E_HTTP_{resp.status_code}", f"API returned {resp.status_code}: {resp.text[:500]}")

    payload = resp.json()
    _debug(f"[chat] response: {payload}")

    if "choices" not in payload or not payload["choices"]:
        raise DoubaoError("E_NO_DATA", f"API response has no choices: {payload}")

    return payload["choices"][0]["message"]["content"]

def generate_image(
    prompt: str,
    reference_image_paths: Iterable[str] | None = None,
    aspect_ratio: str = DEFAULT_AR,
    sequential: bool = False,
    out_dir: str | os.PathLike[str] = ".",
    out_prefix: str = "output",
    api_key: str | None = None,
    api_url: str | None = None,
) -> list[str]:
    """
    调用 Doubao Seedream API 进行图像生成

    Args:
        prompt: 图像描述词
        reference_image_paths: 参考图路径列表
        aspect_ratio: 宽高比
        sequential: 启用连续图像生成（返回多张）
        out_dir: 输出目录
        out_prefix: 输出文件前缀
        api_key: 覆盖环境变量的 API Key
        api_url: 覆盖环境变量的 API URL

    Returns:
        生成的图像文件路径列表

    Raises:
        DoubaoError: API调用失败时抛出异常
    """
    out_dir_p = Path(out_dir)
    out_dir_p.mkdir(parents=True, exist_ok=True)

    if _mock_enabled():
        _debug("[image] Mock mode enabled")
        time.sleep(MOCK_DELAY_S)
        count = 8 if sequential else 1
        out_paths = []
        for i in range(count):
            target = out_dir_p / f"{out_prefix}__{i}.png"
            _write_synthetic_mock(target)
            out_paths.append(str(target))
        return out_paths

    _key = api_key or os.environ.get("DOUBAO_API_KEY", "").strip()
    _url = api_url or os.environ.get("DOUBAO_API_URL", "").strip()

    if not _key:
        raise DoubaoError("E_NO_KEY", "DOUBAO_API_KEY environment variable is not set.")
    if not _url:
        raise DoubaoError("E_NO_URL", "DOUBAO_API_URL environment variable is not set.")

    resolved_model = _resolve_image_model(_url)
    
    # 修复：确保URL格式正确，图片生成API需要 /api/v3 前缀
    base_url = _url.rstrip("/")
    if "/api/v3" not in base_url:
        base_url = base_url + "/api/v3"
    endpoint = base_url + "/images/generations"

    body = {
        "model": resolved_model,
        "prompt": prompt,
        "size": _resolve_size(aspect_ratio),
        "sequential_image_generation": "auto" if sequential else "disabled",
        "watermark": False,
    }
    images = _normalize_images(reference_image_paths)
    if images:
        body["image"] = images

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {_key}",
    }

    _debug(f"[image] POST {endpoint}  refs={len(images)}  size={body['size']}  seq={body['sequential_image_generation']}")

    try:
        resp = requests.post(endpoint, json=body, headers=headers, timeout=300)
    except requests.RequestException as exc:
        raise DoubaoError("E_NETWORK", f"Network call failed: {exc}") from exc

    if not resp.ok:
        raise DoubaoError(f"E_HTTP_{resp.status_code}", f"API returned {resp.status_code}: {resp.text[:500]}")

    payload = resp.json()
    _debug(f"[image] response: {payload}")

    items = payload.get("data") or []
    if not items:
        raise DoubaoError("E_NO_DATA", f"API response has no data: {payload}")

    out_paths = []
    for i, item in enumerate(items):
        url = item.get("url")
        if not url:
            raise DoubaoError("E_NO_URL_ITEM", f"data[{i}] has no url: {item}")
        target = out_dir_p / f"{out_prefix}__{i}.png"
        _download(url, target)
        out_paths.append(str(target))

    return out_paths

def main():
    import argparse
    p = argparse.ArgumentParser(description="Doubao API Client - Chat and Image Generation")
    p.add_argument("--chat", action="store_true", help="使用聊天模式")
    p.add_argument("--image", action="store_true", help="使用图像生成模式")
    p.add_argument("--prompt", required=True, help="提示词")
    p.add_argument("--model", default=DEFAULT_CHAT_MODEL, help="模型名称")
    p.add_argument("--system", default=None, help="系统提示词")
    p.add_argument("--reference", action="append", default=[], help="参考图路径 (可重复)")
    p.add_argument("--aspect-ratio", default="1:1", choices=sorted(SIZE_MAPPING), help="宽高比")
    p.add_argument("--sequential", action="store_true", help="启用连续图像生成")
    p.add_argument("--out-dir", default=".", help="输出目录")
    p.add_argument("--prefix", default="output", help="输出文件前缀")
    args = p.parse_args()

    if args.chat:
        result = chat_complete(
            prompt=args.prompt,
            model=args.model,
            system_prompt=args.system,
        )
        print(result)
    elif args.image:
        paths = generate_image(
            prompt=args.prompt,
            reference_image_paths=args.reference,
            aspect_ratio=args.aspect_ratio,
            sequential=args.sequential,
            out_dir=args.out_dir,
            out_prefix=args.prefix,
        )
        for path in paths:
            print(path)
    else:
        print("请指定 --chat 或 --image 模式", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
