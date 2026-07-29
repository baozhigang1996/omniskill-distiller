"""多模态摄取层：把任意输入统一转成纯文本。

cangjie-skill 原生只接受纯文本（PDF / 字幕 / 转写稿），本层补上
视频 / 音频 / Word / PDF / 纯文本 / **URL** 的统一入口，是 cangjie 流水线
缺失的那一环。
"""
from .router import detect_type, extract, ContentType
from .url import fetch_url_markdown

__all__ = ["detect_type", "extract", "ContentType", "fetch_url_markdown"]
