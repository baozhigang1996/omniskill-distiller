"""加载 cangjie_core 内的提示词与模板（对原仓库的忠实复用）。"""
from src import config


def asset(rel: str) -> str:
    p = config.CANGJIE_CORE / rel
    return p.read_text(encoding="utf-8")


# 5 个并行提取器 -> 对应文件
EXTRACTORS = {
    "framework": "extractors/framework-extractor.md",
    "principle": "extractors/principle-extractor.md",
    "case": "extractors/case-extractor.md",
    "counter-example": "extractors/counter-example-extractor.md",
    "glossary": "extractors/glossary-extractor.md",
}


def extractor_prompt(etype: str) -> str:
    return asset(EXTRACTORS[etype])


def methodology(stage_file: str) -> str:
    return asset(f"methodology/{stage_file}")


def template(tpl_file: str) -> str:
    return asset(f"templates/{tpl_file}")
