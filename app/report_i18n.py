"""Bilingual copy for the parent-facing report (EN / zh-CN).

The workbench UI language (app.i18n) is independent from the report
language: a teacher can use the Chinese UI and still produce an English
report, and vice versa.  Question content itself stays English by design.
"""

# ---------------------------------------------------------------- abilities

ABILITY_ZH = {
    "Number Sense": "数感",
    "Spatial Sense": "空间认知",
    "Measurement & Data": "测量与数据",
    "Reasoning": "逻辑推理",
    "Creativity": "创造力",
    "Expression": "语言表达",
    "Critical Thinking": "思辨能力",
}

STAGE_ZH = {
    "Separation": "入场分离",
    "Self Introduction": "自我介绍",
    "Story Time": "绘本故事",
    "Cutting & Drawing": "剪纸绘画",
    "Station": "个人面试",
    "Other": "其他",
    # legacy stage names (records created before the 4-stage layout)
    "Circle Time": "绘本圆圈",
    "Show & Share": "展示分享",
    "Ticket Making": "门票制作",
}

SEP_LABEL_EN = {
    "independent": "Separated independently",
    "brief": "Brief comfort needed",
    "support": "Ongoing support needed",
    "not_observed": "Not observed",
}
SEP_LABEL_ZH = {
    "independent": "独立分离，顺利进入",
    "brief": "短暂安抚后进入",
    "support": "需要持续安抚",
    "not_observed": "未观察",
}

RESP_LABEL_EN = {
    "independent": "Independent",
    "prompted": "With support",
    "none": "Not engaged",
}
RESP_LABEL_ZH = {
    "independent": "独立回应",
    "prompted": "提示后回应",
    "none": "未参与",
}

# ------------------------------------------------- group-activity dimensions

DIM_LABEL_EN = {
    "Initiative to Participate (Raise Hand)": "Initiative to participate",
}
DIM_LABEL_ZH = {
    "Initiative to Participate (Raise Hand)": "主动举手参与",
    "Confidence": "自信程度",
    "Expression Fluency": "表达流利度",
    "Listen to Others": "倾听他人",
    "Participation": "参与度",
    "Follows Instructions": "听从指令",
    "Focus": "专注度",
    "Empathy": "同理心",
    "Follow Instruction": "遵循指令",
    "Fine Motor Skills": "精细动作",
    "Sharing Tool": "分享工具",
    "Sharing Tools · SEL": "共用材料 · 社会情感",
    "Interaction with Peers · SEL": "同伴互动 · 社会情感",
    "Problem Solving · SEL": "解决问题 · 社会情感",
    "Problem Solving": "问题解决",
    "Creativity": "创造力",
    "General Attitude": "整体态度",
    "Persistence & Recovery": "坚持与恢复",
}

# Raw rubric values -> parent-friendly wording.
DIM_VALUE_EN = {
    "Design Sth New": "Designed something new",
    "Similar to Example": "Similar to example",
    "Same as Example": "Same as example",
    "Most of Time": "Most of the time",
    "Need Reminder": "Needed reminders",
    "Cannot Follow": "Not yet following",
    "Cannot Share": "Not yet sharing",
    "Shares on Own": "Shared with others on their own",
    "Waits": "Waited for a turn",
    "Grabs": "Took a tool another child was using",
    "Solves It on Own": "Worked out a way on their own when materials were short",
    "Uses & Returns": "Used the materials and put them back",
    "Cannot Solve": "Did not find a way yet, even with help",
    "Moderate Confident": "Moderately confident",
    "Little Nervous": "A little nervous",
    "Moderate Fluency": "Moderately fluent",
    "Cannot Complete": "Not yet able to complete",
    "Cannot Focus": "Hard to stay focused",
    "Cannot Listen": "Hard to keep listening",
    "Cannot Empathize": "Developing empathy",
}
DIM_VALUE_ZH = {
    "Yes": "是",
    "No": "否",
    "Confident": "自信",
    "A Little Nervous": "略有紧张",
    "Moderately Engaged": "一般投入",
    "Follows": "能跟上",
    "Needs Assistance": "需要协助",
    "Needs Support": "需要支持",
    "Moderate Confident": "比较自信",
    "Little Nervous": "略有紧张",
    "Very Nervous": "明显紧张",
    "Fluent": "流利",
    "Moderate Fluency": "较流利",
    "Limited Fluency": "表达有限",
    "Cannot Complete": "暂未能完成",
    "Good": "良好",
    "Fair": "一般",
    "Limited": "有限",
    "Poor": "待提升",
    "Passive": "偏被动",
    "Active": "积极",
    "Engaged": "投入",
    "Disengaged": "游离",
    "Always": "总是",
    "Most of Time": "大多数时候",
    "Need Reminder": "需要提醒",
    "Cannot Follow": "暂难遵循",
    "Cannot Listen": "需提醒倾听",
    "Cannot Share": "暂难分享",
    "Shares on Own": "主动分享给别人",
    "Waits": "坐着等待",
    "Grabs": "抢别人正在用的材料",
    "Solves It on Own": "材料不够时主动想办法",
    "Uses & Returns": "拿了材料，用完放回",
    "Cannot Solve": "有帮助也暂时想不出办法",
    "Cannot Focus": "难以专注",
    "Cannot Empathize": "同理心发展中",
    "Design Sth New": "能设计新作品",
    "Similar to Example": "与示例相近",
    "Same as Example": "与示例相同",
}


def dim_label(lang, raw):
    return (DIM_LABEL_ZH if lang == "zh" else DIM_LABEL_EN).get(raw, raw)


# Ratings recorded before a dimension's levels were reworded keep their old value. On the report they are
# worded by what that level meant then: (dimension key, old value) -> (English, 中文).
LEGACY_DIM_VALUE = {
    ("sharing", "Good"): ("Took turns or passed the tool on their own", "能自己轮流使用，或把工具递给同伴"),
    ("sharing", "Fair"): ("Shared after a reminder", "提醒后能分享"),
    ("sharing", "Cannot Share"): ("Not yet sharing, even with support", "有帮助时也暂难分享"),
    ("sharing", "Shares or Solves It"): ("Shared with others, or solved the problem, on their own", "主动分享，或主动想办法解决"),
    ("sharing", "Uses & Returns / Waits"): ("Used the tool and put it back, or waited for a turn", "用完放回，或坐着等待"),
    ("problem", "Good"): ("Found a workable way on their own", "能自己想到可行的办法"),
    ("problem", "Fair"): ("Found a workable way after a hint", "提示后能想到可行的办法"),
}


def dim_value(lang, raw):
    return (DIM_VALUE_ZH if lang == "zh" else DIM_VALUE_EN).get(raw, raw)


# English ability dimensions (agreed Nov 2026): each task's ability label -> the dimension it belongs to.
# A label that is not listed is its own dimension, so another interview still gets a page.
ENG_DIM = {
    "Letter Names": "Print Concept",
    "Letter Sounds": "Phonics and Word Recognition",
    "CVC Reading": "Phonics and Word Recognition",
    "Blends & CVCE Reading": "Phonics and Word Recognition",
    "Sentence Reading": "Fluency",
    "Opposite Words": "Vocabulary Acquisition and Use",
    "Classification": "Vocabulary Acquisition and Use",
}
ENG_DIM_ZH = {
    "Print Concept": "文字概念",
    "Phonics and Word Recognition": "拼读与单词识别",
    "Fluency": "朗读流利度",
    "Vocabulary Acquisition and Use": "词汇习得与运用",
}


def eng_dim(ability):
    return ENG_DIM.get(ability, ability)


def eng_dim_name(lang, raw):
    return ENG_DIM_ZH.get(raw, ABILITY_ZH.get(raw, raw)) if lang == "zh" else raw


def ability_name(lang, raw):
    return ABILITY_ZH.get(raw, raw) if lang == "zh" else raw


def stage_name(lang, raw):
    from .i18n import custom_stage_label

    custom = custom_stage_label(raw, lang == "zh")
    if custom:
        return custom
    return STAGE_ZH.get(raw, raw) if lang == "zh" else {"Station": "Individual interview"}.get(raw, raw)


# ---------------------------------------------------------------- page copy

_EN = {
    "cover_title": "{lv} Early Childhood Development<br>&amp; School Readiness<br>Assessment Report",
    "cover_sub": "In-Person Mock Interview Assessment",
    "student": "Student",
    "level": "Grade in {y}",
    "session": "Session",
    "student_id": "Student ID",
    "group": "Group",
    "assessed_by": "Assessed by",
    "report_date": "Report date",
    "rec_class": "Recommended class",
    "bubbles_cap": "Seven abilities assessed in this report",
    "inside_cap": "Inside this report",
    "inside_notes": ["Scores at a glance and the teacher's view", "Strengths across the seven abilities", "What your child did on every task",
                     "Ratings from the group activities", "Social-emotional and classroom habits", "What each task assessed, with practice for home"],
    "bubbles_star": "★ strongest areas this session",

    "ov_title": "Performance Overview",
    "ov_sub": "Four dimensions · raw card scores, no composite weighting",
    "ov_explain": "Academic results, oral expression, classroom skills and social-emotional readiness are reported separately, so each can be read on its own terms.",
    "card_math": "Mathematics",
    "card_eng": "English",
    "card_cs": "Classroom Skills",
    "card_sel": "Social-Emotional (SEL)",
    "expr_label": "Expression in mathematics",
    "expr_kept": "(kept separate)",
    "indep_note": "{i} task(s) completed independently",
    "guided_note": ", {g} after guidance",
    "not_recorded_pfx": "Not recorded: ",
    "item_counts": "Item-level correct counts: ",
    "cs_ded_note": "Distracted {n} time(s) during the session",
    "cs_other_note": "{n} classroom note(s) recorded",
    "cs_none": "No distractions recorded today",
    "hands_on": "Hands-on activities: {a} of {b} observed fully independent",
    "sep_pfx": "Separation: ",
    "sel_ded_note": "{n} social-emotional note(s) recorded",
    "sel_gate_val": "Not observed (0)",
    "sel_gate_note": "No hand was raised for the self-introduction, so {items} could not be observed. Both count as 0.",
    "list_and": " and ",
    "ev_head": "Distractions and other recorded events",
    "sel_obs_note": "From {n} item(s) observed in the group activities",
    "sel_not_rated": "No social-emotional items were rated today",
    "th_sel_item": "Item", "th_sel_seen": "Observed", "sel_total": "Total", "sel_sep_item": "Separating from the parent",
    "sel_foot": "Each item is worth 2, 1 or 0. An item that was not observed is left out of both the score and the maximum.",
    "sel_none": "No social-emotional concerns recorded today",
    "teachers_view": "Teacher's View",
    "auto_note": "Auto-generated from this session's recorded results; the teacher may replace it with a personal comment.",
    "cohort_foot": "Comparison cohort: the {n} {lv} children with recorded scores in {desc}. Averages update as more records come in.",

    "dev_title": "Learning Foundations Reference",
    "dev_sub": "Which grade level today's skills correspond to, by California's PTKLF",
    "dev_explain": "Each row is one area of learning. The coloured boxes show the grade level of the skills seen in today's tasks, using California's Preschool/Transitional Kindergarten Learning Foundations (PTKLF): Early is about 3–4½ years (preschool), Later is about 4–5½ years (TK). Skills beyond the PTKLF are shown as Kindergarten.",
    "dev_lg_top": "Level reached today", "dev_lg_part": "Partly shown", "dev_lg_none": "Not seen today",
    "dev_lg_child": "★ = the class your child is in ({lv})",
    "dev_top": "Skills seen today correspond to: {name}",
    "dev_top_none": "No level shown in full today",
    "dev_record_only": "Recorded only", "dev_single": "One task only",
    "dev_part": "partly shown", "dev_not": "Not yet shown today:",
    "dev_next": "What your child should learn next:",
    "dev_link": "About the PTKLF (California Department of Education)",
    "dev_foot": "Based on what was sampled in one interview of about 20 minutes, with one or two tasks per area. This is a reference, not a formal assessment.",
    "ab_title": "Mathematics · 7 Abilities",
    "eab_title": "English · {n} Abilities",
    "eab_explain": "The radar places your child (solid) against the {cmp} (dashed) across {n} early-literacy abilities.",
    "eab_foot": "Radar axes show each ability as a share of its own maximum. An ability with two tasks is out of 4, one with a single task out of 2.",
    "ab_sub": "Child vs. {cmp}, each axis scaled to its own maximum",
    "ab_explain": "The radar places your child (solid) against the {cmp} (dashed) across seven early-math abilities.",
    "th_ability": "Ability",
    "th_evidence": "Evidence",
    "th_score": "Score",
    "th_cohort_avg": "Cohort avg",
    "not_observed": "Not observed",
    "tag_zh": "In Chinese",
    "zh_note": "The child answered in Chinese on: {codes}. The score shows what the child understood and could do; it was not answered in English.",
    "expr_evidence": "Oral responses across {n} math tasks ({o} observed)",
    "ab_foot": "Radar axes show each ability as a share of its own maximum — evidence counts differ (five single tasks /2, the Creativity ticket /2, Expression pooled across {n} oral responses /{m}). Expression is one of the seven mathematics abilities and does not add to the academic total.",

    "task_title": "Task-by-task Results",
    "task_sub": "Every task scored 0–2, explained beside the result",
    "task_explain": "2 = completed independently · 1 = completed after teacher guidance · 0 / not completed = not yet established. “Not observed” items had no valid opportunity and are excluded from scoring.",
    "sec_math": "Mathematics & Creativity",
    "sec_eng": "English",
    "th_task": "Task",
    "th_result": "Result",
    "th_expr": "Expression",
    "th_notes": "Teacher notes",
    "tag_indep": "Independent",
    "tag_guided": "After guidance",
    "not_completed": "Not completed",
    "n_correct": "{t} / {m} correct",
    "count_note": "Counted tasks (x / N correct): the score comes only from how many items the child got right, with no hints. Of 6: 5–6 = 2, 3–4 = 1, 0–2 = 0. Of 3: 3 = 2, 2 = 1, 0–1 = 0.",
    "max_fmt": "{} max",
    "cap_score": "Score · ",
    "th_means": "What the score means",
    "lost_title": "Where Points Were Lost", "lost_sub": "The tasks that were not fully right, and why", "lost_more": " (continued)",
    "lost_explain": "Each note says what the task looked at and where the points went. The tasks themselves are not described, so they can be used again.",
    "th_lost": "What happened",
    "th_indep": "Independence",
    "indep_foot": "Counting tasks have two scores: the result is how many items were right, and independence is whether the child needed the teacher's help.",
    "means_std": ["Did it independently", "Did it after guidance", "Not yet, even with guidance"],
    "means_drag": ["Every piece in the right place", "Some pieces right", "No piece right"],
    "means_count": "{span} right",
    "analysis": "Analysis",

    "grp_title": "Group Activities · SEL & Classroom Skills",
    "grp_sub": "Observed from Separation onward",
    "grp_only_title": "Group Activities",
    "hp_title": "Key Abilities & Home Practice",
    "hp_sub_math": "Mathematics · what each task assessed, and how to keep practicing at home",
    "hp_sub_eng": "English · what each task assessed, and how to keep practicing at home",
    "hp_th_key": "Task & key ability",
    "hp_th_practice": "Extra practice",
    "hp_th_course": "Think Academy course",
    "hp_check": "Check:",
    "hp_focus": "Suggested focus",
    "hp_foot": "Practice prompts are follow-up activities for after the assessment, and the course column shows where Think Academy teaches the same skill. Key abilities describe what each task sampled in this one session; they are learning connections, not admission requirements.",
    "sel_page_title": "SEL & Classroom Skills",
    "sel_page_sub": "Behavior observed across the session",
    "task_eng_sub": "English tasks · each scored 0–2, explained beside the result",
    "means_count_head": "By number right",
    "grp_explain": "Teachers observed each child through the group activities and rated what they saw on a shared rubric; ratings describe this one session.",
    "not_recorded": "Not recorded",
    "circle_overall": "{stage} · overall ratings",
    "circle_story": "{stage} · responses",
    "th_prompt": "Prompt",
    "th_response": "Response",
    "th_said": "What the child said / did",
    "circle_indep": "Independent",
    "circle_prompted": "After prompt",
    "circle_none": "No response",
    "circle_foot": "Not every child is called on for every prompt; prompts without a record were simply not this child's turn.",
    "sel_head": "SEL",
    "cs_head": "Classroom Skills",
    "th_time": "Time",
    "th_stage": "Stage",
    "th_area": "Area",
    "th_points": "Points",
    "th_what": "What happened",
    "th_support": "Support given",
    "area_sel": "SEL",
    "area_cs": "Classroom",
    "no_events": "No distraction or support events were recorded during this session.",
    "dz_item": "Distracted ×{n}", "dz_yes": "followed after a reminder", "dz_no": "did not follow after a reminder",
    "grp_foot": "Classroom skills are not scored: only what the teachers recorded is listed here. An incorrect academic answer is never recorded as a behavior event. Items marked “Not observed” had no valid opportunity and are not counted as 0.",

    "back_line": "Unlock Your Potential",
    "back_foot": "Scores reflect on-site observation during one session · Generated {d}",

    "cmp_session": "Session average",
    "cmp_paper": "Paper average",
    "cmp_range": "Avg {f} ~ {t}",
    "cmp_desc_session": "this session",
    "cmp_desc_paper": "all sessions using this paper",
    "cmp_desc_range": "sessions on this paper dated {f} to {t}",

    "pdf_footer": "{name} · {lv} Assessment Report · Think Academy Silicon Valley",
}

_ZH = {
    "cover_title": "{lv} 幼儿发展<br>与入学准备能力<br>测评报告",
    "cover_sub": "线下模拟面试测评",
    "student": "学生",
    "level": "{y} 年就读年级",
    "session": "场次",
    "student_id": "学员号",
    "group": "分组",
    "assessed_by": "测评老师",
    "report_date": "报告日期",
    "rec_class": "推荐班型",
    "bubbles_cap": "本报告考察的七项能力",
    "inside_cap": "报告内容",
    "inside_notes": ["成绩一览与老师评语", "七项能力的强项分布", "每道题的具体表现",
                     "集体环节中的表现评价", "社会情感与课堂习惯", "每道题考察什么，以及在家怎么练"],
    "bubbles_star": "★ 为本场最突出的能力",

    "ov_title": "整体表现概览",
    "ov_sub": "四个维度 · 按题卡原始分呈现，不做加权合成",
    "ov_explain": "学业成绩、口头表达、课堂技能与社会情感准备分开呈现，便于家长单独解读每个维度。",
    "card_math": "数学",
    "card_eng": "英语",
    "card_cs": "课堂技能",
    "card_sel": "社会情感（SEL）",
    "expr_label": "数学表达",
    "expr_kept": "（单独计）",
    "indep_note": "{i} 道题独立完成",
    "guided_note": "，{g} 道经引导完成",
    "not_recorded_pfx": "未录入：",
    "item_counts": "逐项正确数：",
    "cs_ded_note": "本场记录到分心 {n} 次",
    "cs_other_note": "记录了 {n} 条课堂情况",
    "cs_none": "本场未记录到分心",
    "hands_on": "动手活动：{b} 项中 {a} 项完全独立完成",
    "sep_pfx": "入场分离：",
    "sel_ded_note": "记录了 {n} 条社会情感情况",
    "sel_gate_val": "无法得知（记 0 分）",
    "sel_gate_note": "自我介绍环节没有主动举手，所以无法得知{items}，这两项按 0 分计。",
    "list_and": "和",
    "ev_head": "分心及其他记录",
    "sel_obs_note": "来自集体环节中观察到的 {n} 项",
    "sel_not_rated": "本场没有评价社会情感项目",
    "th_sel_item": "项目", "th_sel_seen": "观察到的表现", "sel_total": "合计", "sel_sep_item": "与家长分离",
    "sel_foot": "每项按 2 / 1 / 0 分计。没有观察到的项目不计入得分，也不计入满分。",
    "sel_none": "本场未记录到需要关注的社会情感情况",
    "teachers_view": "教师评语",
    "auto_note": "以下内容由本场已录入结果自动生成，老师可替换为个性化评语。",
    "cohort_foot": "对比样本：{desc}中已录入成绩的 {n} 名 {lv} 档孩子。平均分随录入持续更新。",

    "dev_title": "学习基础参考",
    "dev_sub": "按加州 PTKLF，本次表现出的能力对应哪个年级水平",
    "dev_explain": "每一行是一个学习领域。涂色的格子表示本次题目中看到的能力对应的年级水平，依据加州《学前／过渡幼儿园学习基础》（PTKLF）：Early 约 3–4 岁半（学前），Later 约 4–5 岁半（TK）。超出 PTKLF 范围的能力标为 K。",
    "dev_lg_top": "本次达到的水平", "dev_lg_part": "部分表现", "dev_lg_none": "本次未看到",
    "dev_lg_child": "★ = 孩子现在所在的年级（{lv}）",
    "dev_top": "本次看到的能力对应：{name}",
    "dev_top_none": "本次还没有完整表现出某一水平",
    "dev_record_only": "仅记录表现", "dev_single": "单次取样",
    "dev_part": "部分表现", "dev_not": "本次未看到：",
    "dev_next": "孩子接下来可以学：",
    "dev_link": "了解 PTKLF（加州教育部，英文）",
    "dev_foot": "以上基于一次约 20 分钟面试中的取样，每个领域只有一到两道题。仅供参考，不是正式评估结果。",
    "ab_title": "数学 · 七项能力",
    "eab_title": "英语 · {n} 项能力",
    "eab_explain": "雷达图将孩子（实线）与{cmp}（虚线）在 {n} 项早期读写能力上进行对比。",
    "eab_foot": "雷达各轴为该能力得分占其自身满分的比例。包含两道题的能力满分为 4，只有一道题的能力满分为 2。",
    "ab_sub": "孩子 vs {cmp}，每条轴按各自满分归一",
    "ab_explain": "雷达图将孩子（实线）与{cmp}（虚线）在七项早期数学能力上进行对比。",
    "th_ability": "能力",
    "th_evidence": "依据",
    "th_score": "得分",
    "th_cohort_avg": "样本平均",
    "not_observed": "未观察",
    "tag_zh": "中文作答",
    "zh_note": "孩子在以下题目用中文作答：{codes}。得分反映孩子的理解和完成情况，但不是用英文回答的。",
    "expr_evidence": "{n} 道数学题的口头回应（观察到 {o} 次）",
    "ab_foot": "雷达各轴为该能力得分占其自身满分的比例——各轴依据数量不同（五项单题 /2、创造力门票 /2、表达为 {n} 次口头回应合计 /{m}）。表达是数学七项能力之一，不计入学业总分。",

    "task_title": "逐题结果",
    "task_sub": "每题 0–2 分，得分说明见右侧",
    "task_explain": "2 分 = 独立完成 · 1 分 = 老师引导后完成 · 0 分 / 未完成 = 尚未掌握。“未观察”表示没有有效机会，不计入得分。",
    "sec_math": "数学与创造力",
    "sec_eng": "英语",
    "th_task": "题目",
    "th_result": "结果",
    "th_expr": "表达",
    "th_notes": "教师备注",
    "tag_indep": "独立完成",
    "tag_guided": "引导后完成",
    "not_completed": "未完成",
    "n_correct": "{t} / {m} 正确",
    "count_note": "计数题（答对 x / N）：得分只看答对的个数，不给提示。6 个小项：对 5–6 个 2 分，3–4 个 1 分，0–2 个 0 分；3 个小项：对 3 个 2 分，2 个 1 分，0–1 个 0 分。",
    "max_fmt": "满分 {}",
    "cap_score": "得分 · ",
    "th_means": "得分说明",
    "lost_title": "失分说明", "lost_sub": "没有拿满分的题目，以及原因", "lost_more": "（续）",
    "lost_explain": "每一条说明这道题考察什么、分数丢在哪里。为了题目可以继续使用，这里不写出题目的具体内容。",
    "th_lost": "情况说明",
    "th_indep": "完成方式",
    "indep_foot": "数数类题目有两个分数：「结果」看答对了几个，「完成方式」看孩子是否需要老师帮助。",
    "means_std": ["独立完成", "引导后完成", "引导后仍未完成"],
    "means_drag": ["全部放对", "放对一部分", "都没放对"],
    "means_count": "答对 {span} 个",
    "analysis": "表现解读",

    "grp_title": "集体环节 · 社会情感与课堂技能",
    "grp_sub": "自入场分离起全程观察",
    "grp_only_title": "集体环节",
    "hp_title": "关键能力与家庭练习",
    "hp_sub_math": "数学 · 每道题考察什么，以及在家可以怎么继续练习",
    "hp_sub_eng": "英语 · 每道题考察什么，以及在家可以怎么继续练习",
    "hp_th_key": "题目与关键能力",
    "hp_th_practice": "额外练习",
    "hp_th_course": "Think Academy 对应课程",
    "hp_check": "参考答案：",
    "hp_focus": "建议重点练习",
    "hp_foot": "练习题是测评之后的延伸活动，课程一栏是 Think Academy 里教同一能力的课。关键能力描述的是本场每道题考察的内容，属于学习参考，并非录取要求。",
    "sel_page_title": "社会情感与课堂技能",
    "sel_page_sub": "全场行为观察",
    "task_eng_sub": "英语逐题 · 每题 0–2 分，得分说明见右侧",
    "means_count_head": "按答对个数",
    "grp_explain": "老师在集体环节中按统一量表记录每位孩子的表现；评价仅描述本场观察。",
    "not_recorded": "未记录",
    "circle_overall": "{stage} · 整体评价",
    "circle_story": "{stage} · 逐题回应",
    "th_prompt": "提问",
    "th_response": "回应",
    "th_said": "孩子的表现",
    "circle_indep": "主动回应",
    "circle_prompted": "提示后回应",
    "circle_none": "未回应",
    "circle_foot": "并非每位孩子都会被点到每个提问；没有记录的提问只是未轮到这位孩子。",
    "sel_head": "社会情感",
    "cs_head": "课堂技能",
    "th_time": "时间",
    "th_stage": "环节",
    "th_area": "类别",
    "th_points": "分值",
    "th_what": "发生了什么",
    "th_support": "给予的支持",
    "area_sel": "社会情感",
    "area_cs": "课堂",
    "no_events": "本场未记录任何分心或支持事件。",
    "dz_item": "分心 ×{n}", "dz_yes": "提醒后跟上了", "dz_no": "提醒后没有跟上",
    "grp_foot": "课堂技能不打分，这里只列出老师记录到的情况；学业答错不会记为行为事件。标注“未观察”的项目没有有效机会，不按 0 分计。",

    "back_line": "Unlock Your Potential · 释放你的潜能",
    "back_foot": "分数基于单场现场观察 · 生成于 {d}",

    "cmp_session": "本场平均",
    "cmp_paper": "同题库平均",
    "cmp_range": "{f} ~ {t} 平均",
    "cmp_desc_session": "本场",
    "cmp_desc_paper": "使用同一套题的全部场次",
    "cmp_desc_range": "{f} 至 {t} 使用本套题的场次",

    "pdf_footer": "{name} · {lv} 测评报告 · Think Academy Silicon Valley",
}

REPORT_L10N = {"en": _EN, "zh": _ZH}


def rl(lang):
    return REPORT_L10N.get(lang, _EN)
