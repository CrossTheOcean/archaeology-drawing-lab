# 源码归档补充记录

在第一阶段 5 个完整快照基础上，第二次通过 GitHub 官方 commit tarball 又取得 5 个完整源码快照。因此当前已核验 **10/12 个完整源码快照**。

新增完整快照：

| 项目 | commit | 文件数 | 路径 |
|---|---|---:|---|
| PyPotteryInk | `49cea9143884824bc81fe51df1fd042f970d3adf` | 96 | `external/_snapshots/PyPotteryInk-49cea9143884/` |
| SVGenius | `18d56d738827304e74bb5037c9f9a3445dbbda93` | 694 | `external/_snapshots/SVGenius-18d56d738827/` |
| PaintTransformer | `7960b8eef2f6af7171af01933a3d8dbc73190a8d` | 44 | `external/_snapshots/PaintTransformer-7960b8eef2f6/` |
| LearningToPaint | `615c0707ce265706af41fd63a78d0c7824639f75` | 53 | `external/_snapshots/LearningToPaint-615c0707ce26/` |
| stylized-neural-painting | `e7a66b20259141656df04d41629b7d4f27fd9262` | 44 | `external/_snapshots/stylized-neural-painting-e7a66b202591/` |

这些快照均来自固定 commit 的 GitHub 官方归档，保存了 tar.gz、SHA-256 和解压文件数；未跳过模型或二进制权重文件。它们不是带完整 Git 历史的工作克隆。

首次归档的 5/12 统计为历史状态，当前以本补充记录为准。外部清单和第三方源码快照不在本仓库中。

DACORD 与 vtracer 在首次补齐中下载超时，保留 `.part` 文件。断点续传因服务器不支持 byte ranges 而失败；最后一次独立下载中，DACORD 在 900 秒后超时，vtracer 因连接提前关闭而失败。最终结果为 **10/12 个完整源码快照，2 个未补齐**。错误详情分别保存在 `external/repository_recovery_resume_manifest.json` 和 `external/repository_recovery2_manifest.json`，不再把部分文件视为完整源码。

后续已合法取得 PyPotteryInk 开放全文，目前共 6 篇有效开放 PDF；diffvg 论文全文仍未取得。论文 PDF 不在本仓库中。
