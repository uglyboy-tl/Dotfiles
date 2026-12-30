---
description: 提交当前修改(委派给专用 git-committer agent,无 subagent 时自己按同一规范执行)
argument-hint: "[文件/模块/说明]"
---

用户指令:$ARGUMENTS

用户指令优先于本文件;与下文冲突时按用户指令执行。

判断规模只看 `git status --porcelain`(文件数与状态);不要把 `git diff` / `git log` 读进主对话(会占满主上下文),要读就交给子代理。

默认委派给 `git-committer`。它自带规范与所需工具,不用你交代规范:

    subagent({
      subagent_type: "git-committer",
      description: "提交当前修改",
      inherit_context: false,
      prompt: "用户指令:$ARGUMENTS(为空表示无额外指令)。按你的 agent 定义执行,并按其中的汇报格式输出。",
    })

上面是参数清单,不是已经执行的调用:委派成功的判据是 `subagent` 返回了 agent ID,回话要能写出这个 ID,写不出就是没委派——重发调用或自行提交,不要写「已委派」。

用户未给范围时,默认提交当前全部相关变更(有暂存文件则按 `git-committer` 规则只提交暂存文件);不要根据对话上下文自行裁剪范围,也不要只挑其中一个文件提交。

委派成功后本轮即结束,但不要声称已经提交;完成通知(`<task-notification>`)到达后再如实转达提交清单、暂存区状态与异常。

subagent 不可用或提示 agent 类型未知时:先 read `$PI_CODING_AGENT_DIR/agents/git-committer.md`,按其中的规范与流程提交,并按同样的格式汇报。

只提交本次范围内的变更,不修改任何文件内容;不询问用户。
