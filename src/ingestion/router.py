"""摄取路由：按扩展名识别内容类型并分派到对应提取器。"""
import enum
from pathlib import Path

from . import text as text_mod
from . import pdf as pdf_mod
from . import docx as docx_mod
from . import av as av_mod
from src import config


class ContentType(str, enum.Enum):
    TEXT = "text"
    PDF = "pdf"
    DOCX = "docx"
    AUDIO = "audio"
    VIDEO = "video"
    UNKNOWN = "unknown"


_TEXT_EXT = {".txt", ".text", ".md", ".markdown", ".srt", ".vtt",
             ".json", ".csv", ".log"}
_PDF_EXT = {".pdf"}
_DOCX_EXT = {".docx", ".doc"}
_AUDIO_EXT = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".opus"}
_VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv"}


def detect_type(path: Path) -> ContentType:
    ext = path.suffix.lower()
    if ext in _TEXT_EXT:
        return ContentType.TEXT
    if ext in _PDF_EXT:
        return ContentType.PDF
    if ext in _DOCX_EXT:
        return ContentType.DOCX
    if ext in _AUDIO_EXT:
        return ContentType.AUDIO
    if ext in _VIDEO_EXT:
        return ContentType.VIDEO
    return ContentType.UNKNOWN


def extract(path: Path, lang: str | None = None) -> str:
    """统一入口：返回纯文本。音视频可能耗时较长（ASR）。"""
    ctype = detect_type(path)
    lang = lang or config.WHISPER_LANG
    if ctype == ContentType.TEXT:
        return text_mod.extract_text(path)
    if ctype == ContentType.PDF:
        return pdf_mod.extract_pdf(path)
    if ctype == ContentType.DOCX:
        return docx_mod.extract_docx(path)
    if ctype == ContentType.AUDIO:
        return av_mod.transcribe_media(path, is_video=False, lang=lang)
    if ctype == ContentType.VIDEO:
        return av_mod.transcribe_media(path, is_video=True, lang=lang)
    raise RuntimeError(
        f"不支持的文件类型: {path.suffix}（支持 PDF/Word/文本/字幕/音频/视频）"
    )
