# nihilux-voice-reference

A Mandarin voice reference for Nihilux (虚照) from *Honkai: Star Rail*.
The 6.30-second recording and its text supply the reference for synthesizing new lines.
The Chinese transcript covers 83 timed entries in the source recording.

《崩坏：星穹铁道》虚照的普通话语音参考库。用 6.30 秒录音及其原句为新台词配音。
中文逐字稿按原片时间顺序记录 83 个条目，供核对台词、另选片段。

[Dubbing prompt · 配音提示词](#agent-prompt--配音提示词) · [Sample · 参考录音](audio/reference.wav) · [Sample text · 样本原句](audio/reference.txt) · [Full transcript · 完整逐字稿](transcript_zh.md)

---

## Files | 文件

```text
.
├── README.md
├── .gitignore
├── audio/
│   ├── dialogue.flac
│   ├── reference.wav
│   └── reference.txt
├── media/
│   ├── BV1GPWi6SEHm.mp4
│   └── BV1GPWi6SEHm.m4a
├── scripts/
│   ├── README.md
│   ├── fetch_recording.py
│   └── prepare_audio.py
└── transcript_zh.md
```

| Path · 路径 | Role · 用途 |
|------|------|
| `media/` | Source recording (MP4) and its original stereo mix (M4A), including dialogue, music and effects · 原始录屏（MP4）及其双声道混音（M4A），含对白、配乐与音效 |
| `audio/dialogue.flac` | Full-length mono dialogue track on the original timeline · 与原片共用时间轴的全长单声道人声轨 |
| `audio/reference.wav` + `audio/reference.txt` | One sentence, cut at 00:58.84–01:05.14, with its exact text · 原片 00:58.84–01:05.14 的单句录音及对应台词 |
| [`scripts/`](scripts/README.md) | Retrieve the source, verify the archive and cut new samples · 获取原片、校验归档、另选样本 |

Git excludes `media/`, `audio/dialogue.flac` and temporary files in `work/`.

按 Git 归档规则，`media/`、`audio/dialogue.flac` 和 `work/` 下的临时文件留在本地。[Git exclusions · Git 排除项](.gitignore)

---

## Use | 使用

### Agent prompt | 配音提示词

Replace `<reference-root>` with the path to this folder and supply the new script.

将 `<reference-root>` 换成本库路径，随提示附上要朗读的文稿。

```text
Use <reference-root>/audio/reference.wav and the text in the adjacent reference.txt as the voice reference.
Read the supplied Mandarin script with Qwen3-TTS-12Hz-1.7B-Base. Save the WAV in the project that owns the script.
For video, align the subtitles to the final audio track.
```

```text
读取 <reference-root>/audio/reference.wav 和同目录 reference.txt 中的台词，作为声音参考。
用 Qwen3-TTS-12Hz-1.7B-Base 朗读我提供的中文文稿，将生成的 WAV 保存到文稿所属项目。
如用于视频，按最终音轨对齐字幕。
```

### Model inputs | 模型输入

| `generate_voice_clone` parameter · 参数 | Value · 取值 |
|------|------|
| `ref_audio` | `audio/reference.wav` · 24 kHz, mono, 16-bit PCM · 24 kHz 单声道、16 位 PCM |
| `ref_text` | Contents of `audio/reference.txt` · 读取样本原句的文件内容 |
| `text` | New lines supplied by the calling project · 本次要朗读的新台词 |
| `language` | `Chinese` |

For multiple lines, reuse the result of `create_voice_clone_prompt`. Write the WAV
at the sample rate returned by the model.

多段配音可复用 `create_voice_clone_prompt` 的返回值。按模型返回的采样率写入 WAV。
[Qwen3-TTS example · 官方调用示例](https://github.com/QwenLM/Qwen3-TTS#voice-clone)

To try a line in the local web interface, install `qwen-tts` and its dependencies,
run the command below and open `http://127.0.0.1:8000`. The first run downloads the model.

本机试听时，先安装 `qwen-tts` 及其依赖，运行下列命令后打开 `http://127.0.0.1:8000`。
首次运行需下载模型。[Installation · 安装](https://github.com/QwenLM/Qwen3-TTS#environment-setup) · [Web interface · 本地界面](https://github.com/QwenLM/Qwen3-TTS#launch-local-web-ui-demo)

```sh
qwen-tts-demo Qwen/Qwen3-TTS-12Hz-1.7B-Base --ip 127.0.0.1 --port 8000
```

---

## Sources | 来源

| Record · 记录 | Source · 来源 |
|------|------|
| Character · 角色 | Nihilux · 虚照。[HoYoverse English character credit](https://hsr.hoyoverse.com/en-us/news/166181) |
| Mandarin voice · 中文配音 | 子音。[HoYoverse 中文配音署名](https://hsr.hoyoverse.com/zh-cn/news/166179) |
| Recording · 原片 | 档案Archivare · 2026-11-13 · `BV1GPWi6SEHm` · CID `43571871937`。[Bilibili](https://www.bilibili.com/video/BV1GPWi6SEHm/) |
| Local copy · 本地归档 | 2026-11-18 · H.264 · 3840 × 2160 · 60 fps · AAC-LC · 44.1 kHz stereo · 双声道 · 16:22.738 |

---

## Verification | 校验

From the repository root, verify the sample and its text with Python 3.11 or later.
The tools guide covers full-archive verification, source retrieval and excerpt selection.

在仓库根目录用 Python 3.11 或更高版本运行下列命令，可校验样本与原句。
全库校验、获取原片和另选片段的命令见[工具说明](scripts/README.md)。

```sh
python scripts/prepare_audio.py verify --reference-only
```

---

## Encoding | 编码

Text files use UTF-8 without a byte order mark and LF line endings.

文本文件统一使用 UTF-8 无 BOM 编码和 LF 换行。

---

## Rights | 权利归属

The code in `scripts/` is licensed under the [MIT License](LICENSE).
The game recording, character dialogue and derived audio remain subject to the
terms of their respective rights holders.

`scripts/` 下的代码采用 [MIT 许可](LICENSE)。
游戏录屏、角色台词及衍生音频的使用与分发，以相应权利人的授权为准。
