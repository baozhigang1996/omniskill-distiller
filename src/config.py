"""全局配置：从环境变量读取，所有模块共享。"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
CANGJIE_CORE = BASE_DIR / "cangjie_core"
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "output"

# ---------- LLM (OpenAI 兼容) ----------
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# 后端预设（供 Web UI 下拉与 CLI 参考）。本地后端( Ollama / LM Studio )
# 走 OpenAI 兼容接口，API Key 可为任意非空占位串。
PROVIDERS = [
    {"id": "openai", "name": "OpenAI", "base_url": "https://api.openai.com/v1",
     "model": "gpt-4o-mini", "key_hint": "sk-...", "local": False},
    {"id": "deepseek", "name": "DeepSeek", "base_url": "https://api.deepseek.com/v1",
     "model": "deepseek-chat", "key_hint": "sk-...", "local": False},
    {"id": "ollama", "name": "Ollama（本地）", "base_url": "http://localhost:11434/v1",
     "model": "llama3", "key_hint": "任意非空，如 ollama", "local": True},
    {"id": "lmstudio", "name": "LM Studio（本地）", "base_url": "http://localhost:1234/v1",
     "model": "<加载的模型名，如 qwen2.5-7b>", "key_hint": "任意非空，如 lm-studio", "local": True},
    {"id": "custom", "name": "自定义 OpenAI 兼容", "base_url": "",
     "model": "", "key_hint": "", "local": False},
]

# ---------- Whisper ASR ----------
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")      # base / small / medium
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")     # cpu / cuda
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
WHISPER_LANG = os.getenv("WHISPER_LANG", "auto")        # auto / zh / en ...

# ---------- 流水线开关 ----------
AUTO_CONFIRM = os.getenv("AUTO_CONFIRM", "true").lower() == "true"
RUN_PRESSURE_TEST = os.getenv("RUN_PRESSURE_TEST", "true").lower() == "true"
BLIND_TEST = os.getenv("BLIND_TEST", "false").lower() == "true"
VET_ENABLED = os.getenv("VET_ENABLED", "true").lower() == "true"   # 阶段4.5 安全审查（LobsterAI skill-vetter 启发）

# 文本分块 / 截断参数（控制喂给 LLM 的体量）
CHUNK_CHARS = int(os.getenv("CHUNK_CHARS", "40000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "2000"))
MAX_OVERVIEW_CHARS = int(os.getenv("MAX_OVERVIEW_CHARS", "60000"))
# 阶段1 提取器单次调用传给 LLM 的 overview 上限（避免 5 个并行调用各自吃满上下文）
OVERVIEW_FOR_EXTRACT_CHARS = int(os.getenv("OVERVIEW_FOR_EXTRACT_CHARS", "6000"))
MAX_SKILL_CHARS = int(os.getenv("MAX_SKILL_CHARS", "40000"))

# 单次 LLM 调用输出 token 预算上限（本地 reasoning 模型上下文有限，超出会 400）。
# 若某阶段申请的 max_tokens 超过此值，会被钳到该值；上下文溢出时 llm.chat 会再自动减半重试。
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "8192"))

# 候选单元数量上限（防止一次蒸馏出过多 skill 撑爆预算）
MAX_SKILLS = int(os.getenv("MAX_SKILLS", "25"))
