# Music Core

[English](README.md) · 开发者预览版 0.1.30a1

Music Core 可以在本地查找音乐概念、追溯来源，并检查手里的材料能否支持一项音乐判断。支持 Python API、命令行和单次 JSON RPC。运行需要 Python 3.12 或更高版本，无第三方运行依赖。

## 从一个问题开始

**鼓点落在弱拍，就能说这里有切分吗？** 在源码根目录运行以下命令，查看相关概念、成立条件和来源。

```sh
python -m music_core.cli search "切分" --limit 1
python -m music_core.cli get concept:syncopation
```

下面用随包提供的合成样本检查证据。样本只提供节拍参照，缺少重音事件的位置。

```python
import json
from pathlib import Path
from music_core import MusicBridge, MusicCore

data = json.loads(Path("tests/fixtures/meter-only.fixture.json").read_text(encoding="utf-8"))
result = MusicBridge(MusicCore()).align_evidence(["concept:syncopation"], data)
print(result["alignment_status"], result["claim_conclusion"])
```

结果为 `partial not_assessed`。要判断这里是否有切分，还需核对实际重音与节拍的关系。

## 安装

下载对应的 wheel 后，在虚拟环境中运行以下命令。也可以直接使用上述源码命令。

```sh
python -m pip install --no-index --no-deps music_core-0.1.30a1-py3-none-any.whl
music-core search "减七和弦" --limit 2
```

## 与 Engine 配合

[Music Evidence Engine](https://github.com/ALittleLov/music-evidence-engine) 负责分析本地音频。Core 可选读入 Engine 0.1.6 的完整复音音符 JSON，格式为 `polyphonic-notes/v1`，算法为 `dettato-static8-hann-v1`。导入器单独保留跨边界的候选事件。音符仍是模型估计，不能根据槽位编号认定是哪件乐器演奏。详见[导入示例](README.md#optional-note-estimates)。

Core 可以独立使用，不自动调用 Engine。此版本没有 DSH 插件或安装器。

## 范围

当前快照含 67 条内部已审记录、1 条草稿和 36 条来源记录。默认检索隐藏草稿。严格检索可能漏掉相关记录，宽松检索也可能返回只在字面上相关的内容。

项目代码和知识包尚未附带许可协议。所引资料的权利说明见[来源清单](music_core/data/SOURCES.md)。
