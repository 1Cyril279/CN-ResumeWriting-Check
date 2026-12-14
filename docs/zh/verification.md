# CN Resume 1.0.0 验收记录

[当前 GitHub Actions 结果](https://github.com/1Cyril279/CN-ResumeWriting-Check/actions/workflows/ci.yml)按提交展示，发布版本应对照标签所指提交。测试使用虚构申请材料和公开书目，未提交真实个人档案。

## 本地验收

|范围|验证内容|
|---|---|
|macOS · Python 3.14.3|从独立虚拟环境安装 wheel，检查 Python 依赖、Ruff、mypy、Skill 结构与参考文件一致性|
|自动测试|本地 30 项通过。另有 1 项 XeLaTeX 专用测试由 Linux CI 运行，检查中文、数字、下划线、百分号和特殊符号的回读|
|真实宿主|隔离的 Codex 0.177.4 app-server 发现 cn-resume，调用 resume_check 返回 R01。官方 Python 与 TypeScript SDK 均发现 16 个 MCP 工具。TypeScript SDK 1.32.2 另完成事实确认、生成、审查和会话关闭|
|Word|macOS 原生 Microsoft Word 打开产业、学术两个 DOCX 副本。页面 1 的标题、中文正文和字段顺序与示例相符。原生另存 PDF 未通过，项目的 PDF 走独立渲染路径|
|导出|CLI 与 MCP 分别生成两份简历。Markdown、TeX 源码逐字节一致，DOCX、PDF 比较提取顺序并目检 PDF。LibreOffice 在本机生成的部分中文文字层异常，自动复检后改用 ReportLab|
|来源|公开网页、GitHub 仓库和 DOI 各实测一例。DOI 10.1038/nature14539 返回匹配的书目及标题 Deep learning。网页验证提示不能作为证据|
|历史与隐私|测试覆盖临时会话、持久审批、历史快照、选择性同步、过期引用、备份还原防覆盖和仅在导出时回填联系信息|
|评分|产业与学术两轨分别验证全缺失、部分、充分的合成标尺为 0、50、100。缺失评审或关键冲突暂停总分，目标变更时不展示分差。无评价录用概率的含义|

## 复现

安装开发依赖后运行 python -m pytest -q 和 python scripts/smoke.py。CI 对 Ubuntu、Windows、macOS 分别运行 Python 3.11 至 3.14。三系统 CI 使用固定版本并校验哈希的 Noto Sans SC 测试中文 PDF 与双入口导出。Linux 另安装文泉驿正黑运行 XeLaTeX 独立作业。字体不随软件分发。输出异常时保留严格的文字比对结果。

## 边界

- 评分初始权重属于公开写作规则。合成样本检查计算，不代表真实招聘结果或不同模型的判断一致性。二十类风险由确定性提示与宿主复核共同处理。
- 未实测 Claude Desktop。SDK 测试不能代替该客户端。不同网站、复杂文档和自选字体仍需用户复核。扫描件需先提供文字版。
- 此次仅发布 GitHub。server.json 是注册准备材料，未在 PyPI 或 MCP Registry 上架。
