"""音视频摄取：视频先尝试抽取内嵌字幕，否则抽取音频做 Whisper ASR；
音频直接做 Whisper ASR。依赖 ffmpeg 与 faster-whisper。"""
import shutil
import subprocess
from pathlib import Path


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError(
            "未找到 ffmpeg，请先安装并加入 PATH：https://ffmpeg.org/download.html"
        )
    return exe


def _run(cmd):
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res


def _try_extract_subtitle(src: Path, workdir: Path) -> str | None:
    """尝试抽取第一条字幕流为 srt，成功返回文本，失败返回 None。"""
    out = workdir / "embedded_subs.srt"
    _run([_ffmpeg(), "-y", "-i", str(src), "-map", "0:s:0",
          str(out)])
    if out.exists() and out.stat().st_size > 0:
        return out.read_text(encoding="utf-8", errors="ignore")
    return None


def _to_wav(src: Path, workdir: Path) -> Path:
    wav = workdir / "audio.wav"
    _run([_ffmpeg(), "-y", "-i", str(src), "-vn", "-ac", "1",
          "-ar", "16000", str(wav)])
    if not wav.exists() or wav.stat().st_size == 0:
        raise RuntimeError("ffmpeg 抽取音频失败，请检查文件是否完好。")
    return wav


def _whisper_transcribe(wav: Path, lang: str) -> str:
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise RuntimeError(
            "未安装 faster-whisper，请运行: pip install faster-whisper"
        ) from e

    from src import config
    model = WhisperModel(
        config.WHISPER_MODEL,
        device=config.WHISPER_DEVICE,
        compute_type=config.WHISPER_COMPUTE_TYPE,
    )
    transcribe_kwargs = {"beam_size": 5}
    if lang and lang != "auto":
        transcribe_kwargs["language"] = lang
    segments, _ = model.transcribe(str(wav), **transcribe_kwargs)
    return "".join(seg.text for seg in segments).strip()


def transcribe_media(src: Path, is_video: bool, lang: str = "auto") -> str:
    workdir = src.parent
    # 视频优先尝试内嵌字幕
    if is_video:
        sub = _try_extract_subtitle(src, workdir)
        if sub:
            return sub
    wav = _to_wav(src, workdir)
    return _whisper_transcribe(wav, lang)
