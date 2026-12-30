# 历史取证与本地 eval

用于优化**已有** prompt / skill / agent / slash command 时，避免只凭静态文本下判断。

## 历史取证

优先用脚本取数，再人工读输出与反馈：

本技能目录下的脚本用相对路径调用（pi 会把 skill 所在目录告诉模型）：

```bash
python3 <skill-dir>/scripts/history_probe.py "$PI_CODING_AGENT_DIR/prompts/<命令>.md" --days 90
python3 <skill-dir>/scripts/history_probe.py "$PI_CODING_AGENT_DIR/skills/<技能>/SKILL.md" --days 90
# 可选: --all 列出全部调用/反馈；--json 机读；--days 0 不限时间
# 默认同时查本机与 `ssh nas` 的会话；离线/不想等时加 --no-nas；主机名用 --nas-host 改
```

`$PI_CODING_AGENT_DIR` 未设时按 pi 默认目录 `~/.pi/agent`；会话目录优先 `$PI_CODING_AGENT_SESSION_DIR`，否则 `<pi-dir>/sessions`。

脚本自动识别 slash command 的特征句或 skill 的 `SKILL.md`（按 `<skill name>`、`/skill:<name>`、`read .../skills/<name>/SKILL.md` 计使用，并扫描 `/tasks/`），也识别 `subagent_type`；统计调用次数、委派分布与 subagent 状态（含 `subagents:record` 里的 warned/exhausted），列出异常/反馈案例。只取数不判语义。

数据源是本机会话日志 `<会话目录>/**/*.jsonl` 与 NAS 的同路径会话日志（默认 `ssh nas`）。本机与 NAS 分别统计后合并，输出含 `hosts`、`by host`，每条 case 带 host；NAS 不可达时打一行 warning 并继续输出本机结果。远端扫描复用本机目标识别出的 kind/name/signature/subagent_type，因此本机未同步的模板/技能改动不会影响 NAS 历史匹配。模板改过特征句时，脚本只匹配当前版本；旧调用需手动补查。

- 区分主会话与 `/tasks/` 子代理任务；子代理失败/中止状态从父会话 `toolResult` 的 `Agent: ... Type: ... | Status: ...` 和 `Full transcript available at:` 关联。
- 识别使用事件：
  - skill：消息里的 `<skill name="X">`、`read .../skills/X/SKILL.md`、显式 `/skill:X`；不要统计系统提示里的 skill 列表。
  - slash command：以模板中的独特文本片段识别（不同模板可能共享开头，先找只属于该命令的句子）。
  - subagent：`subagent` 工具调用参数里的 `subagent_type` 及 `/tasks/` 对应会话。
- 提取用户反馈时跳过 `用户指令:` 模板展开、`<skill` 注入，读取**触发后的多条真实用户消息**，不要只看第一条。
- 同时记录异常状态：`aborted`、`wrapped up — after turn-budget warning`、重试/多次 subagent 调用、用户说"没跑完/续跑"等。
- 改动清单标注依据：`历史证据` / `静态规范` / `两者`；没有历史数据就明说，只做静态规范判断。历史只用于主流程复核，不注入独立子代理的历史上下文。

## 本地 eval 的放置与尺度

- 只对高频、有客观可验证部分、反复出错或高风险的对象建 eval；不默认给每个 prompt/skill 建。
- eval 产物放在被验证对象旁边并在局部 `.gitignore` 排除：skill 内 `evals/`；slash command 同名旁目录如 `prompts/review/`。不要建全局 eval 目录，也不要放 `/tmp`（下次修改时丢失）。
- 生成的 fixture 仓库和输出日志不要留在项目目录里：会继承父 `AGENTS.md`、被父 git 仓库影响，或让 reviewer 把你的输出文件当未跟踪产物审。源 fixture 定义/说明放组件旁的本地目录（整目录被局部 `.gitignore` 排除、不入库），生成物放项目外缓存目录（如 `~/.cache/pi/review-eval/work/`），每次重跑重建。
- 固定 2-3 个真实或最小复现 case 即可；断言只写客观事实（是否报出某文件某行问题、是否只读、输出格式、是否出现某类误报），不评分、不算胜率。
- 对拆分在多个文件的对象（如 `prompts/review.md` + `agents/reviewer.md`），eval 要覆盖命令编排（委派/续跑/复核）和子代理行为两面。
