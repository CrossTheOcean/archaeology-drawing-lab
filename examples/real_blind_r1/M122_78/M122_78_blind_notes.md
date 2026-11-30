# M122_78 真实器物盲测矢量线图 r1

## 1. 输入隔离

- 唯一图像输入：原照片 `version_id=c19b5e36-8ba1-40f0-b524-5fef786df853`；源文件 SHA-256 为 `1b430902f174841ab2bbde43ee67b8f40e01ec021ca4eb6035f1782d4f938831`。
- 唯一代码输入：通用代码包 `version_id=baaf8a14-8819-4599-b76d-959dd84f7bb7`。仅阅读 README、Scene JSON Schema 与 `src/archdraw`；包内合成样例及既有输出未用于绘图。
- 未读取人工线图、ground truth、配对图、其他样本或主会话内容；本稿未经过人工答案对照。
- 使用 `archdraw-lite` 环境和未修改的 `archdraw 0.1.0` 程序，依次执行 `validate`、`render --scale 1` 和 `check`。

## 2. 输出与结构

- [M122_78_scene_r1.json]({{artifact:e6c4aed9-dffc-4a28-bc6e-534482e74cef}})：可编辑 Scene JSON，含稳定元素 ID、来源哈希、考古图层、不确定性和待审状态。
- [M122_78_scene_r1.svg]({{artifact:9f3c79e5-ec9d-4809-b174-abe303a83c91}})：分层矢量主文件。
- [M122_78_scene_r1.png]({{artifact:29bc3749-d48b-4f1a-92ed-b9e24598f32a}})：白底渲染预览，1071×1600 px。
- [M122_78_qa_r1.json]({{artifact:fa142571-d342-48ab-826b-b13ee7761763}})：程序自动检查报告。

画布为 1071×1600 px，坐标直接对应原照片像素，原点位于左上角。共 21 个元素：`Profile` 4 个、`Detail` 1 个、`Decoration` 15 个、`Uncertain` 1 个；分为 4 个确定性图层。所有几何均为三次 Bézier 路径，未使用镜像补全。

## 3. 绘制范围与省略项

已描绘照片可见的左右外轮廓、圈足底线、外口沿与可见内口沿、颈部带线、肩部线痕、腹部线痕、圈足线痕，以及右腹部一个小型纵向特征的可见边界。

明确省略：

1. 不可见器内、背面、剖面、器壁厚度、物理尺寸、比例尺与隐藏附件。
2. 未添加对称轴、直径线或镜像半轮廓，避免将单张照片透视外形误作实测对称器形。
3. 颜色、光影、锈蚀、土沁、表面磨蚀和中央深色附着/损伤区域未作为纹饰描出。
4. 口沿与圈足缺损仅在外轮廓可见处作有限表达，未推测缺损前形，也未描绘剖面厚度。
5. 腹部主线在右侧小特征前停止，右侧短线单独记录，未推断被遮挡部分的连续性。

## 4. 不确定性与审批边界

- 肩部、腹部和圈足线痕存在磨损与断续，当前曲线是照片可见正面线痕的近似数字化，不代表完整环绕纹饰。
- 右腹部小特征以 `Uncertain` 图层和虚线闭合边界表达；其功能、材料边界及原始拓扑不明，未重建为耳、把手或其他附件。
- 口沿内缘仅表示照片中可见的口沿边界，不表示器内深度或器壁剖面。
- 所有元素均为 `review_status=pending`。
- Scene 1.0 没有顶层布尔型 `human_approved` 字段，且禁止额外字段；为不修改 Schema，在字符串元数据中记录 `human_approved=false`。未生成任何审批通过的 Revision。
- `scale_description=unknown`，物理宽高均为 `null`。

## 5. QA 结果

总体状态：**`manual_review`**。该状态不是自动考古审批，也不是结构检查失败。

| 检查项 | 状态 | 结果 |
|---|---|---|
| layers | pass | 4 个确定性图层，21 个元素 |
| canvas_bounds | pass | 所有几何坐标均在 1071×1600 画布内 |
| closure_inventory | pass | 3 个显式闭合元素；开放轮廓未自动闭合 |
| mirror_geometry | not_applicable | 未使用镜像几何 |
| svg_parse | pass | SVG XML 与 21 条 Bézier 路径解析成功 |
| png_render | pass | PNG 有效、非空，1071×1600 px |
| source_provenance | pass | 已记录原照片 SHA-256 |
| model_suggestions | manual_review | 全部元素仍为 pending，需要专家复核 |
| uncertainty | manual_review | 不确定区域保持显式标记 |
| measurement_accuracy | manual_review | 像素/矢量检查不能验证实测尺寸或比例 |
| archaeological_semantics | manual_review | 拓扑、完整性与制图规范需考古人员复核 |

另以未修改程序进行了同尺寸原图叠图检查，未重采样原图；该叠图只用于坐标检查，不作为考古正确性的证明。五个交付文件均为独立盲测 r1 初稿，冻结前未引入人工答案。
