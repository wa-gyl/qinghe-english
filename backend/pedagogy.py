"""Teaching decisions scoped to one student's signed learning thread."""
import re

import tasklog

LEVELS=(
    '基础：用熟悉的词和一个短句，中文点拨一个关键步骤。',
    '巩固：用一组自然英文短句，中文只解释关键差异。',
    '迁移：引入一个新条件或真实情境，让学生用英文解释理由，必要时用中文提示。'
)
METHODS={
    '直接讲解':'先用一句话回应问题，再给一个可以独立尝试的步骤。',
    '例句示范':'在新例句中标出一个关键位置，带学生观察它的作用。',
    '最小对比':'用两个只改变一处的自拟例子，让差异可见。',
    '情境教学':'换一个学生熟悉的生活场景，用简短对话呈现用法。',
    '启发提问':'从学生已经发现的线索出发，只问一个能帮助自查的问题。',
    '自然拼读':'示范一个音和字母组合的联系，再尝试合音，不评价未听到的发音。',
    '复述检验':'请学生用自己的话解释或另造一句，先检验理解，不替学生完成。',
    '间隔回忆':'优先使用到期知识点，先引导无提示回忆，再请学生自查。',
    '分步引导':'把抽象规则拆成两个小动作，这轮只处理卡住的那一步。',
    '迁移训练':'保留目标，换人物、时间或用途，检验能否独立运用。'
}
STUCK=re.compile(r'没(?:听|看|弄|学)?懂|听不懂|看不懂|不懂|不明白|不会做|太难|简单点|再简单|跟不上|too hard|simpler|don.t understand',re.I)
HARDER=re.compile(r'太简单|太容易|难一点|难点的|加大难度|too easy|harder',re.I)
UNDERSTOOD=re.compile(r'(?:我)?(?:好像)?(?:懂了|明白了|理解了|学会了|会了)|i (?:get it|understand)',re.I)
FOLLOW=re.compile(r'继续|接着学|下一步|接下来|再来|再说|再讲|换个|换一种|换种|来一道|给我提示|再给点提示|试一试|为什么呢|go on|another example',re.I)


def difficulty_request(question):
    text=question.strip(' ，。！!？?').removeprefix('我').removeprefix('还是').removesuffix('了')
    return STUCK.fullmatch(text)


def decide(question,skill,history,page,exercise,quiz,redo=False):
    last=history[-1] if history else {}
    number=page.get('number') if page else None
    stuck=STUCK.search(question)
    challenge=HARDER.search(question)
    understood=UNDERSTOOD.fullmatch(question.strip(' 。！!'))
    same=last.get('skill')==skill and last.get('page')==number and not re.search('换个话题|换个知识点|换个单元|新话题',question)
    response=last.get('follow_up') and not re.search(r'[?？]|怎么|什么|如何',question)
    follow=exercise or response or stuck or challenge or understood or FOLLOW.search(question) or question==last.get('question')
    prior=last.get('teaching',{}) if same and follow else {}
    level=prior.get('level',1)
    streak=prior.get('streak',0)
    method={'grammar_tutor':'最小对比','vocabulary_trainer':'例句示范','oral_partner':'情境教学',
            'pronunciation_coach':'自然拼读','reading_tutor':'启发提问','learning_planner':'间隔回忆',
            'adaptive_quiz':'迁移训练','mistake_review':'分步引导'}.get(skill,'直接讲解')
    reason='按学习目标'
    if exercise:
        method='启发提问' if not last.get('practice_hint') else '分步引导'
        reason='原题反馈'
    if stuck or (exercise and not exercise['attempt']):
        level=max(0,level-1)
        streak=0
        reason='需要提示'
        method='分步引导'
    elif challenge:
        level=min(2,level+1)
        streak=0
        method,reason='迁移训练','主动提高难度'
    elif understood:
        method,reason='复述检验','检查理解'
    elif quiz:
        method,reason=('间隔回忆' if '复习' in question else '迁移训练'),'独立练习'
    elif '拼读' in question:
        method='自然拼读'
    elif '复习' in question or '到期' in question:
        method='间隔回忆'
    elif prior and re.search('换|再讲|再说|another example',question,re.I):
        method,reason='情境教学','更换讲法'
    state=dict(level=level,streak=streak,method=method)
    recent={t.get('teaching',{}).get('method') for t in history[-3:]}
    reuse=method==prior.get('method') or (stuck and method in recent)
    if redo or (prior and reuse and not quiz and not understood and not challenge):
        rotate(state,history)
    tasklog.step('选择教学策略',f"{reason} · {state['method']} · {LEVELS[level][:2]}")
    return state


def rotate(state,history):
    used={turn.get('teaching',{}).get('method') for turn in history[-3:]}
    used.add(state['method'])
    state['method']=next(m for m in ('情境教学','最小对比','例句示范','分步引导','启发提问') if m not in used)


def instruction(state):
    method=state['method']
    return ('【本轮教法】'+LEVELS[state['level']]+method+'。'+METHODS[method]+
            '以本轮任务与安全规则为准。出题时仅将教法用于设计题目，不附示范或解说。不向学生展示内部评估。')


def record(state,retry,assisted=False):
    # Missing feedback is not evidence of understanding.
    if retry is True:
        state.update(level=max(0,state['level']-1),streak=0)
        tasklog.step('调整后续练习','需要再试 · 降低难度或保持基础')
    elif retry is False and not assisted:
        state['streak']+=1
        if state['streak']>=2:
            state.update(level=min(2,state['level']+1),streak=0)
            tasklog.step('调整后续练习','连续独立作答 · 提高一级或保持迁移')
    else:
        state['streak']=0
