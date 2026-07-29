"""摄取层冒烟测试：不依赖 LLM / ffmpeg / whisper，覆盖纯文本与路由。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.ingestion import detect_type, extract, ContentType  # noqa: E402
from src.ingestion import text as text_mod  # noqa: E402


def test_detect_type():
    assert detect_type(Path("a.pdf")) == ContentType.PDF
    assert detect_type(Path("a.docx")) == ContentType.DOCX
    assert detect_type(Path("a.mp4")) == ContentType.VIDEO
    assert detect_type(Path("a.mp3")) == ContentType.AUDIO
    assert detect_type(Path("a.txt")) == ContentType.TEXT
    assert detect_type(Path("a.srt")) == ContentType.TEXT
    assert detect_type(Path("a.unknown")) == ContentType.UNKNOWN


def test_text_strip_srt(tmp_path):
    p = tmp_path / "sub.srt"
    p.write_text(
        "1\n00:00:01,000 --> 00:00:03,000\n你好世界\n\n"
        "2\n00:00:04,000 --> 00:00:06,000\n第二句\n",
        encoding="utf-8",
    )
    out = text_mod.extract_text(p)
    assert "你好世界" in out and "第二句" in out
    assert "-->" not in out and not out.strip().startswith("1")


def test_text_plain(tmp_path):
    p = tmp_path / "note.md"
    p.write_text("# 标题\n正文内容", encoding="utf-8")
    assert extract(p) == "# 标题\n正文内容"


def test_pdf_extract(tmp_path):
    try:
        import fitz  # noqa
    except ImportError:
        pytest.skip("未安装 pymupdf")
    p = tmp_path / "doc.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Hello PDF")
    doc.save(str(p))
    doc.close()
    assert "Hello PDF" in extract(p)


def test_docx_extract(tmp_path):
    try:
        from docx import Document  # noqa
    except ImportError:
        pytest.skip("未安装 python-docx")
    p = tmp_path / "doc.docx"
    d = Document()
    d.add_paragraph("段落一")
    d.save(str(p))
    assert "段落一" in extract(p)
