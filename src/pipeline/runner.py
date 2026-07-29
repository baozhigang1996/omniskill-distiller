"""蒸馏总编排：摄取 -> 阶段0..5 -> 写盘 -> 打包 zip。

`task` 为进度回调对象，需实现 log(msg) / set_stage(stage) /
set_progress(pct) / done(result)（web 层提供具体实现）。
"""
import json
import re
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

from src import config
from src.ingestion import extract as ingest_extract, detect_type, fetch_url_markdown
from . import stages, parsers, vet


def _slug_from_url(url: str) -> str:
    clean = re.sub(r"^https?://", "", url).strip("/")
    clean = re.sub(r"[^a-zA-Z0-9]+", "-", clean)
    return parsers.slugify(clean) or "web"


def _title_from_url(url: str) -> str:
    from urllib.parse import urlparse
    return urlparse(url).netloc or url


def _pkg_name(slug: str) -> str:
    """生成合法的 plugin.json 包名（npm/agent-skills 习惯：小写、连字符）。"""
    name = re.sub(r"[^a-z0-9-]", "-", (slug or "distill").lower())
    name = re.sub(r"-+", "-", name).strip("-")
    return f"cangjie-{name}" if name else "cangjie-distill"


def write_plugin_manifest(out_dir: Path, meta: dict, skills_meta: list[dict]):
    """写出根 plugin.json（agent-skills 标准清单），便于 `npx skills add` 安装。"""
    manifest = {
        "name": _pkg_name(meta.get("slug", "distill")),
        "version": "0.1.0",
        "description": (
            f"{meta.get('title', '未知')}（由 Cangjie Omni Distiller 基于 RIA-TV++ 蒸馏的 "
            f"AI Skills 包，含 {len(skills_meta)} 个 skill）"
        ),
    }
    (out_dir / "plugin.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )


async def run_distill(input_path: str | None = None, url: str | None = None,
                     meta: dict | None = None, task=None, lang: str | None = None):
    meta = meta or {}

    # ---------- 摄取（文件 或 URL 二选一） ----------
    if url:
        task.set_stage("ingest")
        task.log("摄取中：通过 Scrapling 抓取网页为 markdown…")
        text = fetch_url_markdown(url)
        task.log(f"摄取完成，获得网页文本约 {len(text)} 字。")
        meta.setdefault("content_type", "url")
        if not meta.get("title"):
            meta["title"] = _title_from_url(url)
        if not meta.get("slug"):
            meta["slug"] = _slug_from_url(url)
    else:
        src = Path(input_path)
        if not src.exists():
            raise FileNotFoundError(input_path)
        if not meta.get("content_type"):
            meta["content_type"] = detect_type(src).value
        task.set_stage("ingest")
        task.log("摄取中：识别文件类型并转写为纯文本（音视频需 ASR，可能较慢）…")
        text = ingest_extract(src, lang=lang)
        task.log(f"摄取完成，获得文本约 {len(text)} 字。")
        if not meta.get("slug"):
            meta["slug"] = parsers.slugify(meta.get("title", src.stem)) or "distill"

    if not meta.get("author"):
        meta["author"] = "未知"
    if not meta.get("year"):
        meta["year"] = str(datetime.now().year)

    out_dir: Path = config.OUTPUT_DIR / meta["slug"]
    out_dir.mkdir(parents=True, exist_ok=True)

    # 阶段 0
    task.set_stage("stage0")
    overview = await stages.stage0_adler(text, meta, task)
    (out_dir / "BOOK_OVERVIEW.md").write_text(overview, encoding="utf-8")
    task.log("阶段0 完成 → BOOK_OVERVIEW.md")

    # 阶段 0 人工确认（cangjie 不变量 #5：用户参与骨架确认）
    if getattr(task, "supports_confirm", False) and not config.AUTO_CONFIRM:
        headings = parsers.extract_headings(overview, max_level=2)
        stage0_items = [
            {"id": h["text"], "title": h["text"], "type": "section", "level": h["level"]}
            for h in headings
        ]
        if stage0_items:
            task.log("⏸ 阶段0 完成，等待人工确认全书骨架…")
            chosen = await task.request_confirm(stage0_items, gate="stage0")
            chosen_ids = {c.get("id") for c in chosen}
            meta["stage0_focus"] = [h["text"] for h in headings if h["text"] in chosen_ids]
            task.log(f"阶段0 确认：重点覆盖 {len(meta['stage0_focus'])} 个板块")
        else:
            task.log("阶段0：未解析出可确认的板块标题，跳过确认。")

    # 阶段 1
    task.set_stage("stage1")
    candidates = await stages.stage1_extract(overview, text, task, focus=meta.get("stage0_focus"))
    cand_dir = out_dir / "candidates"
    cand_dir.mkdir(exist_ok=True)
    for etype, items in candidates.items():
        (cand_dir / f"{etype}.md").write_text(
            stages.candidates_to_md(etype, items), encoding="utf-8"
        )
    total_cand = sum(len(v) for v in candidates.values())
    task.log(f"阶段1 完成 → 候选单元 {total_cand} 条（candidates/）")

    # 阶段 1.5
    task.set_stage("stage1.5")
    verified_md, units = await stages.stage1_5_verify(candidates, task)
    (out_dir / "verified.md").write_text(verified_md, encoding="utf-8")
    task.log(f"阶段1.5 完成 → 通过三重验证 {len(units)} 个单元")

    # 阶段 1.5 人工确认（Web/CLI 可暂停勾选）
    confirm_items = [
        {"id": u.get("id"), "title": u.get("title"), "type": u.get("type"), "slug": u.get("slug")}
        for u in units
    ]
    if getattr(task, "supports_confirm", False) and not config.AUTO_CONFIRM:
        task.log("⏸ 阶段1.5 完成，等待人工确认入选名单…")
        chosen = await task.request_confirm(confirm_items, gate="stage1_5")
        chosen_ids = {c.get("id") for c in chosen}
        units = [u for u in units if u.get("id") in chosen_ids]
        task.log(f"人工确认后保留 {len(units)} 个单元")
        if not units:
            task.log("⚠️ 未选择任何单元，阶段2+ 将产出空包。")
    elif not config.AUTO_CONFIRM:
        task.log("⏸ AUTO_CONFIRM=false：当前运行环境不支持交互确认，按全选继续。")

    # 阶段 2
    task.set_stage("stage2")
    skills_meta = []
    units = units[: config.MAX_SKILLS]
    for unit in units:
        slug = unit.get("slug") or parsers.slugify(unit.get("title", "skill"))
        unit["slug"] = slug
        skill_md = await stages.stage2_build(unit, overview, text, task)
        sdir = out_dir / "skills" / slug
        sdir.mkdir(parents=True, exist_ok=True)
        # 补全规范 frontmatter（drawio-skill 启示：补全 version/license，
        # URL 模式补 homepage），比改 LLM 提示更可靠
        fm_updates = {"version": "0.1.0", "license": "MIT"}
        if url:
            fm_updates["homepage"] = url
        skill_md = parsers.inject_frontmatter(skill_md, fm_updates)
        (sdir / "SKILL.md").write_text(skill_md, encoding="utf-8")
        fm = parsers.parse_frontmatter(skill_md)
        skills_meta.append({
            "slug": slug,
            "title": unit.get("title", slug),
            "description": fm.get("description", ""),
        })
    task.log(f"阶段2 完成 → 构建 {len(skills_meta)} 个 skill")

    # 阶段 3
    task.set_stage("stage3")
    index_md = await stages.stage3_index(skills_meta, meta, task)
    glossary_md = await stages.stage3_glossary(text, overview, task)
    (out_dir / "INDEX.md").write_text(index_md, encoding="utf-8")
    (out_dir / "GLOSSARY.md").write_text(glossary_md, encoding="utf-8")
    task.log("阶段3 完成 → INDEX.md / GLOSSARY.md")

    # 阶段 4
    task.set_stage("stage4")
    sibling = [f"{s['slug']}: {s['description']}" for s in skills_meta]
    for s in skills_meta:
        test = await stages.stage4_test(s, sibling, task)
        sdir = out_dir / "skills" / s["slug"]
        sdir.mkdir(parents=True, exist_ok=True)
        (sdir / "test-prompts.json").write_text(
            json.dumps(test, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        # 同时写出严格对齐 skill-creator 的 evals.json（其 eval 工具链直接读取）
        (sdir / "evals").mkdir(parents=True, exist_ok=True)
        (sdir / "evals" / "evals.json").write_text(
            json.dumps(parsers.evals_canonical(test), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        if config.BLIND_TEST and test.get("evals"):
            bt = await stages.blind_test(
                s, sibling, test["evals"], task
            )
            (sdir / "test-results.md").write_text(
                f"# 盲测结果 — {s['slug']}\n\n"
                f"- 通过率: {bt['rate']:.0%} ({bt['passed']}/{bt['total']})\n\n"
                + "\n".join(f"- {d['id']}: {'✅' if d['ok'] else '❌'} "
                           f"(预期 {d['expected']}, 实际触发 {d['would_trigger']}) {d['reason']}"
                           for d in bt["details"]),
                encoding="utf-8",
            )
    task.log("阶段4 完成 → 各 skill 的 test-prompts.json（已对齐 evals.json）")

    # 阶段 4.5：蒸馏产物安全审查（LobsterAI skill-vetter 启发）
    vet_results: dict[str, dict] = {}
    if config.VET_ENABLED:
        task.set_stage("vet")
        for s in skills_meta:
            sdir = out_dir / "skills" / s["slug"]
            md_text = (sdir / "SKILL.md").read_text(encoding="utf-8")
            vet_results[s["slug"]] = vet.vet_skill(md_text, sdir)
        (out_dir / "VETTING.md").write_text(
            vet.vet_report_md(vet_results), encoding="utf-8"
        )
        flagged = [k for k, v in vet_results.items() if not v["safe_to_install"]]
        task.log(f"安全审查完成 → VETTING.md（{len(flagged)}/{len(vet_results)} 个 skill 命中红旗）")
    else:
        task.log("安全审查已跳过（VET_ENABLED=false）")

    # 装包前人工确认：把安全审查红旗接进确认弹窗（cangjie 不变量 #5：安装前用户参与）
    if getattr(task, "supports_confirm", False) and not config.AUTO_CONFIRM and vet_results:
        vet_items = []
        for slug, r in vet_results.items():
            flags = [f"[{f['severity']}] {f['rule']}: {f['hint']}" for f in r["findings"]]
            vet_items.append({
                "id": slug, "title": f"{slug} — 风险 {r['risk']}", "type": "vet",
                "risk": r["risk"], "flags": flags, "safe": r["safe_to_install"],
            })
        task.log("⏸ 装包前：等待人工确认（含安全审查红旗）…")
        chosen = await task.request_confirm(vet_items, gate="preinstall")
        chosen_slugs = {c.get("id") for c in chosen}
        all_slugs = {s["slug"] for s in skills_meta}
        if chosen_slugs != all_slugs:
            excluded = [s for s in skills_meta if s["slug"] not in chosen_slugs]
            for s in excluded:
                sdir = out_dir / "skills" / s["slug"]
                if sdir.is_dir():
                    shutil.rmtree(sdir)
                task.log(f"  已排除 skill：{s['slug']}")
            skills_meta = [s for s in skills_meta if s["slug"] in chosen_slugs]
            # 重建依赖 skills_meta 的 INDEX.md（GLOSSARY 不依赖 skills_meta，保持不变）
            index_md = await stages.stage3_index(skills_meta, meta, task)
            (out_dir / "INDEX.md").write_text(index_md, encoding="utf-8")
            task.log("因排除部分 skill，已重建 INDEX.md")

    # 生成 plugin.json（agent-skills 标准清单，便于 npx skills add 安装）
    write_plugin_manifest(out_dir, meta, skills_meta)

    # 阶段 5
    task.set_stage("stage5")
    digest = await stages.stage5_deliver(overview, verified_md, skills_meta, glossary_md, task)
    (out_dir / "DIGEST.md").write_text(digest, encoding="utf-8")
    (out_dir / "PIPELINE_STATE.md").write_text(
        stages.pipeline_done_md(meta), encoding="utf-8"
    )
    task.log("阶段5 完成 → DIGEST.md / PIPELINE_STATE.md")

    # 打包
    zip_path = out_dir.with_suffix(".zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(out_dir.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(out_dir))
    task.log(f"已打包 skill 包：{zip_path.name}")

    final_slugs = {s["slug"] for s in skills_meta}
    task.done({
        "slug": meta["slug"],
        "skill_count": len(skills_meta),
        "output_dir": str(out_dir),
        "zip": str(zip_path),
        "vet": {
            "all_clean": all(v["safe_to_install"] for k, v in vet_results.items()
                             if k in final_slugs) if vet_results else True,
            "flagged": [k for k, v in vet_results.items()
                        if (not v["safe_to_install"]) and k in final_slugs],
        },
    })
    return task.result
