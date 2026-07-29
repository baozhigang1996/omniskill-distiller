"""LLM 输出的鲁棒解析：代码块 / YAML / JSON / frontmatter。"""
import json
import re
import unicodedata

import yaml

_FENCE = re.compile(r"```(\w*)\n(.*?)```", re.DOTALL)


def extract_code_block(text: str, lang: str | None = None) -> str | None:
    """提取第一个 ```lang 代码块；lang 为 None 时取第一个任意代码块。"""
    blocks = _FENCE.findall(text)
    if not blocks:
        return None
    if lang:
        for lg, body in blocks:
            if lg.lower() == lang.lower():
                return body.strip()
        return None
    return blocks[0][1].strip()


def _strip_fences(text: str) -> str:
    b = extract_code_block(text)
    return b if b is not None else text.strip()


def extract_yaml_list(text: str) -> list[dict]:
    """从文本中提取 YAML 列表（优先取 ```yaml 块）。"""
    bodies = []
    b = extract_code_block(text, "yaml")
    if b:
        bodies.append(b)
    bodies.append(_strip_fences(text))
    for body in bodies:
        try:
            data = yaml.safe_load(body)
        except yaml.YAMLError:
            continue
        if isinstance(data, list):
            return [d for d in data if isinstance(d, dict)]
        if isinstance(data, dict):
            # 可能是 {"items": [...]} 之类
            for v in data.values():
                if isinstance(v, list):
                    return [d for d in v if isinstance(d, dict)]
    return []


def _load_json_repair(s: str) -> "dict | list | None":
    """标准解析失败时，逐步截断尾部字符修复被 max_tokens 截断的 JSON。"""
    s = s.strip()
    if not s:
        return None
    try:
        return json.loads(s)
    except (json.JSONDecodeError, ValueError):
        pass
    # 从末尾逐步缩短，尝试找到一个能合法解析的前缀（救回被截断的数组/对象）
    for end in range(len(s), max(len(s) - 600, 1), -1):
        try:
            return json.loads(s[:end])
        except (json.JSONDecodeError, ValueError):
            continue
    return None


def extract_json(text: str) -> dict | list | None:
    b = extract_code_block(text, "json")
    candidates = [b] if b else []
    candidates.append(_strip_fences(text))
    # 再尝试抓第一个 { 或 [ 起的子串
    m = re.search(r"(\{.*\}|\[.*\])", text, re.DOTALL)
    if m:
        candidates.append(m.group(1))
    for c in candidates:
        if not c:
            continue
        val = _load_json_repair(c)
        if val is not None:
            return val
    return None


def parse_frontmatter(md: str) -> dict:
    """解析 SKILL.md 的 YAML frontmatter（--- 之间）。"""
    if not md.startswith("---"):
        return {}
    end = md.find("\n---", 3)
    if end == -1:
        return {}
    fm_text = md[3:end].strip()
    try:
        data = yaml.safe_load(fm_text)
        return data if isinstance(data, dict) else {}
    except yaml.YAMLError:
        return {}


def inject_frontmatter(md: str, updates: dict) -> str:
    """合并/覆盖 SKILL.md 的 frontmatter 并写回，返回完整文本。

    - 已有 frontmatter：解析为 dict，用 updates 覆盖/补全后重新序列化，正文原样保留。
    - 无 frontmatter：在文首前置一个。
    用于产物写盘后补全规范字段（version/license/homepage 等），比改 LLM 提示更可靠。
    """
    if md.startswith("---"):
        end = md.find("\n---", 3)
        if end != -1:
            fm_text = md[3:end].strip()
            try:
                data = yaml.safe_load(fm_text) or {}
            except yaml.YAMLError:
                data = {}
            data.update(updates)
            new_fm = yaml.safe_dump(data, allow_unicode=True, sort_keys=False).strip()
            return f"---\n{new_fm}\n---\n{md[end + 4:]}"
    # 无 frontmatter：前置
    new_fm = yaml.safe_dump(updates, allow_unicode=True, sort_keys=False).strip()
    return f"---\n{new_fm}\n---\n\n{md}"


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = s.lower()
    s = re.sub(r"[\s]+", "-", s)
    s = re.sub(r"[^a-z0-9\-]", "", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "skill"


def extract_headings(md: str, max_level: int = 2) -> list[dict]:
    """提取 Markdown 标题，返回 [{level, text, line}]。

    供阶段 0 骨架确认弹窗使用：把全书骨架的主要板块列给用户勾选重点。
    """
    out = []
    for i, line in enumerate(md.splitlines(), 1):
        m = re.match(r"^(#{1,6})\s+(.*\S)\s*$", line)
        if m and len(m.group(1)) <= max_level:
            out.append({"level": len(m.group(1)), "text": m.group(2).strip(), "line": i})
    return out


def normalize_evals(data: "dict | None", slug: str) -> dict:
    """把阶段4 LLM 产出规范为 evals.json 兼容结构。

    对齐 Anthropic skill-creator 的 `evals/evals.json`（references/schemas.md），
    使其可被 skill-creator 的 eval 工具链直接读取做自动复核。

    兼容两种输入：新格式 {skill_name, evals:[...]} 或 旧格式 {skill, test_cases:[...]}。
    输出结构：{skill_name, evals:[{id(int), type, prompt, expected_output,
    expected_behavior, files, expectations, notes}], minimum_pass_rate, notes}
    其中 skill-creator 严格需要的字段为 id/prompt/expected_output/files/expectations，
    type/expected_behavior/notes 为兼容元数据（skill-creator 会忽略未知字段）。
    """
    if not isinstance(data, dict):
        data = {}
    raw = data.get("evals") if isinstance(data.get("evals"), list) else data.get("test_cases") or []
    out = []
    for i, e in enumerate(raw, 1):
        if not isinstance(e, dict):
            continue
        exp_out = e.get("expected_output") or e.get("expected_behavior") or ""
        if isinstance(exp_out, list):
            exp_out = " ".join(str(x) for x in exp_out)
        expectations = e.get("expectations")
        if not isinstance(expectations, list):
            notes = e.get("notes")
            expectations = [notes] if notes else []
        expectations = [str(x) for x in expectations if str(x).strip()]
        raw_id = e.get("id", i)
        try:
            raw_id = int(raw_id)
        except (TypeError, ValueError):
            raw_id = i  # 旧格式字符串 id（如 should-trigger-01）回退为序号
        out.append({
            "id": raw_id,
            "type": str(e.get("type", "")),
            "prompt": str(e.get("prompt", "")),
            "expected_output": str(exp_out),
            "expected_behavior": str(e.get("expected_behavior", exp_out)),
            "files": e.get("files") if isinstance(e.get("files"), list) else [],
            "expectations": expectations,
            "notes": str(e.get("notes", "")),
        })
    return {
        "skill_name": slug,
        "evals": out,
        "minimum_pass_rate": data.get("minimum_pass_rate", 0.8),
        "notes": data.get("notes", ""),
    }


def evals_canonical(norm: dict) -> dict:
    """从规范结构取出 skill-creator 严格需要的子集，写入 evals/evals.json。"""
    return {
        "skill_name": norm.get("skill_name", ""),
        "evals": [
            {
                "id": e.get("id"),
                "prompt": e.get("prompt", ""),
                "expected_output": e.get("expected_output", ""),
                "files": e.get("files", []) or [],
                "expectations": e.get("expectations", []) or [],
            }
            for e in norm.get("evals", [])
        ],
    }
