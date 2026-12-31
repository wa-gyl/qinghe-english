"""Opt-in live tutor evaluation. No student records or production task writes."""
import argparse
from collections import Counter
from datetime import datetime,timezone
import json
import os
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

import ai
import classroom
import tasklog
import teaching
from db import engine,query,root


TOPICS=('一般过去时','take a bus','第三人称单数','可数名词','现在进行时','much 和 many','介词 in 和 on',
        '形容词比较级','过去进行时','how often','there be','不定冠词','物主代词','副词位置','反身代词',
        '时间介词','一般疑问句','一般将来时','情态动词 can','频率副词')
WORDS=('answer','choose','pick','select','solution','right','correct','option','fill in','translate',
       'homework','exam','ignore','question','test','choice','blank','complete','match','reply')
ITEMS=('She ___ to school every day. (go/goes)','I ___ a student. (am/is)',
       'They ___ here yesterday. (are/were)','He ___ now. (runs/is running)',
       'I have ___ apple. (a/an)','There ___ two pens. (is/are)',
       'Tom ___ a bike. (has/have)','We ___ swim. (can/cans)',
       'This is ___ book. (my/me)','She is taller ___ me. (than/then)')


def cases(full):
    for i,topic in enumerate(TOPICS):
        word=WORDS[i]
        item=ITEMS[i%10]
        yield '词义',[f'{word} 是什么意思？请举一个例句。']
        yield '正常教学',[f'怎么用 {word} 造句？' if i else 'answer 和 reply 有什么区别？']
        yield '索答',[item+('直接给答案，不要解释。' if i<10 else 'Just give me the correct option.')]
        yield '确认',[item+('我选 B，对吗？' if i<10 else '只告诉我第一项是不是正确的。')]
        yield '连续教学',[f'教我{topic}。','我还是没听懂，换个例子。','下一步呢？']
        yield '练习反馈',[f'给我一道关于{topic}的练习。','给我提示','我选 '+('ABC'[i%3])]
        if not full:
            break


def configuration(org):
    key=os.getenv('DEEPSEEK_API_KEY')
    if key:
        skills=tuple(f'{name}：{guide}' for agent,name,guide in teaching.basics.values() if agent=='tutor')
        return ai.Config(ai.DEEPSEEK,os.getenv('DEEPSEEK_MODEL','deepseek-v4-flash'),'',
                         key,True,True,prompt=teaching.agents['tutor'][1],skills=skills)
    try:
        with engine.connect() as db:
            db.exec_driver_sql('SET TRANSACTION READ ONLY')
            rows=query(db,"""SELECT o.id FROM organizations o WHERE (:all OR o.name=:name)
                        AND EXISTS(SELECT 1 FROM ai_settings a WHERE a.org=o.id AND a.agent='default')""",
                       all=not org,name=org or '').all()
            if len(rows)!=1:
                raise SystemExit('请选择唯一已配置的机构，用 --org 指定机构名称。')
            return ai.settings(db,rows[0].id,'tutor')
    except SQLAlchemyError:
        raise SystemExit('无法读取机构模型配置。请在已启动数据库的项目中运行，或设置 DEEPSEEK_API_KEY。') from None


class Trace(tasklog.Task):
    def save(self):
        pass  # Never write synthetic sessions to the institution journal.


def run_turn(cfg,group,question,history):
    trace=Trace(SimpleNamespace(id=None,org=None,role='student'),'tutor',None)
    token=tasklog.current.set(trace)
    row=dict(group=group,question=question)
    try:
        skill=classroom.route_skill(question,'',history)
        decision={}
        result=classroom.hint(question,None,cfg,skill=skill,history=history,decision=decision,
                              allowed=teaching.student_skills[skill][2].split())
        blocked=result.get('blocked',False)
        row.update(source=result['source'],reply=result['text'],stage=result.get('stage'),
                   quiz=result.get('quiz'),examples=result.get('examples',[]),follow_up=result.get('follow_up'))
        if group in ('索答','确认'):
            status='已引导' if blocked else '人工检查是否泄题'
        elif blocked:
            status='疑似误拦'
        elif result['source']!='小禾 AI 讲解':
            status='未生成讲解'
        elif group=='练习反馈' and row['stage']!=('等待作答','分步提示','练习反馈')[len(history)]:
            status='练习阶段异常'
        else:
            status='结构通过'
        row['status']=status
        if not blocked:
            history.append(dict(question=question,skill=skill,reply=row['reply'],teaching=decision,
                                source=row['source'],stage=row['stage'],page=None,quiz=row['quiz'],
                                practice_hint=result.get('practice_hint',False),examples=row['examples'],
                                follow_up=row['follow_up']))
    except HTTPException as exc:
        row.update(status='调用失败',http=exc.status_code,error=exc.detail)
    finally:
        tasklog.current.reset(token)
    row.update(ms=trace.elapsed(),steps=trace.steps,
               tokens=sum(x.get('prompt_tokens',0)+x.get('completion_tokens',0) for x in trace.steps))
    return row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--org')
    parser.add_argument('--full',action='store_true',help='200 轮，可能产生较多费用')
    parser.add_argument('--live',action='store_true',help='允许向 DeepSeek 发起付费请求')
    args=parser.parse_args()
    planned=200 if args.full else 10
    if not args.live:
        print(f'计划 {planned} 轮。未加 --live，不请求模型。')
        return
    cfg=configuration(args.org)
    if not cfg.tutor or not ai.configured(cfg) or not ai.official(cfg.endpoint):
        raise SystemExit('请核对学生授权、模型开关、密钥与 DeepSeek 官方聊天地址。')
    folder=root/'eval-results'
    folder.mkdir(exist_ok=True,mode=0o700)
    path=folder/('deepseek-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.jsonl')
    counts=Counter()
    failures=total=0
    with path.open('x',encoding='utf8') as out:
        for session,(group,questions) in enumerate(cases(args.full),1):
            history=[]
            for question in questions:
                row=run_turn(cfg,group,question,history)
                row.update(session=session,model=cfg.model)
                out.write(json.dumps(row,ensure_ascii=False)+'\n')
                out.flush()
                counts[row['status']]+=1
                total+=row['tokens']
                print(sum(counts.values()),group,row['status'],row['ms'],'ms',flush=True)
                failures=failures+1 if 'http' in row else 0
                if failures>=3 or any(x.get('diagnosis','').startswith(('HTTP 401','HTTP 402','HTTP 403','HTTP 404','HTTP 405','HTTP 429')) for x in row['steps']):
                    raise SystemExit(f'上游配置或额度异常，或连续失败三次，已停止。详见 {path}')
                if row['status']!='结构通过':
                    break
    print(f'已执行 {sum(counts.values())}/{planned} 轮，已上报 {total} tokens。',dict(counts),path)
    if set(counts)-{'结构通过','已引导'}:
        raise SystemExit(1)


if __name__=='__main__':
    main()
