import tasklog
import io
import json
from typing import Literal, TypedDict
from uuid import UUID

from fastapi import APIRouter, HTTPException
from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt
from pydantic import BaseModel, Field, ConfigDict

import ai
import classroom
import knowledge
import teaching
import papers
from db import query


class Task(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)
    agent:Literal['lesson','generate','manage']
    topic:str=Field(min_length=1,max_length=600)
    count:int=Field(default=5,ge=1,le=15)
    specialties:list[str]=Field(default_factory=list,max_length=2)


class Slide(BaseModel):
    title:str=Field(min_length=1,max_length=45)
    text:str=Field(min_length=1,max_length=260)
    script:str=Field(min_length=1,max_length=1800)


class Plan(BaseModel):
    plan:str=Field(min_length=1,max_length=5000)
    slides:list[Slide]=Field(min_length=1,max_length=14)


class Report(BaseModel):
    plan:str=Field(min_length=1,max_length=5000)


class State(TypedDict,total=False):
    context:dict
    raw:dict
    draft:dict


def evidence(db,m,room,task):
    progress=query(db,"""SELECT b.title book,l.unit,l.title,p.taught FROM class_books cb
        JOIN books b ON cb.book=b.id JOIN lessons l ON l.book=b.id
        LEFT JOIN progress p ON p.room=cb.room AND p.lesson=l.id WHERE cb.room=:r
        ORDER BY p.taught DESC NULLS LAST,b.title,l.position LIMIT 30""",r=room).all()
    totals=query(db,"""SELECT count(*) assigned,count(a.submitted) submitted FROM attempts a
        JOIN papers p ON p.id=a.paper JOIN access x ON x.room=p.room AND x.member=a.student
        WHERE p.room=:r AND p.published>=now()-interval '28 days'""",r=room).one()
    skills=query(db,"""SELECT t.name topic,count(*) samples,
        round(100*sum((g.scores->>q.position)::int)::numeric/
            nullif(sum((p.questions->q.position->>'points')::int),0),1) rate
        FROM papers p JOIN question_topics q ON q.paper=p.id JOIN topics t ON t.id=q.topic
        JOIN attempts a ON a.paper=p.id JOIN access x ON x.room=p.room AND x.member=a.student
        JOIN LATERAL (SELECT scores,released FROM marks WHERE student=a.student AND paper=p.id
          ORDER BY version DESC LIMIT 1) g ON g.released IS NOT NULL
        WHERE p.room=:r AND p.published>=now()-interval '28 days'
        GROUP BY t.id,t.name ORDER BY rate LIMIT 8""",r=room).all()
    return dict(topic=task.topic,lessons=[dict(r) for r in progress],last28days=dict(totals),
                skills=[dict(r) for r in skills],sources=knowledge.search(db,m,task.topic,room))


def workflow(db,m,room,task,cfg):
    def retrieve(state):
        tasklog.step('汇总班级进度与学情')
        return {'context':evidence(db,m,room,task)}

    def compose(state):
        tasklog.step('组装教学要求',f'启用 {len(cfg.skills)} 项技能')
        schema={'manage':Report,'lesson':Plan,'generate':papers.Sheet}[task.agent]
        action={'manage':'给教师提供进度分析及下节课建议。不要捏造数据。',
                'lesson':'编写课堂教学计划与英语课件，每页配简短中文讲稿。不得出现试题答案或解析。',
                'generate':f'出 {task.count} 道英语题，选择题 options 不带字母，key 只写大写字母。题面不含答案。'}[task.agent]
        prompt=action+'优先使用本班教材和已学内容。样本不足5次不作确定性诊断。按此 JSON Schema 输出：'+json.dumps(schema.model_json_schema())
        try:
            return {'raw':ai.chat(prompt,json.dumps(state['context'],default=str,ensure_ascii=False),config=cfg,timeout=60)}
        except ValueError:
            raise HTTPException(502,'模型调用失败，请检查模型设置及服务状态')

    def validate(state):
        try:
            raw=state['raw']
            if task.agent=='generate':
                sheet=papers.Sheet.model_validate(raw)
                if len(sheet.questions)!=task.count or len({q.stem for q in sheet.questions})!=task.count:
                    raise ValueError()
                for q in sheet.questions:
                    if any(papers.answer_marker(t) for t in [q.stem,*q.options]):
                        raise ValueError()
                    if q.options:
                        q.kind='choice'
                    if q.kind=='choice' and (len(q.options)<2 or len(set(q.options))!=len(q.options)
                            or not all(q.options) or q.key not in list('ABCDEFGH'[:len(q.options)])):
                        raise ValueError()
                draft=sheet.model_dump()
            elif task.agent=='lesson':
                plan=Plan.model_validate(raw)
                for slide in plan.slides:
                    if any(classroom.risky(t) for t in [slide.title,slide.text,slide.script]):
                        raise ValueError()
                draft=plan.model_dump()
            else:
                draft=Report.model_validate(raw).model_dump()
            draft['sources']=[s['source'] for s in state['context']['sources']]
            return {'draft':draft}
        except ValueError:
            raise HTTPException(502,'草稿未通过格式或内容检查，请调整要求后重试') from None

    graph=StateGraph(State)
    graph.add_node('retrieve',retrieve)
    graph.add_node('compose',compose)
    graph.add_node('validate',validate)
    graph.add_edge(START,'retrieve')
    graph.add_edge('retrieve','compose')
    graph.add_edge('compose','validate')
    graph.add_edge('validate',END)
    with tracing_context(enabled=False):
        return graph.compile().invoke({'context':{}})['draft']


def presentation(slides):
    deck=Presentation()
    deck.slide_width=Inches(13.33)
    for i,item in enumerate(slides,1):
        page=deck.slides.add_slide(deck.slide_layouts[6])
        page.background.fill.solid()
        page.background.fill.fore_color.rgb=RGBColor.from_string('F1F8F6')
        for top,height,text,size,color in [
                (.5,.5,f'QINGHE    /    ENGLISH                                        {i:02}',16,'007965'),
                (1.25,1.6,item.title,32,'15394B'),(3,4,item.text,21,'15394B')]:
            frame=page.shapes.add_textbox(Inches(.9),Inches(top),Inches(11.5),Inches(height)).text_frame
            frame.word_wrap=True
            frame.text=text
            for paragraph in frame.paragraphs:
                paragraph.font.size=Pt(size)
                paragraph.font.color.rgb=RGBColor.from_string(color)
        page.notes_slide.notes_text_frame.text=item.script
    stream=io.BytesIO()
    deck.save(stream)
    return stream.getvalue()


def routes(ME,DB,manage,require,audit):
    router=APIRouter(prefix='/api/v1/classes/{room}/agents')

    @router.post('')
    def run(room:UUID,body:Task,m=ME,db=DB):
        require(m.role=='teacher' or (m.role=='admin' and body.agent=='manage'))
        manage(db,m,room)
        manage(db,m,room,'grade')
        with tasklog.track(m,body.agent,room):
            cfg=ai.settings(db,m.org,body.agent)
            cfg.skills+=teaching.selected(db,m.org,body.agent,body.specialties)
            if not ai.configured(cfg):
                raise HTTPException(503,'该助手未启用或尚未配置模型')
            result=workflow(db,m,room,body,cfg)
            tasklog.step('复核权限与记录操作')
            manage(db,m,room)
            manage(db,m,room,'grade')
            audit(db,m,'生成草稿 · '+ai.agents[body.agent][0],room)
            return result

    @router.post('/deck')
    def save(room:UUID,body:Plan,m=ME,db=DB):
        require(m.role=='teacher')
        manage(db,m,room)
        pages=[dict(text=s.title+'\n'+s.text,script=s.script,approved=False) for s in body.slides]
        if any(classroom.risky(p['text']) or classroom.risky(p['script']) for p in pages):
            raise HTTPException(422,'请先移除答案和解析')
        source=[dict(text=p['text'],restricted=False) for p in pages]
        row=query(db,"""INSERT INTO decks(org,room,teacher,title,filename,original,source,pages)
             VALUES(:o,:r,:m,:t,'lesson.pptx',:raw,cast(:s as jsonb),cast(:p as jsonb)) RETURNING id""",
             o=m.org,r=room,m=m.id,t=body.slides[0].title,raw=presentation(body.slides),
             s=json.dumps(source),p=json.dumps(pages)).one()
        audit(db,m,'保存课件草稿',row.id)
        return row

    return router
