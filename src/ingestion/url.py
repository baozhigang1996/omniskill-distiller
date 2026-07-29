"""URL 摄取：用 Scrapling 把网页/文章抓成 markdown。

Scrapling 的 Fetcher 走 curl_cffi（stealthy_headers）即可抓取，无需浏览器。
取得 HTML 后用 markdownify 转成 markdown，直接复用现有纯文本流水线。
（注：依赖 scrapling / markdownify / curl_cffi / playwright / browserforge）
"""
from scrapling.fetchers import Fetcher
from markdownify import markdownify


def fetch_url_markdown(url: str, timeout: int = 30) -> str:
    """抓取 URL 并返回 markdown 文本。失败抛 RuntimeError。"""
    resp = Fetcher.get(url, stealthy_headers=True, timeout=timeout)
    html = resp.html_content
    if not isinstance(html, str):
        html = (resp.body or b"").decode("utf-8", "ignore")
    md = markdownify(html or "")
    if not md.strip():
        # 退化：用 Scrapling 提取的纯文本
        md = getattr(resp, "text", "") or ""
    if not md.strip():
        raise RuntimeError(f"抓取内容为空或转换失败：{url}")
    return md
