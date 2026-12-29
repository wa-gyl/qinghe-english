import json
from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

import ai
import tasklog
from db import query
from papers import answer_marker


class Item(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra='forbid')
    stem:str=Field(min_length=1,max_length=600)
    options:list[str]=Field(min_length=3,max_length=3)
    key:StrictInt=Field(ge=0,le=2)

    @model_validator(mode='after')
    def check(self):
        if any(answer_marker(x) or '\x00' in x for x in [self.stem,*self.options]):
            raise ValueError()
        if len({x.casefold() for x in self.options})!=3 or any(not x or len(x)>180 for x in self.options):
            raise ValueError()
        return self


class Draft(BaseModel):
    items:list[Item]=Field(min_length=3,max_length=3)

    @model_validator(mode='after')
    def check(self):
        if len({x.stem.casefold() for x in self.items})!=3:
            raise ValueError()
        return self


def model(db,m,agent,prompt,data):
    config=ai.settings(db,m.org,agent)
    if not ai.configured(config):
        raise HTTPException(503,'请在 AI 中心启用并配置'+ai.agents[agent][0])
    try:
        return ai.chat(prompt,json.dumps(data,ensure_ascii=False),config=config)
    except ValueError:
        raise HTTPException(502,'模型暂不可用，请稍后重试')


def recognize(db,m,room,paper,require,Topic,skills):
    row=query(db,'''SELECT questions FROM papers WHERE room=:r AND owner=:m AND id=:p
                 AND published IS NOT NULL''',r=room,m=m.id,p=paper).first()
    require(row)
    tagged={x.position for x in query(db,'SELECT position FROM question_topics WHERE paper=:p',p=paper)}
    pending=[(i,dict(stem=q['stem'][:1800],options=q['options'])) for i,q in enumerate(row.questions) if i not in tagged]
    labels=[]
    with tasklog.track(m,'recognize',room):
        existing=[x.name for x in query(db,'SELECT name FROM topics WHERE org=:o AND NOT archived ORDER BY name LIMIT 100',o=m.org)]
        for start in range(0,len(pending),15):
            batch=pending[start:start+15]
            result=model(db,m,'parse','按顺序为每题识别一个核心英语知识点。优先复用已有名称，名称简短具体，不含答案、原句、个人信息。'
                         '返回 {"topics":[{"name":"一般过去时","skill":"语法"}]}，skill 必须来自 skills。',
                         dict(skills=skills,existing=existing,questions=[q for _,q in batch]))
            try:
                raw=result.get('topics')
                if not isinstance(raw,list) or len(raw)!=len(batch):
                    raise ValueError()
                for (i,_),item in zip(batch,raw):
                    label=Topic.model_validate(item)
                    if label.skill not in skills or answer_marker(label.name):
                        raise ValueError()
                    labels.append((i,label))
                    existing.append(label.name)
            except ValueError:
                raise HTTPException(502,'知识点格式不完整，请重试')
        query(db,'SELECT id FROM papers WHERE id=:p FOR UPDATE',p=paper)
        count=0
        for i,label in labels:
            if query(db,'SELECT 1 FROM question_topics WHERE paper=:p AND position=:i',p=paper,i=i).first():
                continue
            query(db,'''INSERT INTO topics(org,creator,name,skill) VALUES(:o,:m,:n,:s)
                     ON CONFLICT DO NOTHING''',o=m.org,m=m.id,n=label.name,s=label.skill)
            count+=query(db,'''INSERT INTO question_topics(paper,position,topic)
                SELECT :p,:i,id FROM topics WHERE org=:o AND name=:n AND skill=:s AND NOT archived RETURNING topic''',
                p=paper,i=i,o=m.org,n=label.name,s=label.skill).first() is not None
        return dict(count=count,remaining=len(pending)-count)


def install(router,ME,DB,teacher,attempt,manage,require,audit):
    path='/{paper}/reviews/{student}/tailored'

    @router.post(path)
    def prepare(room:UUID,paper:UUID,student:UUID,version:int,m=ME,db=DB):
        teacher(db,m,room,paper)
        attempt(db,room,paper,student)
        manage(db,m,room,'publish')
        def current():
            return query(db,'''SELECT d.id,d.items,t.name FROM tailored_sets d JOIN topics t ON t.id=d.topic
                WHERE d.paper=:p AND d.student=:s AND d.version=:v AND d.run IS NULL''',p=paper,s=student,v=version).first()
        mark=query(db,'''SELECT version,released FROM marks WHERE paper=:p AND student=:s
                      ORDER BY version DESC LIMIT 1''',p=paper,s=student).first()
        require(mark and mark.released and mark.version==version)
        draft=current()
        if draft:
            return draft
        if query(db,'SELECT 1 FROM tailored_sets WHERE paper=:p AND student=:s AND version=:v',p=paper,s=student,v=version).first():
            raise HTTPException(409,'该成绩版本的专项练习已发放')
        rows=query(db,'''WITH latest AS (
            SELECT DISTINCT ON (g.paper) g.paper,g.scores,p.questions FROM marks g JOIN papers p ON p.id=g.paper
            WHERE g.student=:s AND p.room=:r AND g.released IS NOT NULL ORDER BY g.paper,g.version DESC)
            SELECT l.paper,t.id,t.name,t.skill,l.questions->q.position AS question,
                   (l.scores->>q.position)::int AS score
            FROM latest l JOIN question_topics q ON q.paper=l.paper JOIN topics t ON t.id=q.topic
            WHERE NOT t.archived ORDER BY t.id,l.paper,q.position''',s=student,r=room).all()
        stats={}
        for x in rows:
            stat=stats.setdefault(x.id,dict(earned=0,total=0,misses=[]))
            stat['earned']+=x.score
            stat['total']+=x.question['points']
            if x.paper==paper and x.score<x.question['points']:
                stat['misses'].append(x)
        candidates=[v for v in stats.values() if v['misses']]
        if not candidates:
            raise HTTPException(422,'没有已标注的失分题，请检查知识点标注')
        weak=min(candidates,key=lambda v:(v['earned']/v['total'],-len(v['misses'])))
        point=weak['misses'][0]
        with tasklog.track(m,'tailored',room):
            tasklog.step('选择本次失分且历史得分率最低的知识点')
            result=model(db,m,'generate','仅供教师审核。根据失分题和历史得分率，设计三道由浅入深、情境不同的新英语单选题。'
                '题目独立完整，不照抄原题，不含答案提示或解析。只返回 {"items":[{"stem":"题干","options":["A内容","B内容","C内容"],"key":0}]}，'
                '每题三个不同选项，key 为正确选项下标 0 至 2。',
                dict(topic=point.name,skill=point.skill,percent=round(100*weak['earned']/weak['total']),
                     mistakes=[x.question['stem'][:1000] for x in weak['misses'][:5]]))
            try:
                data=Draft.model_validate(result)
                originals={x.question['stem'].strip().casefold() for x in rows}
                if any(item.stem.casefold() in originals for item in data.items):
                    raise ValueError()
            except ValueError:
                raise HTTPException(502,'题目重复或格式不完整，请重新生成')
            query(db,'''INSERT INTO tailored_sets(paper,student,version,topic,items)
                  VALUES(:p,:s,:v,:t,CAST(:items AS jsonb)) ON CONFLICT DO NOTHING''',
                  p=paper,s=student,v=version,t=point.id,items=json.dumps(data.model_dump()['items']))
            draft=current()
            if not draft:
                raise HTTPException(409,'练习已发放，请刷新')
            return draft

    @router.post(path+'/{key}')
    def approve(room:UUID,paper:UUID,student:UUID,key:UUID,body:Draft,m=ME,db=DB):
        teacher(db,m,room,paper)
        manage(db,m,room,'publish')
        attempt(db,room,paper,student,True)
        row=query(db,'''SELECT d.topic,t.name FROM tailored_sets d JOIN topics t ON t.id=d.topic
            WHERE d.id=:k AND d.paper=:p AND d.student=:s AND d.run IS NULL AND NOT t.archived
            AND d.version=(SELECT max(version) FROM marks WHERE paper=:p AND student=:s)
            AND EXISTS(SELECT 1 FROM question_topics WHERE paper=:p AND topic=d.topic) FOR UPDATE OF d''',
            k=key,p=paper,s=student).first()
        if not row:
            raise HTTPException(409,'成绩或知识点已变化，或已发放，请刷新')
        run=uuid4()
        items=json.dumps(body.model_dump()['items'])
        query(db,'''INSERT INTO practice_runs(id,room,student,topic,focus,items)
            VALUES(:id,:r,:s,:t,:f,CAST(:items AS jsonb))''',id=run,r=room,s=student,t=row.topic,f='教师精选 · '+row.name,items=items)
        query(db,'UPDATE tailored_sets SET reviewer=:m,run=:id WHERE id=:k',m=m.id,id=run,k=key)
        audit(db,m,'approve-practice',key)
        return dict(ok=True)
