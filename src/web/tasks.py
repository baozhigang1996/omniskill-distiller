"""内存任务存储：管理蒸馏任务的进度、日志与结果，供 SSE 推送。

Task 支持多个人工确认 gate（阶段0 骨架 / 阶段1.5 入选 / 装包前安全确认）：
request_confirm(items, gate) 会推送 confirm 事件并挂起，直到 confirm() 被调用
（由 /api/tasks/{id}/confirm 触发）。"""
import asyncio
import time
import uuid
from dataclasses import dataclass, field


@dataclass
class Task:
    id: str
    status: str = "queued"          # queued / running / success / failed
    stage: str = ""
    progress: int = 0
    logs: list = field(default_factory=list)
    result: dict | None = None
    error: str | None = None
    meta: dict = field(default_factory=dict)
    _subscribers: list = field(default_factory=list)

    # 人工确认（阶段 1.5 暂停用）
    supports_confirm: bool = True
    _confirm_event: asyncio.Event | None = None
    _confirm_pending: list = field(default_factory=list)
    _confirm_selected: list = field(default_factory=list)

    # ---- 进度回调（供 runner 调用）----
    def log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        self.logs.append({"t": ts, "msg": msg})
        self._emit({"type": "log", "t": ts, "msg": msg})

    def set_stage(self, stage: str):
        self.stage = stage
        self._emit({"type": "stage", "stage": stage})

    def set_progress(self, pct: int):
        self.progress = max(0, min(100, int(pct)))
        self._emit({"type": "progress", "progress": self.progress})

    def done(self, result: dict):
        self.status = "success"
        self.result = result
        self.progress = 100
        self._emit({"type": "done", "result": result})

    def fail(self, err: str):
        self.status = "failed"
        self.error = str(err)
        self._emit({"type": "error", "error": str(err)})

    # ---- 人工确认（多 gate：stage0 / stage1_5 / preinstall）----
    async def request_confirm(self, items: list, gate: str = "stage1_5") -> list:
        """推送确认名单并挂起，直到 confirm() 被调用，返回被选中的单元。

        gate 决定前端弹窗的标题/文案：
          - stage0：全书骨架确认（cangjie 不变量 #5）
          - stage1_5：阶段1.5 入选名单确认
          - preinstall：装包前安全确认（VETTING 红旗）
        """
        self._confirm_pending = items
        self._confirm_event = asyncio.Event()
        self._emit({"type": "confirm", "items": items, "gate": gate})
        await self._confirm_event.wait()
        return self._confirm_selected

    def confirm(self, selected_ids: list):
        ids = set(selected_ids or [])
        self._confirm_selected = [
            it for it in self._confirm_pending if it.get("id") in ids
        ]
        if self._confirm_event:
            self._confirm_event.set()

    # ---- SSE 订阅 ----
    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subscribers.append(q)
        return q

    def _emit(self, event: dict):
        for q in list(self._subscribers):
            q.put_nowait(event)

    def snapshot(self) -> dict:
        return {
            "id": self.id, "status": self.status, "stage": self.stage,
            "progress": self.progress, "logs": self.logs,
            "result": self.result, "error": self.error,
            "supports_confirm": self.supports_confirm,
            "pending_confirm": self._confirm_pending if self.status == "running" else [],
        }


class TaskStore:
    def __init__(self):
        self._tasks: dict[str, Task] = {}

    def create(self, meta: dict) -> Task:
        tid = uuid.uuid4().hex[:10]
        t = Task(id=tid, meta=meta)
        self._tasks[tid] = t
        return t

    def get(self, tid: str) -> Task | None:
        return self._tasks.get(tid)


store = TaskStore()
