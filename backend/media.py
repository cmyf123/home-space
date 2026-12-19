"""Validate uploads and create small, orientation-correct JPEG covers."""
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageOps

PHOTOS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP", ".gif": "GIF"}
MOVIES = {".mp4", ".m4v", ".mov", ".webm"}
MAX_PIXELS = 64_000_000


class InvalidMedia(ValueError):
    pass


def photo_cover(source: Path, target: Path, expected: str):
    try:
        with Image.open(source, formats=[expected]) as photo:
            if photo.width * photo.height > MAX_PIXELS:
                raise InvalidMedia("照片分辨率过高，请上传不超过 6400 万像素的照片")
            photo.thumbnail((900, 900))
            image = ImageOps.exif_transpose(photo).convert("RGBA")
            background = Image.new("RGB", image.size, "white")
            background.paste(image, mask=image.getchannel("A"))
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise InvalidMedia("照片已损坏或格式与扩展名不符") from exc
    background.save(target, "JPEG", quality=86)


def movie_cover(source: Path, target: Path, ext: str) -> float:
    # Force a local container demuxer. Never accept playlists or remote URLs.
    webm = ext == ".webm"
    options = ["-v", "error", "-protocol_whitelist", "file", "-f", "matroska" if webm else "mov"]
    try:
        result = subprocess.run(
            ["ffprobe", *options, "-select_streams", "V:0", "-show_entries",
             "stream=codec_name,width,height:format=duration", "-of", "json", str(source)],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30, check=True,
        )
        info = json.loads(result.stdout)
        video = info["streams"][0]
        duration = float(info["format"]["duration"])
        if not (0 < duration < float("inf")) or video["width"] * video["height"] > MAX_PIXELS:
            raise InvalidMedia("视频时长或分辨率异常")
        if video["codec_name"] not in (("vp8", "vp9", "av1") if webm else ("h264", "av1", "vp9")):
            raise InvalidMedia("暂不支持该视频编码，建议转为 H.264 + AAC 的 MP4")
        subprocess.run(
            ["ffmpeg", "-nostdin", *options, "-threads", "2", "-ss", str(min(5, duration * .1)),
             "-i", str(source), "-map", "0:V:0", "-frames:v", "1", "-vf",
             "scale=900:900:force_original_aspect_ratio=decrease", "-q:v", "3", "-y", str(target)],
            stderr=subprocess.DEVNULL, timeout=60, check=True,
        )
        if not target.is_file() or not target.stat().st_size:
            raise InvalidMedia("无法提取视频画面")
        return duration
    except InvalidMedia:
        raise
    except FileNotFoundError as exc:
        raise InvalidMedia("服务器未安装 FFmpeg 和 ffprobe") from exc
    except (subprocess.SubprocessError, KeyError, ValueError, IndexError) as exc:
        raise InvalidMedia("无法读取视频，请检查文件格式和完整性") from exc
