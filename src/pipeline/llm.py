"""OpenAI 兼容的 LLM 客户端封装（异步）。"""
from openai import AsyncOpenAI, BadRequestError

from src import config

_client = None

# 上下文溢出时自动收缩的输出预算下限（再小就没意义了，直接报错）
_MIN_BUDGET = 768


def get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        # 本地后端（Ollama / LM Studio）通常不需要真实 Key，给占位串即可
        api_key = config.OPENAI_API_KEY or "not-needed"
        _client = AsyncOpenAI(
            api_key=api_key,
            base_url=config.OPENAI_BASE_URL,
        )
    return _client


async def chat(
    system: str,
    user: str,
    *,
    temperature: float = 0.3,
    max_tokens: int = 4000,
) -> str:
    client = get_client()
    # 本地推理后端（尤其 reasoning 模型）的上下文窗口往往有限。
    # 若输入 + 预算超过窗口，服务端会返回 400「Context size has been exceeded」。
    # 这里自动把输出预算减半重试，直到塞得下或触底（仍失败则抛出真实错误）。
    budget = min(max_tokens, config.LLM_MAX_TOKENS)
    last_err: "BadRequestError | None" = None
    for _ in range(6):
        try:
            resp = await client.chat.completions.create(
                model=config.OPENAI_MODEL,
                temperature=temperature,
                max_tokens=budget,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            msg = resp.choices[0].message
            content = (msg.content or "").strip()
            # reasoning 模型有时把结论放在 reasoning_content、content 为空，做一次回退
            if not content and getattr(msg, "reasoning_content", None):
                content = (msg.reasoning_content or "").strip()
            return content
        except BadRequestError as e:
            msg_l = str(e).lower()
            if "context" in msg_l or "too long" in msg_l or "maximum context" in msg_l:
                last_err = e
                new_budget = max(_MIN_BUDGET, budget // 2)
                if new_budget == budget:
                    break
                budget = new_budget
                continue
            raise
    if last_err is not None:
        raise last_err
    return ""
