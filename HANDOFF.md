# 交接：红警2 / 尤里的复仇 中文配音

## 用户定的（2026-12-28）
- 覆盖原版和尤里的复仇，**只出一个完整版安装包**，安装器里选装哪个。
- 文字、单位语音、EVA 和任务语音、（以后的）过场、4.5 速：各自可选。
- 过场配音以后再补，第一版不等。译名用大陆习惯叫法。现有简体文字是 GPT 转的，必须重新核实。
- 测试时静音（音量压到极低、窗口放屏幕外），不抢用户的鼠标。

## 格式（已验证：音频包读出再写回逐字节相同）
- `language.mix/audio.mix`（原版）、`langmd.mix/audiomd.mix`（尤复）：里面 `audio.idx` + `audio.bag` 是单位语音和音效；EVA 和任务语音是单独的 wav（IMA ADPCM 22050 Hz）。
- 尤复只读 `expandmd##.mix`，原版只读 `expand##.mix`，互不影响。`expandmd01.mix` 是官方的，别动。
- EVA 英文原文在 `eva.ini` / `evamd.ini` 的 `Text=`；单位台词靠 Whisper 听写（`lines/asr_en.json`），官方 `VOX:` 译文有错漏，只作参考。
- 发布时不带 EA 音频：安装器用玩家自己的 mix 加我们的中文片段现场拼。

## 速度
- 每帧等 GameSpeed 个 16 ms：4 速 = 2（约 31 帧），5 速 = 1（约 62 帧）。`ra2voice/speed.py` 让 5 速档隔帧等 1 / 2。逻辑和画面一帧一步，是耦合的；解耦和寻路优化不在本项目范围。

## 命令
- `python -X utf8 tools/catalog.py` → `extract.py` → `transcribe.py [前缀]` → `<index-tts venv>/python -X utf8 tools/dub.py` → `tools/pick.py` → `tools/pack.py <游戏目录>`
- 测试副本 `work/bench/RA2`；`work/gamectl.py` 用窗口消息点菜单（按钮文字就是 csf 的键）。
