# 考古器物分层 SVG 参考设计笔记

## 1. 范围、证据等级与使用边界

本笔记服务于第一阶段“归档与解析参考资料”，不包含主程序实现，也不把参考项目的输出视为考古学正确性的证明。所有路径均相对于项目根目录 `archaeology-drawing-lab/`。

证据等级分为：

- **A：本地完整源码快照已核验**。PyPotteryTrace、sherdtool、ai-field-archaeology-mapping、star-vector、diffvg；提交哈希见 `external/repository_manifest.json`。
- **B：完整仓库未取得，但远程 HEAD、README、许可证和指定关键源码已核验**。SVGenius；其关键评测源码在 `external/_readme/SVGenius_src/`，文件树在 `external/_readme/_svgenius_tree.json`。
- **C：仅远程 HEAD、README、许可证或部分未验证文件可用**。PyPotteryInk、DACORD、vtracer、PaintTransformer、LearningToPaint、stylized-neural-painting。相关设计只按 README 提炼，不声称阅读了完整实现。

共同边界：未安装模型依赖，未下载 Hugging Face、Google Drive 等外部模型权重，未修改参考项目源码。完整与失败状态不能混用；vtracer 和 stylized-neural-painting 的部分目录不是可复现的完整快照。

## 2. PyPotteryTrace：考古语义、镜像和 SVG 导出

### 2.1 类别定义与图层语义

核心文件：`external/PyPotteryTrace/interactive_app/vectorization_handler.py`。

`VectorizationHandler.CATEGORIES`（65–132 行）定义了 11 个类别：

| 类别 | 语义与当前样式 | 可复用方式 |
|---|---|---|
| `Profile` | 器物剖面，黑色 1.5 px，无填充 | 原始半剖面或外轮廓，保留来源几何 |
| `Profile_Mirrored` | 镜像剖面，黑色 1.5 px | 与原始半剖面分层，避免无法区分实测与派生 |
| `Symmetry_Line` | 旋转/对称轴，0.5 px | 独立构造线图层，不与器物轮廓合并 |
| `Diameter` | 水平径线，0.8 px | 独立构造线，记录轴点与径向位置 |
| `Application` | 附加构件，1.2 px | 流、嘴等附加部分 |
| `Handle` | 把手及附件，1.0 px | 与器身主轮廓分开编辑 |
| `Prospectus` | 正视图，1.0 px | 多视图各自成层，共享同一器物 ID |
| `Decoration` | 彩绘装饰，0.5 px，黑色填充 | 装饰几何与轮廓样式分离 |
| `Running_Element` | 连续纹饰/连接元素，1.0 px | 保存与剖面的连接关系 |
| `Running_Element_Mirrored` | 镜像连续元素，1.0 px | 明确派生关系 |
| `Detail` | 细节或注记，0.8 px | 作为兜底类别，但导入时应拒绝未知类别静默落入此层 |

建议主程序采用**稳定类别注册表 + 显式 z-order + 每元素唯一 ID**。不要依赖字典插入顺序决定印刷层序。数据模型至少区分：语义类别、几何、样式、来源、派生关系、可见性和人工复核状态。实测轮廓、镜像派生轮廓、生成式建议几何不得共用无法区分的来源字段。

### 2.2 可复用接口

以下接口可作为主程序的适配器设计参考，而不是直接照搬其依赖和副作用：

- `mask_to_contours()`：`interactive_app/vectorization_handler.py:138`，掩膜转轮廓。
- `vectorize_from_png()`：同文件 242 行，PNG 与类别到矢量元素的入口。
- `vectorize_from_vertices()`：同文件 344 行，手工顶点入口；对主程序更重要，因为可以绕开 SAM2，直接接受大模型或人工给出的参数化几何。
- `create_mirrored_profile_svg()`：同文件 1019 行，镜像数值路径并输出 SVG。
- `create_symmetry_line_svg()` / `create_diameter_line_svg()`：同文件 1122 / 1157 行，构造线作为独立几何生成。
- `merge_profile_with_running_element()` / `extend_running_element_to_profile()`：同文件 1194 / 1311 行，处理纹饰与剖面连接。
- `mirror_profile()`：同文件 1401 行，以 `center_x` 为轴镜像已有元素。
- `export_unified_svg()`：同文件 1603–1790 行，将矢量和栅格元素按类别组织为 `layer_<category>`，保留 `viewBox`，可扩大镜像后的画布而不拉伸背景。
- `interactive_app/project_manager.py:19–87`：项目目录、参数和工作流状态的持久化结构，可借鉴“原图、标注、矢量、导出、训练数据分离”的思想。

推荐主程序接口保持纯数据流：

```text
Scene + LayerSpec -> Layer
Scene -> deterministic SVG
SVG -> rendered PNG + render log
(Scene, SVG, PNG, reference) -> structured QA report
QA report + revision policy -> new Scene revision
```

### 2.3 镜像与旋转轴

数值镜像的核心是 `x' = 2 * center_x - x`，见 `create_mirrored_profile_svg()` 的 1043–1045 行。建议：

1. 在数值坐标中先完成镜像，再对原侧和镜像侧执行一致的简化与平滑，确保节点对称。
2. 对称轴使用明确的坐标系、单位和 `center_x`，不要只存一条屏幕线。
3. 构造线独立于器物类别；镜像几何记录 `derived_from`、`transform` 和源版本哈希。
4. 导出前检查镜像后的包围盒，必要时扩展 `viewBox`；背景参考图仍使用原始宽高，不随画布拉伸。
5. 将“旋转对称”与“左右镜像”区分：前者是器物构造假设，后者是制图操作，不能把视觉对称当作缺失部分的实测证据。

### 2.4 路径简化和平滑

- `external/PyPotteryTrace/archaeological_vectorizer.py:1265–1351` 的 `save_classified_svg()` 对每条路径调用 `rdp(path_pixels, epsilon=epsilon)`；`epsilon` 是源图像像素尺度的容差。
- 同文件 489–589 行实现二次/三次 Bézier 平滑；三次曲线使用 Catmull–Rom 切线，`tension = smoothing_factor * 0.5`。
- 同文件 1305–1327 行仅在首尾距离小于 2 px 时追加 `Z`，避免误闭合开放剖面。
- `external/PyPotteryTrace/path_tracer.py:64` 起为骨架路径追踪；196 行提取主路径，279 行按容差去重，328 行使用滑动平均平滑。
- 数学说明见 `external/PyPotteryTrace/vectorization_pipeline_math.md:64–131`。

主程序应将以下参数写入每轮清单：`epsilon`、坐标单位、平滑方法、`smoothing_factor`、闭合阈值、输入几何哈希和输出几何哈希。闭合阈值应使用坐标单位或相对尺寸，而不是无条件复制 2 px。构造轴线和径线不应经过轮廓简化。

### 2.5 不建议照搬的部分

- `_mirror_svg_path()`（`vectorization_handler.py:1430–1456`）用正则匹配“非负数字 + 逗号”修改 x 坐标；源码自身也注明生产环境应使用正式 SVG path parser。它不能可靠覆盖负数、科学计数法、相对命令、弧线和全部命令参数。主程序应在结构化几何上变换，或使用完整路径解析器。
- `mirror_profile()` 会直接 `extend` 输入元素的 `paths`；重复调用可能重复追加镜像路径。主程序应返回新对象并做幂等测试。
- `export_unified_svg()` 优先从中间 SVG 只提取 `<path>`，可能遗漏其他图元、组变换和原始属性；栅格 base64 也可能掩盖“矢量输出其实不完整”的问题。导出检查应统计全部图元类型并区分矢量层与参考栅格层。
- `archaeological_vectorizer.py:1348–1349` 明确说明该旧导出路径不保存 decoration，仅保存 lines 和 points；不能把它当作完整考古图导出器。
- 点状元素在旧导出中使用红色调试样式；主程序应由出版样式表统一控制，而非继承调试色。
- `ProjectManager` 的状态目录值得借鉴，但主程序还需增加输入/输出哈希、模型与提示版本、修订轮次和人工签核，不能只依赖时间戳和计数。

许可证：本地 `external/PyPotteryTrace/LICENSE` 为 Apache-2.0。复用代码时保留许可证、版权与适用声明，并标注修改；只借鉴概念也应保留来源说明。

## 3. SVGenius：任务、复杂度和指标组织

### 3.1 任务组织

证据：`external/_readme/SVGenius.md`、`external/_readme/_svgenius_tree.json` 和 `external/_readme/SVGenius_src/`。完整仓库未取得，因此以下是**指定远程文件的核验结果**，不是全仓审计。

README 将评测组织为三个维度：

1. **Understanding**：感知和语义问答。
2. **Editing**：bug fixing、code optimization、style editing。
3. **Generation**：text-to-SVG、image-to-SVG、style transfer。

总计 8 个任务类别、18 个指标、24 个应用领域，并按 Easy / Medium / Hard 分层。文件树显示任务数据按维度、任务和复杂度拆成 JSON，例如：

- `src/tasks/understanding/{easy,medium,hard}_generation_results.json`
- `src/tasks/editing/bug_fixion/`（目录名在树中确实如此拼写）
- `src/tasks/editing/code_optimization/`
- `src/tasks/editing/style_editing/`
- `src/tasks/generation/{multimodel_svg,style_trans,text_svg}/`

主程序可复用“任务卡”结构：`sample_id`、`task_family`、`domain`、`complexity`、`source`、`reference`、`generation`、`revision`、`metrics`、`verdict`。导入 SVGenius 数据时不能静默修正 `bug_fixion` 与代码目录 `bug_fixing` 的命名差异，应维护显式映射。

### 3.2 指标接口与分层

- `src/metrics/base_metric.py` 定义 `BaseMetric.calculate_score(batch)`，批次字段包括 `gt_im`、`gen_im`、`gt_svg`、`gen_svg`、`caption`。
- `src/metrics/merge_metrics.py` 的 `SVGMetrics` 用配置开关组合 LPIPS、SSIM、FID、CLIPScore、DinoScore、AestheticScore、MSE、HPSv2，并返回平均分与逐样本结果。
- `src/generation/image2svg/set_metric.py` 同时运行路径级评测和图像级 LPIPS / SSIM / DinoScore / MSE；FID 单独按批次计算，样本数不足 2 时不算。
- `src/generation/text2svg/set_metrics.py` 使用 CLIPScore、AestheticScore、HPSv2，并计算参考与生成的相对 CLIP 指标。
- `src/metrics/pss/path_iou.py` 将路径分别栅格化，以 Hungarian 匹配寻找路径对应关系，再按路径面积加权 IoU；结果还包括路径数、匹配对和逐对 IoU。
- `src/understanding/evaluation_fix.py` 汇总总体准确率和按 `question_key` 分类的准确率。
- `src/editing/bug_fixing/set_metric.py` 输出修复准确率、修改幅度、耗时、字符差异等。

对考古线图的直接启示是：**结构指标、渲染指标、语义/人工审核必须分层**。第一阶段主流程可先做无重型依赖的检查：

- SVG/XML 可解析、图元有限坐标、ID 唯一、类别层齐全、层序确定；
- 镜像对称误差、轴线位置、轮廓闭合状态、路径/节点数、画布包围盒；
- SVG 能实际渲染，渲染非空，尺寸和 DPI 符合声明；
- 与参考图的 MSE/SSIM 或差异热区只作为辅助；
- 每轮输出 `pass / fail / manual_review / not_applicable`，不能用单一像素分数自动批准考古几何。

### 3.3 不建议照搬的部分

- 默认启用 LPIPS、FID、CLIP、DINO、HPSv2 会引入模型权重和较高计算成本，不符合当前 16 GB、无 GPU 的第一阶段约束。先保留统一指标接口，按任务启用轻量实现。
- FID 不适合作为单张器物图的修订判据；小批次也不稳定。
- `BaseMetric.calculate_score()` 在没有有效值时只返回 `nan`，而其他分支返回 `(score, values)`，调用方解包时可能出错；新接口应始终返回一致的结果对象。
- `merge_metrics.py` 在指标跳过异常值后，按原批次索引写回逐样本结果，存在错位风险；新实现应始终按稳定 `sample_id` 关联。
- `path_iou.py` 只直接读取 `<path>`，且两套路径渲染共用一侧 `viewBox` 的情形需要额外审查；组变换、非 path 图元和坐标归一化不能被忽略。
- bug fixing 将字符串相似度不足 1 的结果直接判为 0，适合严格修复任务，不适合作为考古图形的唯一质量判据。结构等价应通过规范几何比较，而不是去空白后的字符串比较。

许可证：远程 HEAD 的 LICENSE 为 Apache-2.0，归档于 `external/_licenses/SVGenius-LICENSE`。

## 4. sherdtool：拟合状态、再渲染和质量控制

核心文件：`external/sherdtool/sherdtool.py`。

- `process_one()`（3981 行起）串联单位、轴向拟合、测量、质量分级、截面和出图。
- `_fit.json` 在 4381–4392 行写出，包含 `axis_dir`、`axis_point`、`profile_h`、`profile_r`、`rim_diameter`、`max_diameter`、`unit`、`section_azimuth_deg`。
- 该 JSON 将**收敛后的轴和剖面**与图版样式分离，可支持不重新拟合的批量再渲染；这是主程序“几何场景文件与 SVG 样式文件分离”的直接参考。
- 4349–4357 行以 `fit_residual_rmse / rim_radius` 为无量纲质量量：`resid_rel < 0.05` 且保存弧长大于 30°为 `good`，`< 0.15` 为 `warn`，否则为 `bad`。
- `README.md:109–128` 的 `summary.csv` 还记录源路径、单位、网格规模、包围盒、轴、测量值、残差、质量和警告。

可复用设计：显式单位、轴向、剖面数组、残差、质量等级、警告列表和人工调整入口；每轮保留可重放的拟合状态。需要扩展 `_fit.json`，加入源文件哈希、算法/参数版本、质量等级和人工复核，因为当前拟合 JSON 并未包含全部质控上下文。

不建议照搬：自动轴向和自动单位可能失败；`form_class` 等自动形态分类不能作为考古类型学结论。无口沿、薄碎片、非流形网格和双面壁厚均需人工复核。许可证为 MIT，见 `external/sherdtool/LICENSE`。

## 5. ai-field-archaeology-mapping：来源追踪和规范审计

### 5.1 证据与清单

关键文件：

- `external/ai-field-archaeology-mapping/skills/ai-field-archaeology-mapping/SKILL.md`
- `.../scripts/extract_archaeological_line_art.py`
- `.../scripts/make_wwt0035_plate.py`
- `.../scripts/audit_wwt0035.py`
- `.../references/wwt-0035-compliance.md`
- `.../references/metadata-example.json`

`extract_archaeological_line_art.py:175–207` 的清单结构值得直接复用：源路径、源 SHA-256、原始/EXIF 校正后的像素、DPI、声明裁切、处理参数、每个输出的路径/SHA-256/字节数，以及“不生成新几何或文字”的完整性说明。

主程序的每轮修订清单应在此基础上增加：`scene_revision`、父版本哈希、模型与运行参数、提示或指令哈希、绘制代码提交、渲染器版本、自动检查发现、人工处理记录和批准状态。原图和每轮场景均不可就地覆盖。

### 5.2 审计状态与证据边界

`audit_wwt0035.py:290–331` 将测量准确性、线型语义、印刷线宽/间隙、标题图例布局、源到输出几何保真列为 `manual_review`。任一 `fail` 则总体失败；存在 `manual_review` 则总体不能标为全通过。

主程序应沿用四态：`pass / fail / manual_review / not_applicable`，并为每项保存证据、检查器版本和适用的规范条款。`not_applicable` 必须写明理由。

尤其需要保留以下边界：

- 图像修复、自动描线或生成式绘图不能替代实测测绘。
- 生成式图像只能标记为 `AI-preview-not-for-measurement`，除非有实测几何与专业复核支持其正式用途。
- 未知元数据写 `unknown`，不虚构图号、地点、比例、作者、坐标或方向。
- 规范清单是实现辅助，不是标准原文；仓库未附标准 PDF，不能仅凭脚本宣称完全符合 WW/T 0035-2012。
- 正式交付需整页与局部放大渲染检查；自动指标不能验证考古意义、拓扑和测量准确性。

许可证为 MIT，见本地 LICENSE；考古原图、用户资料和标准原文的权利不因代码许可证而改变。

## 6. 其他项目的可复用设计

### PyPotteryInk（证据等级 C）

`external/_readme/PyPotteryInk.md` 显示：保留预处理原图；按参数组合分目录输出；内容去重；记录运行参数、失败项和历史；云端与本地流程分离。可借鉴“每个参数组合独立结果目录 + 运行历史 + 不覆盖其他设置”的修订管理。未下载其约 38 MB 模型。未发表图纸不应默认发送到第三方云模型。LICENSE 为 Apache-2.0；README 另指出 img2img-turbo 的 MIT 许可和署名要求。

### StarVector（证据等级 A）

`external/star-vector/README.md` 提供 `generate_im2svg()` 后接 `process_and_rasterize_svg()` 的“生成 SVG—立即栅格化”模式，可借鉴为主程序每轮自检闭环。README 同时说明模型不适用于自然图像，且需要较大模型/GPU；本阶段只借鉴接口和 SVG-Bench 的任务划分，不引入模型依赖。许可证为 Apache-2.0。

### diffvg（证据等级 A）

`external/diffvg/README.md` 展示以图像损失优化 SVG 参数的接口。后续可将可微渲染作为受约束微调选项，但考古实测轮廓、尺寸和拓扑必须设置硬约束，不能仅因像素损失下降就改变。当前主机无 GPU，第一阶段不安装。其 `.gitmodules` 因主机安全边界未写入，外部子模块未归档；不能把当前工作树当作完整构建环境。主 LICENSE 为 Apache-2.0，第三方子模块许可需另行核查。

### vtracer（证据等级 C）

`external/_readme/vtracer.md` 描述了可配置的分段、曲线拟合、颜色拟合和输出优化阶段，以及 `Config...to_svg()`、`--simplify`、`--path-precision`、二值/自适应阈值等接口。后续若单独安装轻量版本，可作为传统矢量化基线，与分层生成结果比较路径数、渲染保真和人工修订量。当前只有未验证的部分目录，不能视为源码已完整归档。远程 LICENSE 为 MIT。

### PaintTransformer、LearningToPaint、stylized-neural-painting（证据等级 C）

三者 README 均支持“参数化笔触序列 + 渐进/迭代渲染”的虚拟画笔思路：

- PaintTransformer 以前馈方式预测笔触，并有串行低显存与并行渲染之分；arXiv ID 来自 README。
- LearningToPaint 以神经渲染器和模型式强化学习规划笔触，可借鉴动作空间与状态分离，不引入其训练流程。
- Stylized Neural Painting 输出可再渲染的笔触参数，并支持渐进渲染和风格迁移；可借鉴“参数文件是中间成果”的设计，但艺术风格相似度不等于考古保真。

不建议把它们的自然图像/艺术笔触目标直接用于器物线图；主程序应将笔触限制在可解释的图层和考古样式内。未下载任何预训练渲染器或 actor。PaintTransformer 为 Apache-2.0，LearningToPaint 为 MIT。Stylized Neural Painting 的远程 LICENSE 是 CC0-1.0，但 README 声明 CC-BY-NC-SA-4.0，**两者冲突，复用前必须向权利方核实**；其 Sinkhorn 代码另有第三方来源。

### DACORD（证据等级 C）

远程 README 仅有项目名称和“Computer-Assisted Drawing of Archaeological Pottery”。没有足够依据提炼实现接口或许可证；不做推断。

## 7. 建议主流程的最小架构

1. **Scene / Layer 数据模型**：类别、几何、样式、单位、来源、派生变换、复核状态；JSON 可往返序列化。
2. **确定性 SVG 序列化器**：显式层序、稳定 ID、统一 `viewBox`、完整图元支持、相同样例输出哈希可复现。
3. **参数化画笔适配器**：大模型只产生结构化 LayerSpec/StrokeSpec，不直接拼接不可检查的 SVG 字符串。
4. **本地渲染器**：每轮 SVG 生成 PNG，保存渲染日志、整页预览和差异裁片。
5. **轻量 QA 检查器**：结构、几何、来源、渲染四类报告，统一四态结论。
6. **修订控制器**：每轮创建新 Scene 和清单；结构错误优先于视觉错误；达到轮次上限或仍有 `manual_review` 时停止自动批准。
7. **证据与许可层**：记录输入/输出哈希、代码和模型版本、第三方许可；实测几何和生成建议几何始终可区分。

建议第一批测试：镜像坐标与节点对称、重复镜像幂等、RDP 容差、开放/闭合路径、负坐标和相对 SVG 命令、未知类别拒绝、ID 唯一、层序稳定、JSON 往返、空渲染检测、SVG 全部图元计数、清单哈希、人工复核状态传播。后续人工线图对比应报告逐样本结果和失败样例，不只报告平均相似度。
