"""PDF 摄取：用 PyMuPDF 提取文字。"""
from pathlib import Path


def extract_pdf(path: Path) -> str:
    try:
        import fitz  # PyMuPDF
    except ImportError as e:
        raise RuntimeError(
            "未安装 PyMuPDF，请运行: pip install pymupdf"
        ) from e

    doc = fitz.open(str(path))
    try:
        parts = []
        for page in doc:
            parts.append(page.get_text())
        return "\n".join(parts).strip()
    finally:
        doc.close()
