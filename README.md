# CN Resume · 双轨简历

[English](docs/en/README.md) · [使用指南](docs/zh/guide.md) · [工具契约](skills/cn-resume/references/operations.md) · [发布检查](docs/RELEASE.md)

为实习生、应届生和学术申请者整理经历、改写简历、检查证据与生成文档。宿主模型负责提问和写作，本地引擎校验引用、记录版本并计算分数。无需另配模型密钥。

**1.0.0 · [GitHub Releases](https://github.com/1Cyril279/CN-ResumeWriting-Check/releases) · [MIT](LICENSE)**

 CLI 可独立做规则检查、存档和导出。未提供宿主逐项判断时不给综合分。分数只描述材料，不预测录用。

## 安装

从 GitHub Release 下载 Skill ZIP 和 wheel。在虚拟环境中运行 `python -m pip install "./cn_resume-1.0.0-py3-none-any.whl[docs,mcp,web]"`。需要命令行示例或参与开发时，可克隆仓库并按下文安装。包未上架 PyPI。

## 运行虚构案例

在项目根目录，使用 Python 3.11 或更高版本。在 macOS 或 Linux 运行以下命令。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ".[docs,mcp,web]"
mkdir -p out
CN_RESUME_OUT="$PWD/out" cn-resume run < examples/demo.jsonl
```

Windows PowerShell 使用以下命令。

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[docs,mcp,web]"
New-Item -ItemType Directory -Force out
$env:CN_RESUME_OUT = (Resolve-Path out).Path
Get-Content examples/demo.jsonl -Encoding utf8 | .\.venv\Scripts\cn-resume.exe run
```

检查输出中的 ok、warnings、files，打开 out 下的 industry 和 academic。相同文件名不会覆盖。中文 PDF 需支持嵌入的中文 TrueType 字体，必要时设置 CN_RESUME_FONT。XeLaTeX 和 LibreOffice 是选装项。Word 及 TeX 源码无需安装 Office 或 TeX。

## 接入宿主

- Skill 用户将 skills/cn-resume 目录或发布包内同名目录放入客户端的技能目录，确保宿主能运行 cn-resume。可用「用 $cn-resume 对照岗位逐条检查，不补编数据」试用。
- MCP 用户配置本地 stdio，command 填虚拟环境中 cn-resume-mcp 的绝对路径。可使用 [示例配置](examples/mcp.json)，替换路径后再启动。调用 workflow_get 获取工具说明和双轨模板。无需同时安装 Skill。
- 只希望使用 CLI 时可以仅安装基础包。通过标准输入逐行发送 JSON，同一临时会话使用同一个进程。

## 数据与局限

默认不启用目录读取、网络读取或持久档案。仅给出任务需要的路径、网址和片段。宿主可能会把输入传给云端，SQLite 档案、导出文件和备份没有应用层加密。请使用受保护的私人目录。切勿将真实材料提交到 Git。

自动提示、关键词命中和引用定位不能证明原文为真。编造事实、语义归属、许可、论文状态与最终排版都需人工核实。当前版本不做 OCR，不会自动投递。详情见[隐私与安全](SECURITY.md)。

[参与贡献](CONTRIBUTING.md) · [MIT](LICENSE)

<!-- mcp-name: io.github.1Cyril279/cn-resume -->

## 验收

[验收记录](docs/zh/verification.md)列出了已测范围与未验证环境。安装所有运行依赖并配置中文字体后，运行 `python scripts/smoke.py` 可在临时目录复测双入口导出。
