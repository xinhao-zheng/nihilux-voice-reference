# Archive tools | 归档工具

Run these commands from the repository root. `fetch_recording.py` retrieves the
source recording. `prepare_audio.py` verifies the archive and exports audio.

以下命令均在仓库根目录运行。`fetch_recording.py` 获取原片，`prepare_audio.py`
校验归档并导出音频。[Repository overview · 仓库说明](../README.md)

---

## Verify | 校验

Python 3.11+ is sufficient for the first command. The second also requires the
local media, FFmpeg and ffprobe. NumPy is needed only for `isolate`. The tools
were tested with Python 3.13.9, FFmpeg 8.1 and NumPy 2.3.5.

第一条命令只需 Python 3.11 或更高版本。第二条还需完整本地素材、FFmpeg 和 ffprobe。
仅 `isolate` 使用 NumPy。已验证的环境为 Python 3.13.9、FFmpeg 8.1、NumPy 2.3.5。

```sh
python scripts/prepare_audio.py verify --reference-only
python scripts/prepare_audio.py verify
```

The first check matches the WAV and the spoken line to the archived hashes
and checks the sample format and duration. The full check also verifies
the video and audio streams, AAC timestamps, dialogue track and transcript
coverage across 83 consecutive entries.

第一条校验 WAV 文件、样本台词的哈希值，以及采样规格和时长。全库校验另查视频流、
音频流、AAC 时间戳、全长人声轨，以及逐字稿的 83 个条目是否连续覆盖原片。

---

## Retrieve and compare | 获取与比对原片

Create `work/`. In a Bilibili session with 4K access, save the playback manifest
as `work/playurl.json`. The download URLs expire. The script selects the
highest-bandwidth 2160p video and AAC audio available in the manifest.

创建 `work/` 目录。在具有 4K 播放权限的 Bilibili 会话中，将播放清单保存为
`work/playurl.json`。清单内的下载地址有时效。脚本分别选取清单中带宽最高的
2160p 视频流和 AAC 音频流。[Playback manifest · 播放清单](https://api.bilibili.com/x/player/playurl?bvid=BV1GPWi6SEHm&cid=43571871937&fnver=0&fnval=4048&fourk=1&qn=120)

```sh
python scripts/fetch_recording.py work/playurl.json work/candidate.mp4
```

With `media/BV1GPWi6SEHm.mp4` present, compare the new copy against it.
The archived 4K and earlier 1080p copies had identical AAC data and timestamps
across 42,323 packets. If a later edit changes the timeline, check the
transcript boundaries against that edit before reusing them.

本地有 `media/BV1GPWi6SEHm.mp4` 时，可用下列命令比对新旧录像。归档时核对过的
4K 版与此前的 1080p 版含有相同的 42,323 个 AAC 包，逐包时间戳一致。若后续版本
重新剪辑，沿用逐字稿时间码前须按新片复核各条边界。

```sh
python scripts/prepare_audio.py compare work/candidate.mp4
```

---

## Prepare an excerpt | 制作参考片段

Copy the AAC stream, derive a mono dialogue track, then cut a 24 kHz PCM WAV.
All three commands write to new output paths. To cut from the archived
dialogue track, use `audio/dialogue.flac` as the input to `clip`.

先复制原始 AAC 音轨，再提取单声道人声轨，最后导出 24 kHz PCM WAV。三条命令均写入新文件。
已有归档人声轨时，可直接将 `audio/dialogue.flac` 作为 `clip` 的输入。

```sh
python scripts/prepare_audio.py extract work/mix.m4a --input work/candidate.mp4
python scripts/prepare_audio.py isolate work/dialogue.flac --input work/mix.m4a
python scripts/prepare_audio.py clip work/excerpt.wav --input work/dialogue.flac --start 00:58.84 --end 01:05.14
```

`isolate` attenuates off-centre stereo content. Centred music and effects can
remain. The original separation and gain settings were not recorded, so the
archived sample is the reference for the original waveform.

`isolate` 利用左右声道差异衰减偏离中央的声音，居中的配乐和音效可能残留。首次分离
和增益参数未留存。需要核对当时的波形时，以归档样本为准。

The transcript marks menu changes. For a new sample, check the speaker and
cut points by ear, then save the words actually spoken in a UTF-8 file next to
the WAV, using the same stem.

逐字稿按界面切换划分条目。另选样本时，先听辨说话人和句首句尾，再将实际说出的台词
保存为与 WAV 同目录、同名的 UTF-8 文本。
