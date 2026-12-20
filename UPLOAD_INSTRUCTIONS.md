# 在家上传 GitHub 的步骤

目标仓库：https://github.com/CrossTheOcean/archaeology-drawing-lab

## 内容检查

- 不包含 v6 论文；
- 不包含原始器物照片、人工线图、三联对照图或出版截图；
- 不包含第三方源码快照、论文 PDF、API Key 或本机绝对路径；
- 包含 archdraw 程序、测试、文档、合成样例及脱敏 AI 派生结果；
- 本地 pytest 为 10 项通过。

## 方法一：GitHub 网页上传（最简单）

1. 在家中网络打开目标仓库。
2. 点击 Add file → Upload files。
3. 打开本文件夹，选择文件夹内的全部内容并上传。注意不要只上传外层文件夹，否则可能多出一层目录。
4. Commit message 填写：Initial archdraw workflow and sanitized experiments。
5. 选择 Commit directly to the main branch，然后提交。

## 方法二：命令行上传

在本文件夹所在位置执行：

```bash
git init -b main
git add .
git commit -m "Initial archdraw workflow and sanitized experiments"
git remote add origin https://github.com/CrossTheOcean/archaeology-drawing-lab.git
git push -u origin main
```

按 GitHub 提示完成授权。当前原创代码、文档及合成样例采用 MITNC-1.0，许可范围与第三方材料例外见 LICENSE 和 NOTICE.md。
