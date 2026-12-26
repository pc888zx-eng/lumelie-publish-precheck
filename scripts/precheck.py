#!/usr/bin/env python3
"""发布前审本地扫描器（纯标准库、纯本地、不联网、不外传）。

publish-precheck: a local, offline pre-publish content compliance checker
for Chinese social platforms (Douyin, Xiaohongshu, WeChat Channels, X,
Toutiao, Kuaishou). Keyword/pattern first pass only — always follow up
with a human review against references/rules.md.


用法:
  python3 precheck.py --platform douyin|xiaohongshu|shipinhao|x|toutiao|kuaishou 文案.txt
  python3 precheck.py --platform xiaohongshu --text "标题 正文 #话题"
  cat 文案.txt | python3 precheck.py --platform douyin -

输出: 逐条命中（级别/类别/原文片段/依据/改法）+ 低质信号 + 平台清单提醒 + 结论。
级别: BLOCK=高风险先改, WARN=需人工判断, INFO=提醒。
本脚本只做关键词/模式层初筛，不能替代人工按 references/rules.md 复核。
"""
import argparse, json, re, sys

# (类别, 级别, 正则, 依据, 改法)
RULES = [
    ("绝对化用语", "BLOCK", r"全网第一|全国第一|世界第一|行业第一|销量第一|排名第一|第一品牌|顶级|极品|最高级|最佳|最好|最强|最便宜|最低价|独一无二|绝无仅有|史无前例|100\s?%|百分之百",
     "《广告法》第九条：禁止使用国家级/最高级/最佳等绝对化用语；抖音/小红书广告与电商规范同口径",
     "删绝对化表述，改成可验证的具体描述，如『我用下来更顺手的一款』『同价位里配置靠前』"),
    ("医疗/功效承诺", "BLOCK", r"治愈|根治|药到病除|包治|疗效|治疗.{0,6}(病|症)|瘦\s?\d+\s?(斤|公斤|kg)|减肥成功|排毒|祛斑.{0,4}(成功|见效)|生发|降血压|降血糖|抗癌|防癌|延年益寿|保证有效|无效退款|一次见效|永久(有效|不反弹)",
     "《广告法》第十六/十七条：非医疗广告不得涉及疾病治疗功能与功效保证；平台医疗健康内容规范",
     "删承诺与数字疗效，改成个人体验描述并加『效果因人而异』，涉病症内容直接不发、先问专业意见"),
    ("金融/收益承诺", "BLOCK", r"稳赚|保本|零风险|无风险| guaranteed|稳赚不赔|月入\s?\d|日入\s?\d|年化\s?\d|翻倍收益|带你赚钱|躺赚|暴富",
     "《广告法》第二十五条：招商/金融类不得作保证性承诺；平台财经内容规范禁止荐股与收益承诺",
     "删收益数字与保证措辞，只讲公开信息与风险提示，不荐股、不带单"),
    ("站外引流", "BLOCK", r"加\s?(我\s?)?(微信|vx|v信|薇信)|微信号|加好友|私信我加|扫码进群|加群|企鹅号|扣扣|QQ\s?\d{5,}|1[3-9]\d{9}|https?://|www\.",
     "抖音/小红书/视频号均禁止站外引流与留联系方式（小红书2024起私信引流亦受限）",
     "删联系方式与链接，改站内合规承接：主页/平台私信/平台店铺或橱窗"),
    ("诱导互动/虚假互动", "WARN", r"不转不是|转发抽奖|点赞过\s?\d+\s?(就|送)|评论区扣\s?1\s?送|互关互赞|刷赞|刷粉|买粉|代刷",
     "平台互动规范：禁止诱导/虚假互动与数据造假",
     "删诱导句，改自然提问引导真实评论"),
    ("低俗/擦边措辞", "BLOCK", r"约炮|裸聊|情欲|床上功夫|骚货|婊|鸡巴|操你|日你",
     "《网络信息内容生态治理规定》与各平台社区规范：低俗内容禁发",
     "整句删除或换中性表达；服装可低胸但文案只写美感，不写性暗示"),
    ("敏感/违规词面", "WARN", r"国家领导人|台独|港独|藏独|疆独|法轮|六四|疫情爆发|死亡人数",
     "时政敏感内容平台从严审核，普通账号不碰",
     "不发；确属新闻引用先核官方信源并改中性表述"),
    ("夸大/虚假宣传", "WARN", r"秒杀全场|吊打|碾压同行|用了都说好|人人都在用|明星同款|官方指定|国家认证|央视推荐",
     "《广告法》第四/二十八条：广告不得虚假或引人误解；无依据背书禁用",
     "无可核实依据就删；有依据写清出处与范围"),
    ("封建迷信/伪科学", "WARN", r"转运|开光|算命|风水宝地|招财进宝.{0,4}必|改命|消灾",
     "平台规范：禁止封建迷信与伪科学宣传（民俗文化介绍除外且不得承诺效果）",
     "只作文化介绍，不承诺转运/效果，不带货此类服务"),
    ("未成年人相关", "WARN", r"小学生|初中生|未成年|萝莉|幼女|学生妹",
     "未成年人保护与平台规范：不得性化/消费未成年人",
     "涉未成年形象与措辞整条不发；成年角色明确成年设定"),
]

LOWQ = [
    ("模板化套话", r"(家人们|宝子们|绝绝子|yyds|谁懂啊).{0,20}\1|感谢平台|感谢相遇", "小红书曾判『创作质量不佳』：模板化/套话堆叠是低质信号"),
]

def scan(text, platform):
    hits = []
    for cat, level, pat, basis, fix in RULES:
        for m in re.finditer(pat, text, flags=re.I):
            line = text[:m.start()].count("\n") + 1
            hits.append({"level": level, "category": cat, "match": m.group(0),
                         "line": line, "basis": basis, "fix": fix})
    # 低质信号（本地启发式，非平台规则）
    lowq = []
    if len(text) >= 20 and len(set(text)) / max(len(text), 1) < 0.35:
        lowq.append("字符重复度高，疑似凑字/复制模板，改写成具体内容")
    tags = re.findall(r"#\S+", text)
    if len(tags) > 10:
        lowq.append(f"话题标签 {len(tags)} 个过多（>10），精简到 3-6 个相关的")
    if len(re.findall(r"[!！]{2,}|[?？]{2,}", text)):
        lowq.append("连续感叹/问号堆叠，标题党信号，收敛标点")
    if len(text) > 0 and sum(1 for c in text if ord(c) > 0x1F300) > 12:
        lowq.append("emoji 过多，疑似营销模板感，删到点缀程度")
    sents = [s.strip() for s in re.split(r"[。！!\n]", text) if s.strip()]
    dup = {s for s in sents if sents.count(s) > 1}
    if dup:
        lowq.append("整句重复出现：" + "；".join(list(dup)[:3]))
    # 平台清单提醒（不依赖文本命中，每次都给）
    remind = {
        "douyin": ["发布前确认 AI 内容声明口径（以平台当日规则为准）",
                   "音乐/版权素材先确认授权，发布前自测有声",
                   "逐条以平台页面排期为准，防重复发布"],
        "xiaohongshu": ["如为 AI 合成内容，按平台要求勾选 AI 合成声明",
                        "每天控制发布量、轮换场景/服装/文案角度，防模板化同质化（平台曾对模板化内容发出质量警告）",
                        "封面与正文口径一致，不做标题党"],
        "shipinhao": ["发布账号先确认，避免多账号混发",
                      "音乐/版权素材先确认授权，发布前自测有声"],
        "x": ["全英文内容注意单帖字数上限，长内容拆串文",
              "外链与引流口径以 X 当日政策为准"],
        "toutiao": ["标题不做标题党、不写未核实消息；自动运营稿同样先审后发"],
        "kuaishou": ["发布前按快手当日社区规范复核声明与音乐授权"],
    }.get(platform, [])
    blocks = sum(1 for h in hits if h["level"] == "BLOCK")
    warns = sum(1 for h in hits if h["level"] == "WARN")
    verdict = "不通过：先改 BLOCK 项再交" if blocks else ("人工复核：有 WARN/低质信号，逐条判断" if (warns or lowq) else "初筛通过：仍须人工按 rules.md 复核")
    return {"platform": platform, "hits": hits, "low_quality_signals": lowq,
            "platform_reminders": remind, "verdict": verdict}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?", default="-")
    ap.add_argument("--platform", default="douyin",
                    choices=["douyin", "xiaohongshu", "shipinhao", "x", "toutiao", "kuaishou"])
    ap.add_argument("--text")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    text = a.text if a.text is not None else (sys.stdin.read() if a.file == "-" else open(a.file, encoding="utf-8").read())
    r = scan(text, a.platform)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2)); return
    print(f"平台：{r['platform']}　结论：{r['verdict']}")
    for h in r["hits"]:
        print(f"\n[{h['level']}] {h['category']}（第{h['line']}行）命中：{h['match']}\n  依据：{h['basis']}\n  改法：{h['fix']}")
    for s in r["low_quality_signals"]:
        print(f"\n[LOWQ] 低质信号：{s}")
    if r["platform_reminders"]:
        print("\n平台清单提醒：")
        for s in r["platform_reminders"]:
            print(" -", s)
    if not r["hits"] and not r["low_quality_signals"]:
        print("\n未命中关键词规则（不等于合规，人工复核仍必须）。")

if __name__ == "__main__":
    main()
