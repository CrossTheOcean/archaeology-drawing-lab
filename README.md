# archaeology-drawing-lab

面向考古器物线图的**分层 SVG、渲染检查与结构化多轮修订**实验项目。

本项目把大模型与 Python 分工：大模型负责理解图像、规划图形和提出修订；Python 负责确定性绘制、渲染、规则检查、叠图、版本保存。模型不能执行任意绘图代码，也不能用像素相似度替代考古专业审核。

## 当前状态

- `archdraw 0.1.0` 已在 `archdraw-lite`（Python 3.13）环境运行；
- 合成陶器已经完成 r1 → r2 → r3 两轮修订；
- 自动化测试：**10 项通过**；
- 输出包括分层 SVG、白底 PNG、QA、叠图和逐轮 manifest；
- Kimi 适配器仅完成配置与模拟测试，**尚未实际调用外部 API**；
- 已完成五件真实陶瓷器的单照片盲测 r1，脱敏派生结果位于 `examples/real_blind_r1/`；这些结果是照片可见结构初稿，不是完整剖面线图，尚未完成专家定量评价；
- 原始器物照片、人工线图、论文稿件和第三方 PDF 不在本仓库中。

## 目录

```text
archaeology-drawing-lab/
├── src/archdraw/       # 主程序
├── configs/            # Scene JSON Schema
├── scripts/            # 免安装 CLI 与合成样例生成器
├── tests/              # 自动化测试
├── samples/synthetic/  # 合成器物初稿和修订指令
├── samples/output/     # 多轮 SVG、PNG、QA、叠图和 manifest
├── examples/           # 脱敏真实盲测结果、汇总与评价模板
└── docs/               # 架构、设计笔记、环境和测试记录
```

## 1. 环境与运行

当前已配置的环境名为 `archdraw-lite`。在项目根目录可直接运行：

```bash
python scripts/archdraw_cli.py --help
pytest
```

该启动器自动把 `src` 加入模块搜索路径，不要求安装本包。重新生成合成输入：

```bash
python scripts/create_synthetic_sample.py
```

此命令会重建合成测试输入；正式版本化输出由 CLI 写入新目录，不会主动覆盖已有版本。

## 2. 五个核心命令

### 2.1 校验场景

```bash
python scripts/archdraw_cli.py validate samples/synthetic/scene_r1.json
```

同时导出当前 Scene JSON Schema：

```bash
python scripts/archdraw_cli.py validate samples/synthetic/scene_r1.json \
  --export-schema configs/scene.schema.json
```

### 2.2 渲染 SVG 与 PNG

```bash
python scripts/archdraw_cli.py render samples/synthetic/scene_r1.json \
  --svg output/vessel.svg --png output/vessel.png --scale 2 \
  --manifest output/manifest.json
```

`--scale 2` 在 600 × 600 的画布上生成 1200 × 1200 PNG；SVG 始终是矢量主文件。

### 2.3 运行检查

```bash
python scripts/archdraw_cli.py check samples/synthetic/scene_r1.json \
  --svg output/vessel.svg --png output/vessel.png \
  --report-json output/qa.json --report-text output/qa.txt
```

检查项采用四态：

- `pass`：自动规则通过；
- `fail`：存在明确的格式、坐标、镜像或渲染错误；
- `manual_review`：必须人工判断；
- `not_applicable`：检查项不适用。

测量准确性、考古语义和补绘合理性始终需要人工复核。因此，真实绘图通常不会因为自动检查完成就变成 `pass`。

### 2.4 原图叠图

```bash
python scripts/archdraw_cli.py overlay reference.png output/vessel.png \
  --overlay output/overlay.png --side-by-side output/side_by_side.png \
  --metrics output/comparison.json
```

尺寸不同时默认重采样参考图并在 metrics 中记录；`--no-resample` 可改为直接拒绝。MSE 与变化像素比例只是辅助诊断，不能作为考古正确性的证明。

### 2.5 应用一轮修订

```bash
python scripts/archdraw_cli.py iterate \
  samples/synthetic/scene_r1.json \
  samples/synthetic/revision_r1_to_r2.json \
  --output-dir output/round2 --scale 2
```

输出新版 scene、SVG、PNG、QA 和 manifest。已有版本文件存在时命令返回输入错误，不覆盖旧版本。

## 3. 场景与修订格式

`configs/scene.schema.json` 是机器可读的约束定义。场景主要字段：

- `scene_id / scene_revision / parent_revision`：版本与父版本；
- `canvas`：宽高、坐标单位、DPI、物理尺寸与比例说明；
- `source`：来源 URI、SHA-256 和证据类型；
- `layers`：考古类别、明确 `z_order`、样式和可见性；
- `elements`：稳定 ID、结构化几何、来源、派生关系、不确定性及复核状态。

内置类别包括 Profile、Profile_Mirrored、Symmetry_Line、Diameter、Application、Handle、Prospectus、Decoration、Running_Element、Running_Element_Mirrored、Detail、Uncertain。未知类别会被拒绝。

几何仅允许点、线、折线/多边形和三次 Bézier。修订仅允许：

- `translate`；
- `update_geometry`；
- `add_element`；
- `set_visibility`；
- `update_style`。

修订按稳定元素 ID 执行，拒绝未知 ID、重复 ID、错误父版本和额外字段。模型返回的是数据，不是可执行 Python。

## 4. Kimi 配置

适配器使用 OpenAI-compatible chat completions 请求结构。只有以下三个环境变量：

```text
KIMI_API_KEY
KIMI_BASE_URL
KIMI_MODEL
```

API 地址和模型名称必须来自当前官方文档，项目不猜测默认值。密钥只从运行环境读取，不写入场景、日志或 manifest，也不要直接粘贴在聊天或项目文件中。

未配置时，使用人工编写的 revision JSON 完成离线迭代。当前仅对请求构造、图像 base64 和响应 JSON 解析进行了模拟测试；尚未验证具体 Kimi 服务的多模态兼容性。

## 5. 真实器物实验需要的最小材料

建议为每件器物建立独立目录：

```text
data/<sample_id>/
├── original.png 或 original.tif
├── manual_drawing.png / .svg / .pdf
├── measurements.json 或 measurements.csv
└── notes.md
```

至少包含清晰原图和人工线图。若要进行尺寸验证，还需实测尺寸、比例尺、旋转轴或三维测量数据。未发表材料在发送到任何云端模型前，应先确认项目的数据权限。

## 6. 参考项目的作用

- **PyPotteryTrace**：考古类别、镜像轴、分层 SVG 和交互项目结构；
- **PyPotteryInk**：正式考古 AI 绘图论文与扩散模型对照；
- **SVGenius**：理解—编辑—生成任务与指标组织；
- **sherdtool**：几何拟合状态、质量控制和可重放 JSON；
- **ai-field-archaeology-mapping**：来源哈希、规范审计和人工复核边界；
- **StarVector**：生成 SVG 后立即栅格化的接口思想；
- **diffvg / PaintTransformer 等**：后续可选优化和虚拟画笔研究，不是当前依赖。

参考资源获取状态见 `docs/archive_recovery.md`；不得把仅有元数据的项目当作完整源码。

## 7. 验证与边界

运行：

```bash
pytest
```

当前结果为 `10 passed`。环境版本见 `docs/environment.txt`，原始输出见 `docs/pytest_output.txt`。

本项目当前是经过合成样例验证的软件原型，不是考古自动制图结论。下一阶段需要真实器物、Kimi API、人工线图对照和考古专家复核。

## 许可证

原创代码、文档与合成样例采用 [MITNC-1.0（MIT + NO CLAUDE）](LICENSE)。第三方作品以及权利尚未明确的真实样件衍生材料不在本次许可授权范围内，详见 [NOTICE.md](NOTICE.md)。
