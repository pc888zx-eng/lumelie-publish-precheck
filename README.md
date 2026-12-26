# publish-precheck 发布前审

一个**纯本地、不联网、不外传稿件**的自媒体发布前内容审核工具：
在抖音 / 小红书 / 视频号 / X / 头条 / 快手发布之前，先审一遍标题、正文、口播稿、字幕和封面字——
哪句踩线、依据是什么、怎么改，并附带低质 / 同质化信号检测。

A local, offline pre-publish content compliance checker for Chinese social
platforms (Douyin, Xiaohongshu, WeChat Channels, X, Toutiao, Kuaishou).
Pure Python standard library — no network, no API keys, your drafts never
leave your machine.

## 为什么做这个

平台审核越来越严：绝对化用语、功效/收益承诺、站外引流、低俗擦边、
模板化同质化，任何一项都可能导致限流、下架甚至封号。与其被拒后复盘，
不如发布前先过一遍机器初筛 + 人工复核。

## 快速开始

```bash
# 直接审一段文案
python3 scripts/precheck.py --platform xiaohongshu --text "全网第一！最好用的面霜，加微信下单"

# 审一个稿件文件
python3 scripts/precheck.py --platform douyin 稿件.txt

# 管道输入 / JSON 输出
cat 稿件.txt | python3 scripts/precheck.py --platform douyin -
python3 scripts/precheck.py --platform x --json --text "your draft"
```

支持平台：`douyin | xiaohongshu | shipinhao | x | toutiao | kuaishou`

输出分三级：

- **BLOCK** — 高风险，先改再发（绝对化、功效/收益承诺、站外引流、低俗词等）
- **WARN** — 需人工判断（虚假背书、诱导互动、敏感词面等）
- **LOWQ** — 低质信号（标签过多、重复句、标题党标点、套话堆叠等）

每条命中都给出：原文片段 → 依据（法规/平台规范）→ 可直接替换的改法。

## 作为 Agent Skill 使用

本仓库同时是一个 Agent Skill（见 `SKILL.md`）：把整个目录放进你的
Agent 技能目录，写文案/排期前会自动先审一遍，并按固定格式给出
「通过 / 改后通过 / 不发」的结论。

## 工作流

1. 跑 `scripts/precheck.py` 做词面初筛
2. 人工按 `references/rules.md` 逐项复核（语义擦边、画面问题靠人工）
3. 出审核结论；遇到新的踩线模式，把规则加进脚本并在规则库里沉淀

## 目录

```
SKILL.md              Skill 定义与审核工作流
scripts/precheck.py   本地扫描器（纯 Python 标准库）
references/rules.md   规则库：通用红线 / 低质同质化 / 分平台清单
examples/             示例稿件（违规样例 + 干净样例）
```

## 边界

- 本工具只做关键词/模式层初筛，**不等于合规保证**，人工复核不可省。
- 规则依据标注来源（法律法规、平台公开规范、公开报道的判罚案例）；
  平台规则会变，以发布当天平台页面为准。
- 稿件只在本地处理，不上传任何第三方检测服务。

## License

MIT © 2026 Peng Cheng
