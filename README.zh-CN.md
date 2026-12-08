# 会议跟进 Agent

一个让会议承诺不再被遗忘的 AI agent。给它上一次会议的记录，它会：

1. **自己找到下一次会议的公开记录**（从 meetbot 目录或 IRC 日志归档里挑出同一团队的下一场会议）；
2. **抽取上次会议的行动项**，并用代码逐字核对每条引文，不一致就带着反馈重新抽取（最多 3 次）；
3. **判断每一项在下次会议中的状态**（完成 / 进行中 / 延误 / 放弃 / 未提及），每个判断都必须引用原文，引文找不到就标为“未确认”；
4. **决定该提醒谁**，为每位负责人起草一条提醒（只是草稿，绝不自动发送）；
5. **写出再下一次会议的议程**。

它直接基于 Claude API 的 tool use 循环实现，没有用任何 agent 框架，模型的每一步决策都记录在 `out/trace.jsonl` 里。

## 安装与运行

```bash
git clone https://github.com/jqian415-rgb/meeting-followup-agent.git
cd meeting-followup-agent
python -m venv .venv && source .venv/bin/activate
pip install -e .
ant auth login            # 或者 export ANTHROPIC_API_KEY=...（密钥只留在本机，.env 已被 git 忽略）

meeting-agent agenda --prev eval/data/transcripts/openstack-tc-2025-04-29.txt \
  --index https://meetings.opendev.org/meetings/tc/2025/ --team "OpenStack TC"
```

## 评测

抽取提示词（v4）在 10 场公开会议上：行动项召回 96%、精确率 98%、负责人正确率 97%、决策精确率 100%。
跟进判断在 6 组会议上：宽松准确率 95–100%，端到端 88–95%，从未把没完成的事误判为“完成”。
详见 [README.md](README.md#evaluation) 和 `eval/` 目录。

注意：答案键由 Claude 起草、由另外的 Claude 会话审核，没有经过人工逐条核对；分数是在这套代码之前用 Claude Sonnet 跑同样的提示词得到的，可用 `eval/run_eval.py` 自行复现。
