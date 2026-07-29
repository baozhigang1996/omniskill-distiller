"""RIA-TV++ 各阶段实现：每个阶段把 cangjie 的方法论文档 + 模板
作为 system prompt，把上下文（全书骨架 / 原文 / 候选）作为 user prompt，
交给 LLM 产出对应产物。严格对照 cangjie-skill-main 的 methodology/*。"""
import asyncio
from datetime import datetime

from src import config
from . import llm, prompts, parsers


# ---------- 方法论资产（惰性加载，避免 import 副作用） ----------
_OVERVIEW = None
_STAGE1_METH = None


def _overview() -> str:
    global _OVERVIEW
    if _OVERVIEW is None:
        _OVERVIEW = prompts.methodology("00-overview.md")
    return _OVERVIEW


def _stage1_meth() -> str:
    global _STAGE1_METH
    if _STAGE1_METH is None:
        _STAGE1_METH = prompts.methodology("02-stage1-parallel-extract.md")
    return _STAGE1_METH


# 阶段1 候选 id 按类型加前缀（对照 methodology/02-stage1-parallel-extract.md）
ID_PREFIX = {
    "framework": "f",
    "principle": "p",
    "case": "c",
    "counter-example": "ce",
    "glossary": "g",
}


# ---------- 工具 ----------
def chunk_text(text: str, size: int | None = None, overlap: int | None = None):
    size = size or config.CHUNK_CHARS
    overlap = overlap or config.CHUNK_OVERLAP
    if len(text) <= size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def candidates_to_md(etype: str, items: list[dict]) -> str:
    lines = [f"# 候选单元 · {etype}", ""]
    for it in items:
        lines.append(f"- id: {it.get('id', '')}")
        lines.append(f"  title: {it.get('title', '')}")
        lines.append(f"  type: {it.get('type', etype)}")
        lines.append(f"  source_chapter: {it.get('source_chapter', '')}")
        lines.append("  source_quote: |")
        for q in str(it.get("source_quote", "")).splitlines() or [""]:
            lines.append(f"    {q}")
        lines.append("  summary: |")
        for s in str(it.get("summary", "")).splitlines() or [""]:
            lines.append(f"    {s}")
        lines.append(f"  tags: {it.get('tags', [])}")
        lines.append("")
    return "\n".join(lines)


def pipeline_done_md(meta: dict) -> str:
    return (
        f"# 流水线状态 — {meta.get('title', '')}\n\n"
        f"- 状态: 全部完成 ✅\n"
        f"- 标题: {meta.get('title', '')}\n"
        f"- 作者: {meta.get('author', '')}\n"
        f"- 完成时间: {datetime.now().isoformat(timespec='seconds')}\n\n"
        "## 阶段清单\n"
        "- [x] 阶段0 整书理解 (BOOK_OVERVIEW.md)\n"
        "- [x] 阶段1 并行提取 (candidates/)\n"
        "- [x] 阶段1.5 三重验证 (verified.md)\n"
        "- [x] 阶段2 RIA++ 构造 (各 <slug>/SKILL.md)\n"
        "- [x] 阶段3 Zettelkasten 链接 (INDEX.md / GLOSSARY.md)\n"
        "- [x] 阶段0 整书理解 (BOOK_OVERVIEW.md) + 阶段0 骨架确认（不变量 #5）\n"
        "- [x] 阶段1 并行提取 (candidates/)\n"
        "- [x] 阶段1.5 三重验证 (verified.md) + 阶段1.5 入选确认\n"
        "- [x] 阶段2 RIA++ 构造 (各 <slug>/SKILL.md)\n"
        "- [x] 阶段3 Zettelkasten 链接 (INDEX.md / GLOSSARY.md)\n"
        "- [x] 阶段4 压力测试 (skills/<slug>/test-prompts.json → 对齐 evals.json)\n"
        "- [x] 阶段4.5 安全审查 (VETTING.md)\n"
        "- [x] 装包前安全确认（VETTING 红旗接入确认弹窗）\n"
        "- [x] 阶段5 交付 (DIGEST.md + 打包)\n"
    )


# ---------- 阶段 0：Adler 整书理解 ----------
async def stage0_adler(text: str, meta: dict, task) -> str:
    task.log("阶段0: Adler 分析阅读（结构/解释/批判/应用）…")
    system = (
        _overview()
        + "\n\n---\n\n"
        + prompts.methodology("01-stage0-adler.md")
        + "\n\n产物模板：\n"
        + prompts.template("BOOK_OVERVIEW.md.template")
    )
    user = (
        f"内容元信息:\n- 标题: {meta.get('title','')}\n- 作者: {meta.get('author','')}\n"
        f"- 年份: {meta.get('year','')}\n- 内容类型: {meta.get('content_type','')}\n\n"
        "请严格按模板填写（替换 {{...}} 占位符），产出 BOOK_OVERVIEW.md。"
        "下面是内容文本（可能很长，请抓主干与论证链）：\n\n"
        f"{text[:config.MAX_OVERVIEW_CHARS]}"
    )
    return await llm.chat(system, user, temperature=0.3, max_tokens=3500)


# ---------- 阶段 1：5 个提取器并行 ----------
async def _extract_one_type(etype: str, overview: str, text: str, task, focus: "list[str] | None" = None) -> list[dict]:
    system = (
        _stage1_meth()
        + "\n\n---\n\n"
        + prompts.extractor_prompt(etype)
    )
    chunks = chunk_text(text)
    # 5 个提取器并行，每个都把 overview 塞进 user，体量翻倍易超本地模型上下文。
    # 给 overview 设上限，仅作为全局上下文摘要传入（完整 overview 仍用于阶段2 构造）。
    overview_ctx = overview[: config.OVERVIEW_FOR_EXTRACT_CHARS]
    if len(overview) > config.OVERVIEW_FOR_EXTRACT_CHARS:
        overview_ctx += "\n…（overview 已截断，仅保留主干作为全局上下文）"
    async def run_chunk(ch, idx):
        focus_note = ""
        if focus:
            focus_note = (
                "\n\n用户已确认重点关注以下板块（阶段0 骨架确认），"
                "请优先从这些板块抽取候选单元：\n- " + "\n- ".join(focus) + "\n"
            )
        user = (
            f"全书骨架（全局上下文摘要）：\n{overview_ctx}\n\n"
            f"以下是第 {idx+1}/{len(chunks)} 块原文。请仅按你的职责提取候选单元，"
            "输出 YAML 列表，每条含 id/title/type/source_chapter/source_quote/summary/tags。"
            "宁多勿漏，不要做筛选。\n\n" + ch + focus_note
        )
        out = await llm.chat(system, user, temperature=0.4, max_tokens=2048)
        return parsers.extract_yaml_list(out)
    results = await asyncio.gather(*[run_chunk(ch, i) for i, ch in enumerate(chunks)])
    items: list[dict] = []
    for r in results:
        items.extend(r)
    # 去重（按标题）
    seen, uniq = set(), []
    for it in items:
        t = it.get("title", "")
        if t and t not in seen:
            seen.add(t)
            uniq.append(it)
    # 按类型重编号 id 前缀（f01/p01/c01/ce01/g01），落实方法论约定
    prefix = ID_PREFIX.get(etype, "x")
    for i, it in enumerate(uniq, 1):
        it["id"] = f"{prefix}{i:02d}"
        it.setdefault("type", etype)
    return uniq


async def stage1_extract(overview: str, text: str, task, focus: "list[str] | None" = None) -> dict:
    task.log("阶段1: 5 个提取器并行扫描（框架/原则/案例/反例/术语）…")
    coros = [_extract_one_type(et, overview, text, task, focus) for et in prompts.EXTRACTORS]
    res = await asyncio.gather(*coros)
    return dict(zip(prompts.EXTRACTORS.keys(), res))


# ---------- 阶段 1.5：三重验证 ----------
def _verified_md_from_data(passed: list[dict], rejected: list[dict]) -> str:
    """由结构化验证结果（而非自由文本）确定性合成人读版 verified.md，
    避免依赖 LLM 把评判理由写进散文，从而丢失可解析的机器结果。"""
    total = len(passed) + len(rejected)
    rate = (len(passed) / total * 100) if total else 0
    lines = [
        "# 三重验证筛选报告", "",
        f"**候选总数**: {total} | **通过数**: {len(passed)} | **通过率**: {rate:.0f}%", "",
        "## ✅ 通过的单元",
    ]
    if not passed:
        lines.append("（无）")
    for u in passed:
        lines.append(f"### {u.get('id','')} · {u.get('title','')} (`{u.get('slug','')}`)")
        lines.append(f"- 类型: {u.get('type','')}")
        lines.append(f"- 来源: {u.get('source_chapter','')}")
        lines.append(f"- 摘要: {u.get('summary','')}")
        if u.get("rationale"):
            lines.append(f"- 判定理由: {u.get('rationale')}")
        lines.append("")
    lines.append("## ❌ 淘汰的单元")
    if not rejected:
        lines.append("（无）")
    for u in rejected:
        lines.append(f"- {u.get('id','')} {u.get('title','')}: {u.get('reason','')}")
    return "\n".join(lines)


async def stage1_5_verify(candidates: dict, task) -> tuple[str, list[dict]]:
    task.log("阶段1.5: 三重验证筛选（V1跨域 / V2预测力 / V3独特性）…")
    system = (
        _overview()
        + "\n\n---\n\n"
        + prompts.methodology("03-stage1.5-triple-verify.md")
    )
    pool = ""
    for etype, items in candidates.items():
        pool += f"\n## {etype}（{len(items)} 条）\n"
        for it in items:
            pool += (
                f"- {it.get('title','')} [{it.get('type',etype)}] | "
                f"{it.get('source_chapter','')}: {str(it.get('summary',''))[:200]}\n"
            )
    # 只要「通过」数组：rejected 由代码从候选中剔除 passed 推导，避免撑爆上下文
    schema = (
        "只输出一个 ```json 代码块，里面是一个**数组**，元素是**通过三重验证、"
        "值得做成 skill 的方法论单元**。\n"
        "每个元素字段：id, title, type, slug(kebab-case，用英文或拼音), "
        "source_chapter, summary, rationale（V1跨域 / V2预测力 / V3独特性 逐条判定理由，人读）。\n"
        "**不要**输出被淘汰的单元——只要通过的；只要 JSON 数组，不要任何解释文字。\n"
    )
    user = (
        "候选池如下。请按三重验证筛选真正值得做成 skill 的方法论单元，"
        "给每个通过单元一个 slug（kebab-case）。\n"
        + schema + "\n\n" + pool
    )

    async def _call(u: str) -> "list | None":
        out = await llm.chat(system, u, temperature=0.2, max_tokens=3000)
        data = parsers.extract_json(out)
        if isinstance(data, dict):
            for v in data.values():
                if isinstance(v, list):
                    data = v
                    break
        return data if isinstance(data, list) else None

    passed = await _call(user)
    if passed is None:
        retry = (
            user + "\n\n（严格模式）只返回一个 ```json 数组，不要任何解释文字；"
            "元素字段为 id/title/type/slug/source_chapter/summary/rationale。"
        )
        passed = await _call(retry)
    passed = [u for u in (passed or []) if isinstance(u, dict)]
    for u in passed:
        if not u.get("slug"):
            u["slug"] = parsers.slugify(u.get("title", "skill"))

    # rejected 由候选中剔除 passed 推导（避免让模型输出冗长 rejected 撑爆上下文）
    passed_ids = {str(u.get("id", "")) for u in passed}
    rejected = []
    for etype, items in candidates.items():
        for it in items:
            if str(it.get("id", "")) not in passed_ids:
                rejected.append({
                    "id": it.get("id", ""),
                    "title": it.get("title", ""),
                    "reason": "未通过三重验证（V1跨域 / V2预测力 / V3独特性 之一不满足）",
                })

    md = _verified_md_from_data(passed, rejected)
    return md, passed



# ---------- 阶段 2：RIA++ 构造 skill ----------
async def stage2_build(unit: dict, overview: str, text: str, task) -> str:
    task.log(f"  阶段2: 构造 skill — {unit.get('title','')} ({unit.get('slug','')})")
    system = (
        _overview()
        + "\n\n---\n\n"
        + prompts.methodology("04-stage2-ria-plus.md")
        + "\n\nSKILL.md 模板：\n"
        + prompts.template("SKILL.md.template")
    )
    user = (
        f"单元: {unit.get('title','')} (slug={unit.get('slug','')}, type={unit.get('type','')})\n"
        f"来源章节: {unit.get('source_chapter','')}\n概要: {unit.get('summary','')}\n\n"
        f"全书骨架：\n{overview}\n\n"
        f"相关原文片段：\n{text[:config.MAX_SKILL_CHARS]}\n\n"
        "请严格按 SKILL.md 模板（含 frontmatter）产出完整 SKILL.md。"
        "A2 写初稿即可，related_skills 留空由阶段3回填。"
    )
    return await llm.chat(system, user, temperature=0.4, max_tokens=3000)


# ---------- 阶段 3：Zettelkasten 链接 ----------
async def stage3_index(skills_meta: list[dict], meta: dict, task) -> str:
    task.log("阶段3: Zettelkasten 链接，生成 INDEX.md 与引用图…")
    system = (
        prompts.methodology("05-stage3-zettelkasten.md")
        + "\n\nINDEX.md 模板：\n"
        + prompts.template("INDEX.md.template")
    )
    listing = "\n".join(f"- `{s['slug']}`: {s['description']}" for s in skills_meta)
    user = (
        f"本书 title={meta.get('title','')}, author={meta.get('author','')}。"
        "以下是各 skill 的 name + description 列表：\n" + listing
        + "\n请产出 INDEX.md（含 mermaid 引用图 + 推荐学习顺序）。"
    )
    return await llm.chat(system, user, temperature=0.3, max_tokens=3000)


async def stage3_glossary(text: str, overview: str, task) -> str:
    system = prompts.methodology("05-stage3-zettelkasten.md")
    user = (
        "请从全书文本中抽取共享术语词典（5–15 条），每条含 术语 / 作者定义 / 与常识差异。"
        "输出为一个 ```md 代码块，格式为 Markdown 表格。\n\n全书骨架：\n"
        f"{overview}\n\n原文片段：\n{text[:config.MAX_OVERVIEW_CHARS]}"
    )
    out = await llm.chat(system, user, temperature=0.3, max_tokens=2000)
    return parsers.extract_code_block(out, "md") or out


# ---------- 阶段 4：压力测试 ----------
async def stage4_test(skill: dict, sibling_summaries: list[str], task) -> dict:
    task.log(f"  阶段4: 生成 test-prompts.json — {skill['slug']}")
    system = (
        prompts.methodology("06-stage4-pressure-test.md")
        + "\n\ntest-prompts.json 模板（需对齐 Anthropic skill-creator 的 evals.json）：\n"
        + prompts.template("test-prompts.json.template")
    )
    user = (
        f"为 skill '{skill['slug']}' 生成 evals.json 格式的测试集。\n"
        f"该 skill 的 description：\n{skill['description']}\n\n"
        "同书其他 skill（用于跨 skill 混淆诱饵，至少 1 条 should_not_trigger 应指向其中之一）：\n"
        + "\n".join(sibling_summaries)
        + "\n请严格按模板输出合法 JSON（放在 ```json 代码块中），顶层为 "
        "{\"skill_name\": \"<slug>\", \"evals\": [ ... ]}。"
    )
    out = await llm.chat(system, user, temperature=0.2, max_tokens=2000)
    data = parsers.extract_json(out)
    # 规范化为 evals.json 兼容结构（兼容旧 test_cases 格式，并补齐字段）
    return parsers.normalize_evals(data, skill["slug"])


async def blind_test(skill: dict, sibling_summaries: list[str], test_cases: list[dict], task) -> dict:
    """可选：独立 sub-agent 盲测每条用例，统计通过率。"""
    task.log(f"  盲测: {skill['slug']} ({len(test_cases)} 条用例)")
    system = (
        "你是一个客观的评委。给定一组 skill 的 name+description，以及一个用户提问，"
        "请判断：在真实场景中，agent 是否会激活目标 skill。"
    )
    async def judge(case):
        sib = "\n".join(sibling_summaries)
        user = (
            f"目标 skill: {skill['slug']}\n描述: {skill['description']}\n\n"
            f"全部可选 skill：\n{sib}\n\n用户提问: {case.get('prompt','')}\n\n"
            "请只回答 JSON: {\"would_trigger\": true/false, \"reason\": \"...\", "
            "\"if_triggered_action\": \"...\"}"
        )
        out = await llm.chat(system, user, temperature=0.0, max_tokens=400)
        j = parsers.extract_json(out)
        expected = case.get("type")
        triggered = bool(j.get("would_trigger")) if isinstance(j, dict) else False
        if expected == "should_trigger":
            ok = triggered
        elif expected == "should_not_trigger":
            ok = not triggered
        else:  # edge_case
            ok = True  # 边界题不强制判错
        return {"id": case.get("id"), "expected": expected, "would_trigger": triggered,
                "ok": ok, "reason": j.get("reason", "") if isinstance(j, dict) else ""}
    results = await asyncio.gather(*[judge(c) for c in test_cases])
    passed = sum(1 for r in results if r["ok"])
    return {"passed": passed, "total": len(results), "rate": passed / max(len(results), 1),
            "details": list(results)}


# ---------- 阶段 5：交付 DIGEST ----------
async def stage5_deliver(overview: str, verified_md: str, skills_meta: list[dict],
                         glossary_md: str, task) -> str:
    task.log("阶段5: 生成 DIGEST.md 精华长文…")
    system = (
        prompts.methodology("07-stage5-deliver.md")
        + "\n\nDIGEST.md 模板：\n"
        + prompts.template("DIGEST.md.template")
    )
    listing = "\n".join(f"- `{s['slug']}`: {s['description']}" for s in skills_meta)
    user = (
        f"全书骨架：\n{overview}\n\n已验证精华（verified.md 节选）：\n{verified_md[:6000]}\n\n"
        f"各 skill 一句话描述：\n{listing}\n\n术语词典：\n{glossary_md[:3000]}\n\n"
        "请产出 DIGEST.md 精华长文（面向人类读者，按书的骨架组织，含陷阱与作者局限）。"
    )
    return await llm.chat(system, user, temperature=0.4, max_tokens=3000)
