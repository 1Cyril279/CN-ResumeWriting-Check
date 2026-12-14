# 从一份材料开始

第一次运行先用项目内的虚构案例。独立入口支持临时与存档两种模式。工具参数见[操作说明](../../skills/cn-resume/references/operations.md)，中途可以从任一独立操作进入。

## 三种常用请求

1. 求职定制。「我负责索引测试，团队说提速八成，但我没有基线。请核对 JD，再问我缺哪些记录。」保留个人角色，不写入未经确认的比例。
2. 学术申请。「把课程实验改写为学术 CV，并将后续计划另做研究陈述。」没有论文时设置 publications=false，不把计划写成结论。
3. 模拟面试。「针对这份报告的最低分项目逐题追问，不更新档案。」先问分工、方法和验证，用户确认后才变更。

## 权限与存储

启动前设置环境变量，MCP 客户端也可在其环境配置中分别指定。

|变量|作用|
|---|---|
|CN_RESUME_ROOT|授权读取的专用目录。source_read 用相对路径，代码仓库按目录列出后逐文件选择|
|CN_RESUME_OUT|已存在的导出目录，建议与输入目录分开|
|CN_RESUME_URLS|完整 HTTPS URL 的 JSON 数组，例如 ["https://example.org/"]。DOI 使用 https://doi.org/ 开头的链接|
|CN_RESUME_PROFILE|唯一允许开启的档案名，session_start 需要显式传相同的 profile。省略时仅使用内存|
|CN_RESUME_FONT|用户有权嵌入的中文 .ttf 字体文件|
|CN_RESUME_CONTACT|由用户在本地设置的单行联系信息。正文中写 [[contact]]，仅导出时填入，宿主不应读取环境变量|

公开页面支持 HTML、纯文本和 PDF。代码建议指定公开仓库文件的原始文本网址。工具不登录、不遍历整站。网络会暴露访问地址，敏感链接不要加入允许列表。公开页面的重定向也可能访问其他公网域名。读取或解析失败可改交脱敏文本。

## 事实版本和历史

将度量值存为独立事实，例如 latency 的值为 200 ms。草稿写「平均耗时为 {{latency}}」。只有通过占位符引用的段落能自动关联。发生手动编辑后须重新导入并恢复引用。

持久模式会把预览写入本地待办，用户亲自在另一个终端执行预览返回的 cn-resume approve 命令，核对内容并确认。然后在工具端带原 id 提交。同一变更重试不会重复新增。修改事实时需提供 expected 旧修订号。通过 version_diff 选择受影响草稿，通过 version_apply 生成新版本，旧快照仍可查阅。

项目使用 platformdirs 的 cn-resume 用户数据目录。用 cn-resume archive 档案名 新备份文件 备份，用 cn-resume restore 新档案名 可信备份文件 恢复。关闭所有会话后用 cn-resume delete 档案名 删除主库。单独清理备份、导出、宿主历史和终端输出。

## 评分与排错

先读 [规则](../../skills/cn-resume/references/rules.json)和[二十项清单](../../skills/cn-resume/references/checklist.md)。单项按缺失、部分、充分取 0、0.5、1。每维按权重平均，每项建议需原文和依据。没有 JD 时除去目标覆盖权重后归一。关键冲突传 blockers，引用不匹配或判定不齐则总分为空。重复词次数和 ATS 通过率没有自动扣分阈值。

看到字段无效时核对工具 Schema。看不到文字层时提供带文本的版本。转换失败请确认选装依赖、字体与可写目录。text_order_ok 只校验去空白后的提取顺序，仍需人工检查排版和分页。

## 中文 PDF 字体

使用 XeLaTeX 时需安装 ctex 和中文字体。推荐安装 WenQuanYi Zen Hei，Linux 可选 fonts-wqy-zenhei。缺少该字体时仍可生成 Fandol 源码，但部分提取器会读出错误的中文编码。若文字检查失败，请更换字体并重新导出，或使用支持嵌入的中文 TTF 选择 reportlab 引擎。
