# 调用约定
CLI 以 cn-resume run 保持一个进程，每行输入 {"tool":"session_start","args":{}} 形式的 JSON。自动填入当前 session，用 {"id":"$last"} 引用上个预览。MCP 使用返回的真实 session、id。只在 ok 为真时读取 data。关闭会话后临时记录丢弃。
- session_start 可选 profile。source_read 用 ref 读取已授权目录中的相对路径或指定完整 HTTPS 链接，按 next 传 offset。仅存来源摘要和定位，先遮盖敏感信息。
- fact_propose 用 name、value、context，可传 source_hash、at 与 expected 旧版本号。得到 id 后 fact_confirm。持久档案需用户在可信终端检查并批准，主持模型不得代做。临时事实表示本人陈述，不能算外部核验。
- draft_save 提供 name、template、track（industry 或 academic）、expected（新建为 0）。一级标题以 # 开头，二级用 ##，正文每段一行。用 {{id}} 引用事实。再次调用 draft_save 仅传 id 和 session 完成保存。已投递的快照用 submitted=true。
- version_list 不传 name 时看全部，传 name 可指定 kind 和 rev。version_diff 的 names 为选中的草稿名列表，确认后 version_apply 传 id。
- target_map、resume_check、review_score 使用相同 text、jd 与 requirements（每项 quote 必须是 JD 原文，required 为布尔值）。没有 JD 就省略目标参数。后两项同时传 track，无论文可传 publications=false。
- 按 checks 返回的每个键生成 judgments 对象。每项 value 为 1（满足）、0.5（间接或部分）、0（缺失），quote 为正文原文，缺少内容时引用最相关段落，reason 说明依据，非满分必须给 fix。目标必备权重 2，优先 1。不可确认的关键冲突或解析失败放入 blockers 数组。previous 使用上一次报告 data。总分仅衡量材料质量。
- evidence_pack 提供 project 与 approved 对象，键为说明、样本、失败修订、评估、版本记录、指标口径。只提交已获准的脱敏片段。interview_prepare 传 project、gaps 和 track。
- document_export 传 name、filename（无扩展名）、formats（md、docx、tex、pdf），可选 rev 与 engine。逐项检查 files 与 warnings。session_close 结束任务。

若用户在本地配置了 CN_RESUME_CONTACT，可在模板中使用 [[contact]]。不要读取该环境变量。只在用户要求输出带联系方式的文档时使用。单句改写不执行整份简历评分。对于公开链接的访问告警与文件提取告警，必须将影响判断的缺项传入 blockers。
