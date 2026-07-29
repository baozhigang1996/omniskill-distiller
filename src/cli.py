"""命令行入口：把流水线封装为 CLI。

用法：
  cangjie-distill distill <文件> [--title ..] [--author ..] [--no-confirm]
  cangjie-distill distill --url https://... [--title ..]
  cangjie-distill serve [--host 0.0.0.0] [--port 8000]
"""
import argparse
import asyncio
import sys
import time
from pathlib import Path

from src import config
from src.ingestion import extract as ingest_extract, detect_type
from src.pipeline.runner import run_distill
from src.pipeline import parsers


class ConsoleTask:
    """把蒸馏进度打印到终端的 Task 适配器（含交互式确认）。"""
    supports_confirm = True

    def __init__(self):
        self.result = None
        self.error = None
        self.status = "queued"

    def log(self, msg: str):
        print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

    def set_stage(self, stage: str):
        print(f"\n=== {stage} ===", flush=True)

    def set_progress(self, pct: int):
        pass

    def done(self, result: dict):
        self.status = "success"
        self.result = result
        print(f"\n完成：slug={result['slug']} skill 数={result['skill_count']}")
        print(f"产物目录：{result['output_dir']}")
        print(f"压缩包：{result['zip']}")

    def fail(self, err: str):
        self.status = "failed"
        self.error = str(err)
        print(f"\n失败：{err}", flush=True)

    async def request_confirm(self, items: list, gate: str = "stage1_5") -> list:
        if gate == "stage0":
            print("\n阶段 0 全书骨架板块（勾选重点覆盖的）：")
            for it in items:
                print(f"  [{it.get('id')}] ({it.get('level')}级)")
            ans = input("重点覆盖以上全部板块？(Y/n，选 n 则逐项确认): ").strip().lower()
            if ans != "n":
                return items
            chosen = []
            for it in items:
                a = input(f"  覆盖板块 [{it.get('id')}]? (y/N): ").strip().lower()
                if a == "y":
                    chosen.append(it)
            return chosen
        if gate == "preinstall":
            print("\n装包前安全确认（每个 skill 的审查结果）：")
            for it in items:
                flags = it.get("flags") or []
                print(f"  [{it.get('id')}] 风险 {it.get('risk')}")
                for f in flags:
                    print(f"      ⚠ {f}")
            ans = input("全部打包？(Y/n，选 n 则逐项确认是否纳入): ").strip().lower()
            if ans != "n":
                return items
            chosen = []
            for it in items:
                a = input(f"  纳入打包 [{it.get('id')}]（风险 {it.get('risk')}）? (y/N): ").strip().lower()
                if a == "y":
                    chosen.append(it)
            return chosen
        # 默认：阶段 1.5 入选确认
        print("\n阶段 1.5 候选名单（通过三重验证）：")
        for it in items:
            print(f"  [{it.get('id')}] {it.get('title')} "
                  f"({it.get('type')}) slug={it.get('slug')}")
        ans = input("全选进入阶段2？(Y/n，选 n 则逐项确认): ").strip().lower()
        if ans != "n":
            return items
        chosen = []
        for it in items:
            a = input(f"  包含 [{it.get('id')}] {it.get('title')}? (y/N): ").strip().lower()
            if a == "y":
                chosen.append(it)
        return chosen


def cmd_distill(args):
    if not args.url and not args.file:
        print("请提供 file 参数或 --url。", file=sys.stderr)
        sys.exit(2)
    if args.url:
        base_title = args.title or _host_from_url(args.url)
        meta = {
            "title": base_title,
            "author": args.author or "未知",
            "year": args.year or "",
            "content_type": args.content_type or "url",
            "slug": parsers.slugify(base_title),
        }
        run_args = dict(url=args.url, meta=meta, task=ConsoleTask(), lang=args.lang)
    else:
        src = Path(args.file)
        if not src.exists():
            print(f"文件不存在：{src}", file=sys.stderr)
            sys.exit(1)
        base_title = args.title or src.stem
        meta = {
            "title": base_title,
            "author": args.author or "未知",
            "year": args.year or "",
            "content_type": args.content_type or detect_type(src).value,
            "slug": parsers.slugify(base_title),
        }
        run_args = dict(input_path=str(src), meta=meta, task=ConsoleTask(), lang=args.lang)

    if args.no_confirm:
        config.AUTO_CONFIRM = True
    task = run_args["task"]
    try:
        asyncio.run(run_distill(**run_args))
    except KeyboardInterrupt:
        print("\n已中断。", file=sys.stderr)
        sys.exit(130)
    sys.exit(0 if task.status == "success" else 1)


def _host_from_url(url: str) -> str:
    from urllib.parse import urlparse
    return urlparse(url).netloc or url


def cmd_serve(args):
    import uvicorn
    print(f"启动 Web 服务：http://{args.host}:{args.port}")
    uvicorn.run("src.web.app:app", host=args.host, port=args.port)


def cmd_eval(args):
    """自动复核：读取 skill 目录里的 evals/evals.json（与 skill-creator 同 schema），
    用 OpenAI 兼容 LLM 模拟「带该 skill 的 agent」执行每个用例并打分，产出 eval_results.json。"""
    from src.eval import runner as eval_runner

    if args.base_url:
        config.OPENAI_BASE_URL = args.base_url
    if args.model:
        config.OPENAI_MODEL = args.model
    if args.api_key:
        config.OPENAI_API_KEY = args.api_key
    elif not config.OPENAI_API_KEY:
        config.OPENAI_API_KEY = "not-needed"

    skill_dir = Path(args.skill_dir)
    if not skill_dir.is_dir():
        print(f"目录不存在：{skill_dir}", file=sys.stderr)
        sys.exit(1)

    class _EvalTask:
        def log(self, msg: str):
            print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

    try:
        summary = asyncio.run(eval_runner.run_skill_eval(skill_dir, _EvalTask()))
    except Exception as e:  # noqa: BLE001
        print(f"评估失败：{e}", file=sys.stderr)
        sys.exit(1)
    print(f"\n通过率：{summary['pass_rate']:.0%}（{summary['passed']}/{summary['total']}）")
    print(f"结果：{skill_dir / 'eval_results.json'}")
    sys.exit(0 if summary["passed"] == summary["total"] else 1)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="cangjie-distill",
        description="多模态内容 → 可调用 AI Skills（基于 cangjie RIA-TV++）",
    )
    sub = p.add_subparsers(dest="cmd")

    d = sub.add_parser("distill", help="从文件或链接蒸馏 skill 包")
    d.add_argument("file", nargs="?", help="视频/音频/PDF/Word/文本/字幕路径（与 --url 二选一）")
    d.add_argument("--url", help="文章/文档页链接，自动抓取为 markdown 后蒸馏")
    d.add_argument("--title", help="标题（默认用文件名或域名）")
    d.add_argument("--author", help="作者 / UP主")
    d.add_argument("--year", help="年份")
    d.add_argument("--content-type", help="书籍/视频转写/播客/课程/访谈/长文")
    d.add_argument("--lang", default="auto", help="ASR 语言：auto/zh/en")
    d.add_argument("--no-confirm", action="store_true",
                   help="跳过阶段 1.5 人工确认（AUTO_CONFIRM=true）")

    s = sub.add_parser("serve", help="启动 Web 服务")
    s.add_argument("--host", default="0.0.0.0")
    s.add_argument("--port", type=int, default=8000)

    e = sub.add_parser("eval", help="自动复核 skill：跑 evals.json 用例并打分（对齐 skill-creator）")
    e.add_argument("skill_dir", help="含 SKILL.md 与 evals/evals.json（或 test-prompts.json）的 skill 目录")
    e.add_argument("--base-url", help="OpenAI 兼容 Base URL（默认用配置）")
    e.add_argument("--model", help="模型名（默认用配置）")
    e.add_argument("--api-key", help="API Key（本地后端可留空）")
    return p


def main():
    args = build_parser().parse_args()
    if args.cmd == "distill":
        cmd_distill(args)
    elif args.cmd == "serve":
        cmd_serve(args)
    elif args.cmd == "eval":
        cmd_eval(args)
    else:
        build_parser().print_help()


if __name__ == "__main__":
    main()
