# 实现与测试记录

## 实现

- 包：`archdraw 0.1.0`，src-layout；环境：`archdraw-lite`。
- 免安装入口：`python scripts/archdraw_cli.py`。
- 中性格式：Pydantic + `configs/scene.schema.json`。
- 主流程：Scene → 分层 SVG → 白底 PNG → 四态 QA → Revision → 新版本与 manifest。
- Kimi：仅环境变量配置和模拟响应测试；未进行真实 API 调用。

## 合成样例验收

最终输出：`samples/output/verified/`。第三轮修订明确为 `author=test`、`human_approved=false`，不代表真实人工签核。

- r1：600 × 600 画布按 scale=2 渲染为 1200 × 1200、300 DPI PNG；11 项 QA，整体 `manual_review`。
- r2：两条颈部纹饰下移 10 px，父版本为 r1。
- r3：隐藏合成不确定区域，父版本为 r2。
- r3 与合成参考图比较：参考图重采样；MSE（0–1 通道）`0.007949365302920341`；阈值 0.04 的变化像素比例 `0.016893055555555557`。

该差异仅用于诊断。初版透明背景问题已修复，最终 PNG 背景为白色，空白场景会触发渲染错误。

## 自动化测试

命令：`pytest`。最终复核结果：`10 passed in 0.45s`。

覆盖：确定性 SVG、镜像不修改输入、版本父链、未知类别/ID、重复 ID、白底与非空白渲染、QA、叠图、CLI 版本输出防覆盖、无效场景退出码、Kimi 缺密钥错误、图像请求构造和 JSON 响应解析。

环境版本与原始测试输出分别见 `environment.txt` 和 `pytest_output.txt`。

## 尚未完成

- 真实器物数据与人工线图对照；
- 真实 Kimi 多模态调用和成本/失败记录；
- DACORD、vtracer 完整源码补齐；
- 重型模型或虚拟画笔复现；
- 考古专家评价和论文统计实验。
