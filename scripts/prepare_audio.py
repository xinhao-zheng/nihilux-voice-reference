"""Inspect the archive, copy its audio stream, isolate centered speech, or cut a reference."""
import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import wave

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "media" / "BV1GPWi6SEHm.mp4"
TRACK = VIDEO.with_suffix(".m4a")
DIALOGUE = ROOT / "audio" / "dialogue.flac"
REFERENCE = ROOT / "audio" / "reference.wav"
TRANSCRIPT = ROOT / "transcript_zh.md"
REFERENCE_TEXT = REFERENCE.with_suffix(".txt")
REFERENCE_START = Decimal("58.84")
REFERENCE_END = Decimal("65.14")
STEM_SHA256 = "5403d91d00ef21d336b098ef34457bd2f478ee5fd0d79373db62cb9cc0b18b9d"
REFERENCE_SHA256 = "e31c64892fbd559c93500be688149d513f9fe8d0f8818422f9a3a7d63257636a"
REFERENCE_TEXT_SHA256 = "b75d8ae1be932954ec08169f6e1ce0af089f4f8014c3fb4dd38290e806b6d353"
AUDIO_STREAM_SHA256 = "732feb5fafa54ee6195588dafa326c2cc7079e67c7952e3990c938b720b99dc2"
VIDEO_STREAM_SHA256 = "72c638f6210db01c55a8a5442e1c1fa5467928253c7c3b40305098a1a5ebce99"


def run(*args):
    return subprocess.check_output([str(arg) for arg in args], text=True, encoding="utf-8")


def ffmpeg(*args):
    return run("ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", *args)


def probe(path):
    return json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path))


def stream_hash(path, stream):
    text = ffmpeg("-i", path, "-map", stream, "-c", "copy", "-f", "streamhash", "-hash", "SHA256", "-")
    return text.strip().split("=")[-1]


def clock_difference(left, right):
    """Maximum difference between matching audio packet timestamps, in seconds."""
    def timestamps(path):
        rows = run("ffprobe", "-v", "error", "-select_streams", "a:0", "-show_packets",
                   "-show_entries", "packet=pts_time", "-of", "csv=p=0", path)
        return [float(row.split(",")[0]) for row in rows.splitlines() if row.strip()]
    a, b = timestamps(left), timestamps(right)
    return max(abs(x - y) for x, y in zip(a, b)) if a and len(a) == len(b) else None


def file_hash(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def seconds(value):
    fields = value.strip().split(":")
    try:
        if len(fields) == 2 and fields[0].isdigit() and 0 <= Decimal(fields[1]) < 60:
            value = Decimal(fields[0]) * 60 + Decimal(fields[1])
        elif len(fields) == 1:
            value = Decimal(fields[0])
        else:
            raise ValueError
        if not value.is_finite() or value < 0:
            raise ValueError
        return value
    except (InvalidOperation, ValueError):
        raise ValueError(f"时间格式应为非负秒数或 mm:ss.ss：{value}") from None


def inspect_reference():
    require(file_hash(REFERENCE) == REFERENCE_SHA256, "参考样本的校验值有变化。")
    with wave.open(str(REFERENCE)) as ref:
        require((ref.getframerate(), ref.getnchannels(), ref.getsampwidth(), ref.getnframes()) ==
                (24000, 1, 2, 151200), "参考样本的格式或长度有偏差。")
    line = REFERENCE_TEXT.read_text(encoding="utf-8").strip()
    require(hashlib.sha256(line.encode("utf-8")).hexdigest() == REFERENCE_TEXT_SHA256,
            "参考台词与归档样本的配对记录不符。")
    return line


def inspect_archive():
    reference_line = inspect_reference()
    video = probe(VIDEO)
    image = next(s for s in video["streams"] if s["codec_type"] == "video")
    audio = next(s for s in video["streams"] if s["codec_type"] == "audio")
    require((image["width"], image["height"], image["r_frame_rate"]) == (3840, 2160, "60/1"),
            "归档规格应为 3840 × 2160、60 帧/秒。")
    require(stream_hash(VIDEO, "0:v:0") == VIDEO_STREAM_SHA256, "归档视频流的校验值有变化。")
    track = probe(TRACK)
    duration = Decimal(track["format"]["duration"])
    require(abs(duration - Decimal(video["format"]["duration"])) < Decimal("0.15"), "录像与录音时长不一致。")
    require(stream_hash(VIDEO, "0:a:0") == stream_hash(TRACK, "0:a:0") == AUDIO_STREAM_SHA256,
            "录像、独立音轨与归档基线的压缩样本不同。")
    drift = clock_difference(VIDEO, TRACK)
    require(drift is not None and drift <= 1 / int(audio["sample_rate"]), "两条 AAC 轨的时间戳有偏差。")
    require(file_hash(DIALOGUE) == STEM_SHA256, "归档音频校验失败：dialogue.flac")
    require(abs(Decimal(probe(DIALOGUE)["format"]["duration"]) - duration) < Decimal("0.15"), "人声轨时长有偏差。")
    text = TRANSCRIPT.read_text(encoding="utf-8")
    rows = re.findall(r"(?m)^\*\*(\d\d:\d\d\.\d\d)–(\d\d:\d\d\.\d\d)\*\*　(.+)$", text)
    require(len(rows) == 83, "逐字稿条目数与本次录屏不符。")
    previous = Decimal(0)
    matching_line = False
    for start, end, line in rows:
        start, end = seconds(start), seconds(end)
        require(start == previous and start < end, f"逐字稿时间码不连续：{start}。")
        previous = end
        if start < REFERENCE_END and end > REFERENCE_START and reference_line in line:
            matching_line = True
    require(matching_line and abs(previous - duration) < Decimal("0.15"), "逐字稿的参考台词或终点有偏差。")
    print(f"{image['width']} × {image['height']} · {image['codec_name']} · "
          f"{audio['codec_name']} {audio['sample_rate']} Hz · {duration} s")
    print(f"已核验录像音轨、人声轨、6.30 秒参考样本及 {len(rows)} 个连续条目。")


def write_new(output, build):
    output = output.expanduser().resolve()
    if output.exists():
        raise FileExistsError(f"输出已存在，请提供新的文件名：{output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / ("render" + output.suffix)
        build(stage)
        if os.name == "nt":
            # On Windows, rename is atomic and refuses to overwrite an existing destination.
            stage.rename(output)
            print(output)
            return
        try:
            target = output.open("xb")
        except FileExistsError:
            raise FileExistsError(f"输出已存在：{output}") from None
        try:
            with target, stage.open("rb") as source:
                shutil.copyfileobj(source, target)
        except BaseException:
            output.unlink(missing_ok=True)
            raise
    print(output)


def compare(candidate):
    for path in (VIDEO, candidate):
        info = probe(path)
        video = next(s for s in info["streams"] if s["codec_type"] == "video")
        audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
        print(f"{path} · {video['width']} × {video['height']} · {video['codec_name']} · "
              f"{audio['codec_name']} {audio['sample_rate']} Hz · {info['format']['duration']} s · "
              f"画面起点 {video.get('start_time','?')} s")
    same = stream_hash(VIDEO, "0:a:0") == stream_hash(candidate, "0:a:0")
    print("两份录像的压缩音频逐包一致。" if same else "压缩音频不同，需对照时标与听感。")
    if same:
        drift = clock_difference(VIDEO, candidate)
        print(f"音频包的最大时间戳偏差为 {drift:.6f} 秒。" if drift is not None else "音频分包数量不同。")


def extract(source, output):
    require(output.suffix.lower() == ".m4a", "无损封装请使用 .m4a。")
    def build(target):
        ffmpeg("-i", source, "-map", "0:a:0", "-c:a", "copy", "-map_metadata", "-1", target)
        require(stream_hash(target, "0:a:0") == stream_hash(source, "0:a:0"), "音频流复制失败。")
    write_new(output, build)


def cut(source, start, end, output):
    require(output.suffix.lower() == ".wav", "切片文件应使用 .wav。")
    require(start < end <= Decimal(probe(source)["format"]["duration"]), "切片超出输入音频时间范围。")
    frames = int((end - start) * 24000)
    require(frames > 0, "切片时长不足一个采样。")
    def build(target):
        ffmpeg("-i", source, "-map", "0:a:0", "-af",
               f"aresample=24000,atrim=start_sample={int(start * 24000)}:end_sample={int(start * 24000) + frames}",
               "-ac", "1", "-c:a", "pcm_s16le", "-fflags", "+bitexact", "-map_metadata", "-1", target)
        with wave.open(str(target)) as clip:
            require(clip.getnframes() == frames, "导出样本数与时间窗不一致。")
    write_new(output, build)


def isolate(source, output):
    """Zero-phase attenuation of off-center stereo content. Keep channel alignment and sample count."""
    import numpy as np

    require(output.suffix.lower() == ".flac", "人声轨应使用 .flac。")
    info = next(s for s in probe(source)["streams"] if s["codec_type"] == "audio")
    require(info["channels"] == 2, "提取中置人声需要双声道录音。")
    rate = int(info["sample_rate"])
    size, hop = 2048, 512
    window = np.sqrt(np.hanning(size + 1)[:-1])

    def build(target):
        pcm = target.parent / "stereo.f32"
        mono = target.parent / "center.f32"
        ffmpeg("-i", source, "-map", "0:a:0", "-c:a", "pcm_f32le", "-f", "f32le", pcm)
        data = np.memmap(pcm, dtype="<f4", mode="r").reshape(-1, 2)
        samples = len(data)
        with mono.open("wb") as out:
            # Center the window on each hop. The exterior overlap is removed at both file boundaries.
            for start in range(0, samples, hop * 512):
                end = min(start + hop * 512, samples)
                first = (start - size + hop) // hop * hop
                positions = np.arange(first, end, hop)
                left = first
                right = int(positions[-1]) + size
                block = np.zeros((right - left, 2), dtype=np.float32)
                a, b = max(left, 0), min(right, samples)
                block[a-left:b-left] = data[a:b]
                framed = np.lib.stride_tricks.sliding_window_view(block, size, axis=0)[::hop]
                spectra = np.fft.rfft(framed * window, axis=-1)
                mid = (spectra[:, 0] + spectra[:, 1]) * 0.5
                side = (spectra[:, 0] - spectra[:, 1]) * 0.5
                mid_power, side_power = np.abs(mid)**2, np.abs(side)**2
                gain = np.clip(1 - side_power / (mid_power + 1e-15), 0, 1)
                # In this recording, music alone often has opposite phase in the two channels.
                # Attenuate those frames while retaining in-phase speech and the original timing.
                center, spread = mid_power.sum(axis=1), side_power.sum(axis=1)
                coherence = (center - spread) / (center + spread + 1e-15)
                gain *= np.clip((coherence + 0.3) / 0.4, 0, 1)[:, None]
                frames = np.fft.irfft(mid * gain, n=size, axis=-1) * window
                full = np.zeros(right-left)
                for pos, frame in zip(positions - left, frames):
                    full[pos:pos + size] += frame
                np.asarray(full[start-left:end-left] * (2 * hop / size), dtype="<f4").tofile(out)
        del data
        ffmpeg("-f", "f32le", "-ar", rate, "-ac", 1, "-i", mono, "-c:a", "flac", "-sample_fmt", "s32",
               "-fflags", "+bitexact", "-map_metadata", "-1", target)
        current = next(s for s in probe(target)["streams"] if s["codec_type"] == "audio")
        require(int(current["duration_ts"]) == samples, "导出人声长度与解码音轨不一致。")
    write_new(output, build)


def main():
    parser = argparse.ArgumentParser(description="虚照语音素材校验与导出。")
    sub = parser.add_subparsers(dest="command", required=True)
    verification = sub.add_parser("verify", help="核对归档媒体与逐字稿")
    verification.add_argument("--reference-only", action="store_true", help="只校验用于配音的 WAV 与对应台词")
    candidate = sub.add_parser("compare", help="将同一投稿的新下载与归档录像比较")
    candidate.add_argument("candidate", type=Path)
    audio = sub.add_parser("extract", help="从归档录像无损封装独立音轨")
    audio.add_argument("output", type=Path)
    audio.add_argument("--input", type=Path, default=VIDEO)
    stem = sub.add_parser("isolate", help="按左右声道差异衰减偏离中央的声音")
    stem.add_argument("output", type=Path)
    stem.add_argument("--input", type=Path, default=TRACK)
    clip = sub.add_parser("clip", help="从人声轨导出另一个有准确采样边界的参考片段")
    clip.add_argument("output", type=Path)
    clip.add_argument("--input", type=Path, default=DIALOGUE)
    clip.add_argument("--start", type=seconds, default=REFERENCE_START)
    clip.add_argument("--end", type=seconds, default=REFERENCE_END)
    args = parser.parse_args()
    if args.command == "verify":
        if args.reference_only:
            inspect_reference()
            print("参考样本与台词校验通过。")
        else:
            inspect_archive()
    elif args.command == "compare":
        compare(args.candidate)
    elif args.command == "extract":
        extract(args.input, args.output)
    elif args.command == "isolate":
        isolate(args.input, args.output)
    else:
        cut(args.input, args.start, args.end, args.output)


if __name__ == "__main__":
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, ImportError) as error:
        sys.exit(str(error))

