"""FastAPI 应用：上传、后台蒸馏、SSE 进度、结果浏览与下载。"""
import asyncio
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from src import config
from src.web import tasks as taskmod
from src.pipeline.runner import run_distill
from src.pipeline import parsers

app = FastAPI(title="Cangjie Omni Distiller")
BASE = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")


# ---------- 前端首页 ----------
@app.get("/")
async def index():
    return FileResponse(str(BASE / "static" / "index.html"))


# ---------- 提交蒸馏任务 ----------
@app.post("/api/distill")
async def distill(
    file: UploadFile = File(None),
    url: str = Form(""),
    title: str = Form(""),
    author: str = Form(""),
    year: str = Form(""),
    content_type: str = Form(""),
    lang: str = Form("auto"),
    base_url: str = Form(""),
    model: str = Form(""),
    api_key: str = Form(""),
    auto_confirm: str = Form("true"),
):
    # 运行期覆盖（本地后端 / 自定义模型）
    if base_url or model or api_key:
        if base_url:
            config.OPENAI_BASE_URL = base_url
        if model:
            config.OPENAI_MODEL = model
        if api_key:
            config.OPENAI_API_KEY = api_key
        if not config.OPENAI_API_KEY:
            config.OPENAI_API_KEY = "not-needed"
        import src.pipeline.llm as _llm  # 重置单例客户端
        _llm._client = None
    # OpenAI 官方服务仍需 Key；本地后端(Ollama/LM Studio)可留空
    if not config.OPENAI_API_KEY and "api.openai.com" in config.OPENAI_BASE_URL:
        raise HTTPException(
            status_code=400,
            detail="使用 OpenAI 官方服务需配置 OPENAI_API_KEY；本地后端(Ollama/LM Studio)可留空。",
        )
    config.AUTO_CONFIRM = (auto_confirm != "false")

    task = taskmod.store.create({})
    use_url = bool(url) and not (file and file.filename)

    if use_url:
        # URL 模式：直接抓取，无需落盘上传文件
        base_title = title or _host_from_url(url)
        slug = f"{parsers.slugify(base_title)}-{task.id}"
        meta = {
            "title": base_title,
            "author": author or "未知",
            "year": year or "",
            "content_type": content_type or "url",
            "slug": slug,
        }
        task.meta = meta

        async def _run():
            task.status = "running"
            try:
                await run_distill(url=url, meta=meta, task=task, lang=lang or None)
            except Exception as e:  # noqa: BLE001
                task.fail(str(e))
    else:
        # 文件模式
        if not file or not file.filename:
            raise HTTPException(status_code=400, detail="请提供文件，或粘贴一个 URL。")
        raw_name = file.filename
        ext = Path(raw_name).suffix
        upload_path = config.UPLOAD_DIR / f"{task.id}{ext}"
        data = await file.read()
        upload_path.write_bytes(data)

        base_title = title or Path(raw_name).stem
        slug = f"{parsers.slugify(base_title)}-{task.id}"
        meta = {
            "title": base_title,
            "author": author or "未知",
            "year": year or "",
            "content_type": content_type or "",
            "slug": slug,
        }
        task.meta = meta

        async def _run():
            task.status = "running"
            try:
                await run_distill(str(upload_path), meta, task, lang=lang or None)
            except Exception as e:  # noqa: BLE001
                task.fail(str(e))

    asyncio.create_task(_run())
    return {"task_id": task.id}


def _host_from_url(url: str) -> str:
    from urllib.parse import urlparse
    return urlparse(url).netloc or url


# ---------- 任务快照 ----------
@app.get("/api/tasks/{tid}")
async def task_snapshot(tid: str):
    t = taskmod.store.get(tid)
    if not t:
        raise HTTPException(404, "任务不存在")
    return t.snapshot()


# ---------- SSE 进度流 ----------
@app.get("/api/tasks/{tid}/stream")
async def task_stream(tid: str):
    t = taskmod.store.get(tid)
    if not t:
        raise HTTPException(404, "任务不存在")

    async def gen():
        q = t.subscribe()
        # 先补发历史日志
        yield _sse({"type": "stage", "stage": t.stage})
        yield _sse({"type": "progress", "progress": t.progress})
        for log in t.logs:
            yield _sse({"type": "log", "t": log["t"], "msg": log["msg"]})
        if t.status in ("success", "failed"):
            if t.status == "success":
                yield _sse({"type": "done", "result": t.result})
            else:
                yield _sse({"type": "error", "error": t.error})
            return
        while True:
            event = await q.get()
            yield _sse(event)
            if event["type"] in ("done", "error"):
                break

    return StreamingResponse(gen(), media_type="text/event-stream")


def _sse(event: dict) -> str:
    import json
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


# ---------- 结果目录树 ----------
@app.get("/api/tasks/{tid}/tree")
async def task_tree(tid: str):
    t = taskmod.store.get(tid)
    if not t or not t.result:
        raise HTTPException(404, "结果尚未就绪")
    slug = t.result["slug"]
    root = config.OUTPUT_DIR / slug
    if not root.exists():
        raise HTTPException(404, "输出目录不存在")
    nodes = []
    for f in sorted(root.rglob("*")):
        if f.is_file():
            rel = f.relative_to(root).as_posix()
            nodes.append({
                "path": rel,
                "name": f.name,
                "size": f.stat().st_size,
                "is_dir": False,
            })
    return {"slug": slug, "files": nodes, "zip": f"{slug}.zip"}


# ---------- 查看单个文件内容 ----------
@app.get("/api/files/{tid}/{path:path}")
async def view_file(tid: str, path: str):
    t = taskmod.store.get(tid)
    if not t or not t.result:
        raise HTTPException(404, "任务不存在")
    root = (config.OUTPUT_DIR / t.result["slug"]).resolve()
    target = (root / path).resolve()
    if not str(target).startswith(str(root)) or not target.is_file():
        raise HTTPException(404, "文件不存在")
    return FileResponse(str(target))


# ---------- 下载打包 zip ----------
@app.get("/api/tasks/{tid}/download")
async def download_zip(tid: str):
    t = taskmod.store.get(tid)
    if not t or not t.result:
        raise HTTPException(404, "任务不存在")
    zip_path = (config.OUTPUT_DIR / t.result["slug"]).with_suffix(".zip")
    if not zip_path.exists():
        raise HTTPException(404, "压缩包尚未生成")
    return FileResponse(
        str(zip_path),
        filename=f"{t.result['slug']}.zip",
        media_type="application/zip",
    )


# ---------- 后端预设（供 UI 选择） ----------
@app.get("/api/providers")
async def providers():
    return {"providers": config.PROVIDERS}


# ---------- 阶段 1.5 人工确认提交 ----------
@app.post("/api/tasks/{tid}/confirm")
async def confirm_selection(tid: str, payload: dict):
    t = taskmod.store.get(tid)
    if not t:
        raise HTTPException(404, "任务不存在")
    if not getattr(t, "supports_confirm", False):
        raise HTTPException(400, "该任务不支持交互确认")
    selected = payload.get("selected", []) if isinstance(payload, dict) else []
    t.confirm(selected)
    return {"ok": True}
