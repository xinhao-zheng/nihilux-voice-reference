"""Remux this Bilibili recording from an authorized playback manifest."""
import argparse
import http.client
import json
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
from prepare_audio import ffmpeg, probe, require, write_new

PAGE = "https://www.bilibili.com/video/BV1GPWi6SEHm/"
AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/146.0.0.0 Safari/537.36"


def select_streams(manifest):
    doc = json.loads(manifest.read_text(encoding="utf-8-sig"))
    require(doc.get("code") == 0, "清单未返回正常的播放信息。")
    dash = doc["data"]["dash"]
    video = [t for t in dash["video"] if (t["width"], t["height"]) == (3840, 2160)]
    audio = [t for t in dash["audio"] if t.get("codecs", "").startswith("mp4a")]
    require(video, "该会话的清单未提供 3840 × 2160 视频。请在会员会话内重新获取清单。")
    require(audio, "清单未提供 AAC 音轨。")
    return max(video, key=lambda t: t["bandwidth"]), max(audio, key=lambda t: t["bandwidth"])


def fetch(track, path):
    urls = [track.get("baseUrl") or track.get("base_url")]
    urls.extend(track.get("backupUrl") or track.get("backup_url") or [])
    urls = list(dict.fromkeys(u for u in urls if u and u.startswith("https://")))
    require(urls, "所选流缺少 HTTPS 下载地址。")
    expected, offset, failures, previous_pct = None, 0, 0, -1
    while expected is None or offset < expected:
        request = urllib.request.Request(urls[failures % len(urls)], headers={
            "Referer": PAGE, "User-Agent": AGENT, "Range": f"bytes={offset}-",
            "Accept-Encoding": "identity",
        })
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                if response.status == 206:
                    result = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
                    require(result and int(result[1]) == offset, "服务器返回的字节范围与续传位置不同。")
                    size = int(result[3])
                elif response.status == 200:
                    offset = 0
                    size = int(response.headers.get("Content-Length", 0))
                else:
                    raise ValueError(f"HTTP {response.status}")
                require(size > 0 and (expected is None or expected == size), "下载期间源文件长度发生变化。")
                expected, before = size, offset
                with path.open("ab" if offset else "wb") as output:
                    while block := response.read(1024 * 1024):
                        output.write(block)
                        offset += len(block)
                        pct = offset * 10 // expected
                        if pct > previous_pct:
                            print(f"{path.name}  {pct * 10}%", flush=True)
                            previous_pct = pct
                require(before < offset <= expected, "源流传输未取得有效字节。")
            failures = 0
        except (OSError, ValueError, http.client.IncompleteRead) as error:
            offset = path.stat().st_size if path.is_file() else 0
            failures += 1
            if failures >= max(4, len(urls) * 2):
                code = getattr(error, "code", type(error).__name__)
                raise RuntimeError(f"视频服务未完成传输（{code}）。请重新生成播放清单后再试。") from None
            time.sleep(min(failures * 2, 6))


def main():
    parser = argparse.ArgumentParser(description="将 Bilibili 已授权的 2160p 和 AAC 原始流封装为 MP4。")
    parser.add_argument("manifest", type=Path, help="从当前会员会话另存的 playurl JSON")
    parser.add_argument("output", type=Path, help="新的 MP4 文件名")
    args = parser.parse_args()
    require(args.output.suffix.lower() == ".mp4", "输出文件应使用 .mp4。")
    video, audio = select_streams(args.manifest)

    def build(target):
        image, sound = target.parent / "video.m4s", target.parent / "audio.m4s"
        fetch(video, image)
        fetch(audio, sound)
        ffmpeg("-i", image, "-i", sound, "-map", "0:v:0", "-map", "1:a:0", "-c", "copy",
               "-movflags", "+faststart", "-map_metadata", "-1", target)
        info = probe(target)
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        a = next(s for s in info["streams"] if s["codec_type"] == "audio")
        require((v["width"], v["height"], a["codec_name"]) == (3840, 2160, "aac"), "成片的流规格不符。")
    write_new(args.output, build)


if __name__ == "__main__":
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (RuntimeError, OSError, KeyError, ValueError) as error:
        sys.exit(str(error))

