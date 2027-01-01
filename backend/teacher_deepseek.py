"""从仓库根目录运行 .venv/bin/python backend/teacher_deepseek.py。会发生模型费用。"""
import sys
from pathlib import Path
from time import monotonic
from unittest.mock import patch
sys.path.insert(0, str(Path.cwd() / 'backend'))
import agents, ai, grading, insights, papers, tasklog
from db import engine, query

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def sample(kind, cfg):
    if kind in ('lesson','generate'):
        topic = '五年级一般现在时第三人称单数。' + ('制作三页课件，每页配中文讲稿。' if kind=='lesson' else '生成三道不同的四选一单选题。')
        task = agents.Task(agent=kind,topic=topic,count=3)
        context = dict(topic=topic, lessons=[], last28days={}, skills=[], sources=[])
        with patch.object(agents,'evidence',return_value=context):
            result = agents.workflow(None,None,None,task,cfg)
        if kind=='lesson':
            slides=result['slides']
            check(len(slides)==3 and all(x['script'].strip() for x in slides),'课件页数或讲稿不符')
            return '3 页课件和讲稿'
        check(all(len(q['options'])==4 and q['key'] in 'ABCD' and len(q['key'])==1 for q in result['questions']),'选项或答案格式异常')
        return '3 道四选一'
    if kind=='parse':
        raw='1. She ___ to school every day.\nA. go  B. goes  C. going  D. went\n答案：B\n2. 翻译成英文：我喜欢苹果。'
        qs=papers.recognize(raw,cfg)['questions']
        check(len(qs)==2 and qs[0]['options']==['go','goes','going','went'] and qs[0]['key']=='B' and not qs[1]['key'].strip() and '苹果' in qs[1]['stem'],'题目、选项或答案分离不符')
        return '2 道题，缺失答案保持为空'
    if kind=='grade':
        q=dict(kind='translation',points=5,stem='翻译：她每天步行上学。')
        r=grading.suggest(q,'She walks to school every day.','She walk to school every day.',[],cfg)
        check(r.score is not None and r.score<5 and any(x in r.comment.lower() for x in ('单数','三单','主谓','walk','第三人称')),'未识别主谓一致错误或未扣分')
        return f'建议 {r.score}/5，识别到语法问题'
    report=dict(tip='统计建议',skills=[dict(skill='阅读',n=8,rate=50)])
    r=insights.advice(report,cfg,'class')
    check(not r['degraded'] and r['skill']=='阅读' and 3<=r['days']<=7,'学情降级或计划不符')
    return f"阅读训练 {r['days']} 天"

def run():
    cases=dict(lesson='备课',generate='出题',parse='试卷文本解析',grade='文字批改',insight='学情分析')
    with engine.begin() as db:
        db.exec_driver_sql('SET TRANSACTION READ ONLY')
        orgs=query(db,'SELECT DISTINCT org FROM ai_settings').all()
        check(len(orgs)==1,'需要且仅支持一个已配置模型的机构')
        configs={k:ai.settings(db,orgs[0].org,k) for k in cases}
    passed=0
    for k,label in cases.items():
        cfg=configs[k]
        if not ai.configured(cfg) or not ai.official(cfg.endpoint):
            print(label,'跳过，未启用、配置不完整或非官方 DeepSeek 地址')
            continue
        start=monotonic()
        with patch.object(tasklog,'diagnose') as diagnosis:
            try:
                result=sample(k,cfg)
                passed+=1
                print(label,'通过',result,round(monotonic()-start,1),'秒',flush=True)
            except Exception as e:
                detail=str(diagnosis.call_args or '')
                code=next((s for s in ('401','402','403','405','429','超时','连接','JSON','503','502') if s in detail),'')
                print(label,'失败',type(e).__name__,code or getattr(e,'status_code','请检查返回内容'),round(monotonic()-start,1),'秒',flush=True)
    print(f'通过 {passed}/5')
    return int(passed!=5)

if __name__=='__main__':
    try:
        sys.exit(run())
    except Exception as e:
        print('无法读取配置，请检查数据库、机构数量与管理员模型配置',type(e).__name__)
        sys.exit(2)
