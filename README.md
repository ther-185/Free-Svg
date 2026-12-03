# Free-Svg

<p align="center">
  <b>PNG 图示 → 可编辑 SVG → PowerPoint 原生形状 / Illustrator 路径</b><br>
  <sub>把位图里的线条、色块和文字，还原成可以继续编辑的矢量对象</sub>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-3DA639">
  <img alt="Offline" src="https://img.shields.io/badge/Runs-100%25%20Offline-6f42c1">
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-0078D6">
  <img alt="Output" src="https://img.shields.io/badge/Output-SVG%20%7C%20PPTX%20%7C%20AI-FF6F61">
  <img alt="Non-commercial" src="https://img.shields.io/badge/Use-Non--commercial-e05d44">
</p>

<p align="center">
  简体中文 · <a href="README.en.md">English</a>
</p>

> 💡 **一句话**：一个跑在本机、依赖就绪后完全离线的插图矢量化工具箱 —— 描摹、回填文字、导出可编辑 PPT，一条链路走完。

Free-Svg 可以把 PNG 图示描摹成可编辑 SVG，也能把 SVG 导出为 PowerPoint 原生形状或 Illustrator 路径。描摹时会从输入像素估计颜色、轮廓和共享边界；带孔的填充区域保留内外轮廓，相邻的同色细节可以归入同一个编辑组。需要可编辑文字时，可以用文本清单把标签回填到图中。

> 📌 下文命令中的 `<skill-dir>` 指包含 `SKILL.md` 的技能目录的绝对路径。输入与输出仍按当前工作目录解析，脚本本身可以从任意目录调用。

## ✨ 功能亮点

|      | 能力        | 说明                                                              |
| :--: | ----------- | ----------------------------------------------------------------- |
|  🎨  | 像素级描摹  | 从输入像素估计颜色、轮廓与共享边界，带孔区域保留内外轮廓          |
|  🧩  | 智能编辑组  | 相邻同色细节归入同一组，可整体移动、改色，也能单独选中子形状      |
|  🔤  | 文字回填    | 本地 OCR 或文本清单把标签还原成真正的文本对象，而不是描出来的几何 |
|  📊  | 原生 PPTX   | 编辑组写成 PowerPoint 原生形状组，生成文件无需启动 PowerPoint     |
| 🖋️ | Illustrator | 生成可回放的路径批处理，保留分组结构                              |
|  🔌  | 全离线      | 依赖就绪后本机运行，图片与文本不出网                              |

## 🙏 致谢与使用声明

Free-Svg 的流水线建立在一份公开的实现之上，起点是 [yrui-cmd/cell_su7](https://github.com/yrui-cmd/cell_su7)：**先记录每一段文字的内容与坐标，只清除文字、保留图形，核对无误后进入路径识别，最后按原图层级从后往前绘制，并把文字还原成可编辑对象**。这套「先记字、再去字、后描摹」的顺序，以及 `text-manifest.json` 的字段约定、PPT 与 Illustrator 共用同一套几何缓存、白板遮挡与重复路径的处理经验，本项目都直接受益于原作者公开的思路及实现方式。

| 项目   | 关系                                                                                                                           |
| ------ | ------------------------------------------------------------------------------------------------------------------------------ |
| 上游   | [yrui-cmd/cell_su7](https://github.com/yrui-cmd/cell_su7)（MIT）— 把原图重建为可编辑 PowerPoint / Illustrator 的完整流程与实现 |
| 本项目 | Free-Svg — 在这套流程上做离线化与工程化：本地描摹、本地 OCR、不调用付费接口，产物为 SVG / PPTX / AI                           |
| 边界   | Free-Svg 由本项目维护者独立维护；上游仓库的问题请回到上游反馈，本项目的问题也请不要记在原作者名下                              |

**⚖️ 效果说明**

> ⚠️ **坦白说**：Free-Svg 与上游不是同一套实现，而是同一思路下的另一条技术路线 —— **全离线**。本人能力有限，它的效果**并不能完全达到原作者的水平**，在个别图上会稍显逊色。

🙌 **欢迎对比**：遇到明显不如上游的样例，带一张输入图[开 issue](https://github.com/ther-185/Free-Svg/issues/new/choose) —— 这种对比是项目最需要的反馈。

> 💛 如果这套思路帮你省下了时间，也请去上游仓库点一个 ⭐。好的公开实现值得被更多人看到。

**📌 使用声明**

> 本项目为非盈利公益项目，严禁任何主体用于商业售卖、付费倒卖，仅供技术参考。转载、二次分发请注明出处，并保留本节致谢。

## 🚀 安装与首次运行

需要 Python 3.12 或更高版本，并带有 `venv` 模块。macOS 和 Linux 上若安装的是 `python3`，请改用该命令。作为技能安装时，把包含 `SKILL.md` 的整个目录命名为 `free-svg`，放进宿主扫描的技能目录，例如 Codex 项目的 `.agents/skills/free-svg/`、Claude Code 项目的 `.claude/skills/free-svg/`。详见[跨 Agent 安装与调用](docs/agent-compatibility.md)。

首次转换会自动安装依赖。同一用户的所有项目和技能副本共用一个运行环境：Windows 为 `%USERPROFILE%\.codex\venvs\free-svg`，macOS 和 Linux 为 `~/.codex/venvs/free-svg`。依赖就绪后，图像转换在本机离线运行。

```bash
python "<skill-dir>/scripts/local_runtime.py"
```

该命令会准备运行环境，并输出实际使用的解释器、OCR 工具和模型路径。离线安装时，设置 `PIP_NO_INDEX=1`，并把 `PIP_FIND_LINKS` 指向已有的 wheel 目录。

## 🔒 依赖锁定

`requirements.txt` 声明直接依赖，安装时以 `requirements.lock` 作为约束：锁文件中的每个版本都必须落在声明范围内。安装回执记录安装时的版本快照；安装过程和 `--status` 都会读取虚拟环境当前的分发包元数据。

```bash
python "<skill-dir>/scripts/local_runtime.py" --lock        # 打印根据当前环境生成的锁定内容
python "<skill-dir>/scripts/local_runtime.py" --lock-write  # 刷新 requirements.lock
```

维护锁文件时，先在一个专用的 `FREE_SVG_HOME` 下准备满足新声明的环境，再运行上面的命令。`--lock` 只打印，`--lock-write` 只替换锁文件；两者都会读取该环境，即使旧锁已经过期，且都不会安装依赖。出现缺包、版本不兼容或分发包元数据重复时，命令会报错并保留原锁。

## 🩺 只读检查与存储位置

```bash
python "<skill-dir>/scripts/local_runtime.py" --status
```

只读检查不创建目录、不运行 pip，也不获取锁，会输出 `ready`、`environment_ready`、`tools_ready`、`pins_match`、`packages` 等字段。

如果部署需要使用其他存储位置，请在所有共用该环境的进程中，把 `FREE_SVG_HOME` 设为同一个绝对路径；该根目录下包含 `venvs/free-svg` 和 `skill-runtimes/free-svg`。值两端的引号和 `~` 简写会自动展开，相对路径会直接报错。环境预配置完成后，设置 `FREE_SVG_NO_SETUP=1`，转换便只使用现有环境；准备不完整时会直接给出诊断。

## ⚡ 快速开始

在任意工作目录运行以下示例：依次描摹随附的 PNG、检查 SVG 结构、导出可编辑演示文稿。

```bash
python "<skill-dir>/scripts/free-svg.py" "<skill-dir>/examples/selftest/figure.png" out/figure.svg
python "<skill-dir>/scripts/validate_vector_svg.py" --svg out/figure.svg --report out/svg-report.json
python "<skill-dir>/scripts/run_from_svg.py" --input-svg out/figure.svg --output-root out/pptx
```

首次使用空输出目录时，会得到 `out/figure.svg` 和 `out/pptx/figure1/figure1.pptx`。生成 PPTX 无需启动 PowerPoint。符合条件的 SVG 编辑组会写成原生形状组，可以整体移动、改色，也可以单独选中其中的子形状。

| 产物                              | 内容                               |
| --------------------------------- | ---------------------------------- |
| `out/figure.svg`                | 可编辑矢量图，几何、分组与颜色都在 |
| `out/pptx/figure1/figure1.pptx` | PowerPoint 原生形状演示文稿        |

## 🎛️ 描摹选项

| 选项                                                          | 用途                                                                                     |
| ------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `--quality style`                                           | 默认预设，自动估计轮廓与调色板预算。其他预设为 `balanced`、`compact`、`fidelity`。 |
| `--colors N`、`--faces N`                                 | 设置调色板预算和填充区域的裁剪目标。恢复细节后，实际填充区域的数量可能变化。             |
| `--separate-fills`                                          | 保留可单独选中的拟合填充区域，跳过最后的编辑分组与合并。                                 |
| `--canvas auto`、`--canvas work` 或 `--canvas 1200x800` | 使用自动画布、工作画布或指定宽高。`--work-pixels N` 可单独限制描摹分辨率。             |
| `--native-gradients`                                        | 允许拟合 SVG 渐变。需要导出原生 PowerPoint 或 Illustrator 对象时，请使用默认的平涂模式。 |

批量处理时，输入和输出都传入目录，例如 `python "<skill-dir>/scripts/free-svg.py" "<skill-dir>/examples/selftest" out/batch`。程序会读取输入目录第一层的 PNG，并为每张图写出同名 SVG。处理单个文件时，也可以用 `<skill-dir>/scripts/vectorize_png.py` 或 Windows 的 `<skill-dir>/scripts/vectorize-png.ps1` 一次完成描摹和校验。[完整描摹选项](docs/tracer.md)

## 🔤 恢复可编辑文字

如果只有带文字的原图，可以用本地 OCR 一次生成去字副本、文本清单、带文字的 SVG 和 PPTX。RapidOCR 和 ONNX Runtime 共用同一个虚拟环境；工具入口、模型和缓存保存在所选根目录的 `skill-runtimes/free-svg/` 下，切换工作目录后仍可离线复用。Windows PowerShell 入口使用 `-Ocr`。

```bash
python "<skill-dir>/scripts/run_from_image.py" --ocr --input-image input.png --output-root out/labeled
```

可以先运行 `python "<skill-dir>/scripts/prepare_ocr.py" --input-image input.png --output-dir out/review` 检查识别结果。对照原图核对上下标、希腊字母等科学标注和漏识文字后，用 `--reviewed-ocr out/review/text-manifest.json` 代替 `--ocr` 重新导出。如果使用单独的去字图，请沿用下面的文本清单流程。

使用去字 PNG，并按原图坐标提供每个标签的内容和基线位置。以下示例回填 `Control` 和 `Treated`，并把它们导出为 PowerPoint 文本框。

```bash
python "<skill-dir>/scripts/run_from_image.py" --input-image "<skill-dir>/examples/selftest/figure.png" --text-manifest "<skill-dir>/examples/selftest/text.json" --output-root out/labeled
```

任务目录 `figureN/` 中的 `figureN-vector.svg` 保存原始描摹几何，`figureN.svg` 包含回填后的文字，`figureN.pptx` 是可编辑演示文稿。已有 SVG 时，也可以单独运行 `<skill-dir>/scripts/merge_live_text.py`。PNG 中已有的文字默认会被描摹成几何形状。[文本清单与坐标](references/text-workflow.md)

## 🖋️ Illustrator

以下命令只准备几何缓存并检查批次。需要实际绘制时，在 Windows 或 macOS 上打开 Illustrator 和目标文档，去掉 `--dry-run` 后执行。普通软蒙版、滤镜和 SVG 渐变需要先转换为后端支持的几何图形。[导出方式与支持范围](references/backends.md)

```bash
python "<skill-dir>/scripts/run_illustrator.py" --input-svg out/figure.svg --output-root out/illustrator --job-name figure1 --dry-run
```

## 🧪 开发与测试

```bash
python "<skill-dir>/scripts/local_runtime.py" -- -m unittest discover -s "<skill-dir>/tests" -v
```

## 📚 文档导航

| 文档                                              | 内容                                        |
| ------------------------------------------------- | ------------------------------------------- |
| [跨 Agent 安装与调用](docs/agent-compatibility.md) | 在 Codex / Claude Code 等宿主里作为技能安装 |
| [完整描摹选项](docs/tracer.md)                     | 预设、调色板预算与画布控制                  |
| [文本清单与坐标](references/text-workflow.md)      | 标签回填时的坐标与基线约定                  |
| [导出方式与支持范围](references/backends.md)       | PowerPoint 与 Illustrator 后端的边界        |
| [SVG 转 Office](docs/svg-to-office.md)             | 把已有 SVG 导入演示文稿                     |
| [示例验证](docs/selftest.md)                       | 随附样例的端到端结果                        |

---

<p align="center">
  <sub>MIT Licensed · 非盈利公益项目 · 思路与实现源自 <a href="https://github.com/yrui-cmd/cell_su7">cell_su7</a></sub>
</p>

<p align="center">
  <a href="LICENSE">MIT 许可证</a> · <a href="README.en.md">English</a> · <a href="#free-svg">回到顶部</a>
</p>
