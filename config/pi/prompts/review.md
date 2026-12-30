---
description: 审核代码变更 [commit|branch|pr|路径],默认审核未提交的更改(委派给专用 reviewer agent,无 subagent 时自己按同一规范执行)
argument-hint: "[commit|branch|pr|路径]"
---

用户指令:$ARGUMENTS

用户指令优先于本文件;与下文冲突时按用户指令执行。

判断范围只看 `git status --porcelain` 与用户指令;不要把 `git diff` / `git show` 读进主对话(会占满主上下文),要读就交给子代理。

委派给 `reviewer` 的条件:变更超过 2 个文件、范围是 commit/branch/pr、或需要读完整文件与历史上下文。它自带审核规范与所需工具,不用你交代规范;保持 reviewer 独立视角,不向它注入历史决策或你的判断:

    subagent({
      subagent_type: "reviewer",
      description: "审核代码变更",
      inherit_context: false,
      prompt: "用户指令:$ARGUMENTS(为空表示审核未提交的更改)。按你的 agent 定义执行,并按其中的输出格式给出完整报告。",
    })

上面是参数清单,不是已经执行的调用:委派成功的判据是 `subagent` 返回了 agent ID,回话要能写出这个 ID,写不出就是没委派——重发调用或按「自己做」处理,不要写「已委派」。

委派成功后本轮即结束,但不要声称已审核完。完成通知到达后先看 reviewer 状态:`completed` 可直接复核;`aborted` 或 `wrapped up — after turn-budget warning` 视为未完成,必须补齐审核后再复核转达,并在转达中说明未完成/续跑情况。

`reviewer` 不带本对话历史,它的报告是待复核材料而不是结论。转达前按仓库根 `AGENTS.md`、项目原则和本对话历史决策/前几轮 review 结论逐条重判:
- 项目已明确接受的取舍(偏好 Unix 组合、拒绝新依赖与新抽象、软链与生成产物)和历史已确认修复/舍弃项不算问题,剔除。
- 建议新增依赖、抽象层、配置项或文件,或为假想边界/通用最佳实践/过度防御加护栏的,除非仓库原则明确要求且项目约定里有位置,否则降级或剔除。
- 分级按本项目实际影响重给;被剔除或改级的条目各附一句理由。

转达内容:已审核文件 + 复核后的问题(按级别排列) + 被剔除或改级的原始条目及理由 + 是否因轮次限制续跑/是否仍有未完成项。

其余情况(不超过 2 个文件、改动一眼能看清)自己做:先 read `$PI_CODING_AGENT_DIR/agents/reviewer.md`,按其中的维度、定级与输出格式审核并汇报。

只审变更部分,不改任何文件,不询问用户;调用失败或提示 agent 类型未知时,按「自己做」处理。
