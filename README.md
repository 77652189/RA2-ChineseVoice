# 红警2 / 尤里的复仇 AI 中文配音与汉化

《命令与征服：红色警戒2》和资料片《尤里的复仇》的社区非盈利 AI 普通话配音：单位语音、三套 EVA、战役与教学对话、过场动画、嘲讽语音，外加重新核对过的简体中文文字，和可选的 4.5 速。音色参考原版配音（IndexTTS2）。每一部分都可以单独勾选，两个游戏也可以分开装，随时能全部卸载还原。

**v1.0 已发布**：到 [Releases](https://github.com/77652189/RA2-ChineseVoice/releases/latest) 下载 `RA2-ChineseVoice_v1.0.zip`（国内慢的话用[夸克网盘](https://pan.quark.cn/s/961f5186636e)），解压后运行里面的安装程序。念错、翻错的地方欢迎在 Issues 里告诉我，会通过在线更新修。

姊妹项目：[红警3 / 起义时刻 AI 中文配音](https://github.com/77652189/RA3-ChineseVoice)。

## 仓库里有什么

制作工具的代码、配置，以及我们写的中文台词和译文。**不含任何游戏文件、提取出的音频动画或生成的配音。** 要自己重新生成，需要正版游戏。

| 目录 | 内容 |
|---|---|
| `ra2voice/` | 游戏格式读写：MIX、audio.idx / bag、IMA ADPCM、Bink 音轨、CSF、字库、4.5 速补丁 |
| `tools/` | 流水线：提取 → 识别 → 翻译合并 → 配音 → 挑选 → 过场人声分离与回填 → 打包、在线补丁 |
| `lines/zh/` | 中文台词（单位、EVA、战役、过场） |
| `lines/text/` | 界面和任务文字的修正 |
| `installer/` | 图形安装器（C# WPF，系统自带 csc 编译） |
| `tests/` | 格式回归测试 |

## 反馈

念错、翻错、声线不对：请开 Issue，写上是哪个单位或哪段剧情。

## 致谢

- 配音模型 [IndexTTS2](https://github.com/index-tts/index-tts)
- 听写核对 [Whisper](https://github.com/openai/whisper)，人声分离 [Demucs](https://github.com/facebookresearch/demucs)

## 许可证

代码以 [GPL-3.0](LICENSE) 发布。许可证只覆盖本仓库的代码，不覆盖游戏素材和生成的配音。

## 声明

配音由 AI 语音合成生成，音色参考原版配音。游戏及其素材版权归 Electronic Arts 所有。如权利方提出异议，本项目将及时下架或替换相关内容。
