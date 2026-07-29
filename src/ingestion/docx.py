"""Word 摄取：用 python-docx 提取段落与表格文字。"""
from pathlib import Path


def extract_docx(path: Path) -> str:
    if path.suffix.lower() == ".doc":
        raise RuntimeError(
            "暂不支持旧版 .doc 格式，请用 Word 另存为 .docx 后重试。"
        )
    try:
        from docx import Document
    except ImportError as e:
        raise RuntimeError(
            "未安装 python-docx，请运行: pip install python-docx"
        ) from e

    doc = Document(str(path))
    parts = [p.text for p in doc.paragraphs if p.text and p.text.strip()]

    # 抽取表格内容
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    return "\n".join(parts).strip()
