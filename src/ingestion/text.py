"""纯文本类输入的摄取：txt / md / srt / vtt / json 等。"""
import re
from pathlib import Path


def _read(path: Path) -> str:
    # 先后尝试几种常见编码
    for enc in ("utf-8", "utf-8-sig", "gbk", "latin-1"):
        try:
            return path.read_text(encoding=enc)
        except (UnicodeDecodeError, LookupError):
            continue
    # 最后兜底：忽略错误
    return path.read_text(encoding="utf-8", errors="ignore")


_SRT_LINE = re.compile(r"^\d+$")
_VTT_TS = re.compile(r"\d{2}:\d{2}:\d{2}[,\d.]*\s*-->\s*\d{2}:\d{2}:\d{2}[,\d.]*")


def _strip_subtitle(text: str) -> str:
    """去掉 srt/vtt 的时间轴与序号，只保留台词。"""
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if _SRT_LINE.match(s):
            continue
        if _VTT_TS.search(s):
            continue
        if s.upper() == "WEBVTT":
            continue
        out.append(s)
    return "\n".join(out)


def extract_text(path: Path) -> str:
    text = _read(path)
    lower = path.suffix.lower()
    if lower in (".srt", ".vtt"):
        return _strip_subtitle(text)
    return text
