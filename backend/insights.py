import tailored
import tasklog
import practice
import revision
import io
import json
from collections import defaultdict
from uuid import UUID

import ai
import xlsxwriter
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, ConfigDict
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

from db import query

SKILLS = ['词汇', '语法', '听力', '口语', '阅读', '写作']
PRACTICE = ['按词义分组，每天听写五个单词', '每天写三个例句，并标出句中的语法结构',
            '短句听两遍，记下关键词再核对', '跟读一段短文，录音对照重音和停顿',
            '每读完一段，用一句话概括主旨', '写一段五句话的短文，再检查时态和拼写']


class Topic(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1,max_length=36,pattern=r'^[^\x00-\x1f]+$')
    skill: str


class Revision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    content: str = Field(min_length=1,max_length=1500)


def pct(n,d):
    return round(100*n/d,1) if d else None


def summarize(rows, mapping):
    groups = {}
    points = defaultdict(list)
    skills = {s: [] for s in SKILLS}
    full = count = submitted = 0
    marks = []
    for row in rows:
        g = groups.setdefault(row.paper,dict(title=row.title,category=row.category,opens=row.opens,
                              assigned=0,submitted=0,values=[],items=[[] for _ in row.questions]))
        g['assigned'] += 1
        if row.submitted:
            g['submitted'] += 1
            submitted += 1
        if row.scores is None:
            continue
        value = 100*row.total/sum(q['points'] for q in row.questions)
        g['values'].append(value)
        marks.append(value)
        for i,(q,score) in enumerate(zip(row.questions,row.scores,strict=True)):
            pair = (score,q['points'])
            full += score == q['points']
            count += 1
            g['items'][i].append(score == q['points'])
            labels = mapping.get((row.paper,i),[])
            for item in labels:
                points[item.skill,item.name].append(pair)
            for skill in {t.skill for t in labels}:
                skills[skill].append(pair)
    trend=[]
    for g in groups.values():
        values=g.pop('values')
        items=g.pop('items')
        trend.append(dict(**g, average=round(sum(values)/len(values),1) if values else None,
                          graded=len(values), correct=[pct(sum(v),len(v)) for v in items]))
    def metric(skill,name,pairs):
        rate=pct(sum(x for x,_ in pairs),sum(y for _,y in pairs))
        status='样本不足' if len(pairs)<5 else ('重点复习' if rate<70 else '继续巩固' if rate<85 else '掌握良好')
        return dict(skill=skill,name=name,rate=rate,n=len(pairs),status=status)
    topics=[metric(k,n,v) for (k,n),v in points.items()]
    topics.sort(key=lambda t:(t['n']<5,t['rate']))
    weakest=next((t for t in topics if t['status']=='重点复习'),None)
    tip='目前没有达到重点复习阈值的知识点。可继续积累测评样本。'
    if weakest:
        tip=f"{weakest['name']} · {weakest['n']} 次作答，得分率 {weakest['rate']}%。"+PRACTICE[SKILLS.index(weakest['skill'])]+'。'
    return dict(assigned=len(rows),submitted=submitted,completion=pct(submitted,len(rows)),
                graded=len(marks),average=round(sum(marks)/len(marks),1) if marks else None,
                accuracy=pct(full,count),trend=trend,topics=topics,tip=tip,
                skills=[metric(k,k,v) for k,v in skills.items()])


CLASS_TASKS = ['用图片示范一个词，再让学生按意义给五个词分组','并排展示两个只改了主语的例句，让学生圈出动词的变化',
               '播放同一短句两遍，第一遍听人物，第二遍记动作','示范一句日常问候，让学生换角色接话并录音自查',
               '示范如何从段落找证据，再让学生用一句话概括','展示一段短文，让学生标出主题句并补充一个细节']
HOME_TASKS = ['请孩子挑三个学过的词，指着身边的东西说一说','请孩子用 I 和 She 分别讲一个日常动作，找找两句话哪里不同',
              '一起听一小段课本录音，让孩子说说谁在做什么','和孩子轮流扮演顾客和店员，各说一句英语',
              '请孩子读一小段课文，讲讲主要内容，再指出依据','请孩子写两句今天发生的事，读给你听，再自己检查动词']


def advice(report,config=None,audience='student',statistics=False):

    # Only accept a choice of prewritten practice plans, never return raw model text.
    evidence=[dict(skill=s['skill'],rate=s['rate'],samples=s['n']) for s in report['skills']
              if s['n']>=5 and s['rate']<85]
    reason='仅查看系统统计建议' if statistics else '模型未启用或未配置'
    if not evidence:
        tasklog.fallback('无符合条件的训练项')
        return dict(source='统计建议',text=report['tip'],degraded=True,reason='暂无符合条件的训练项' if not statistics and ai.configured(config) else reason)
    focus=min(evidence,key=lambda item:(item['rate'],-item['samples']))
    teacher=audience in ('class','teacher')
    label={'class':'班级讲评','teacher':'个人辅导','parent':'家庭陪练','student':'自主练习'}[audience]
    def plan(item,days,source):
        skill=item['skill']
        idx=SKILLS.index(skill)
        basis=f"{skill}得分率 {item['rate']}%，共 {item['samples']} 次。"
        if audience=='student':
            return dict(source=source,text=f"{basis}建议连续 {days} 天练习：{PRACTICE[idx]}。第 {days} 天重做一道相关错题，检查是否掌握。")
        if teacher:
            check='用一道新题做随堂检查，按错误类型安排下一次讲评。' if audience=='class' else '请学生独立完成一道同类新题，讲出依据，记录仍需提示的步骤。'
            steps=[('课堂示范',CLASS_TASKS[idx]+'。'),('课后巩固',PRACTICE[idx]+'。'),(f'第 {days} 天复测',check)]
        else:
            steps=[('今晚 5 分钟',HOME_TASKS[idx]+'。'),('孩子卡住时','先问“你已经会哪一步了？”让孩子翻课本找线索，留一点思考时间。'),
                   (f'第 {days} 天回顾','换一个类似场景，请孩子独立试一次。把仍需帮助的地方记下来，告诉老师。')]
        return dict(source=source,text=basis,steps=steps,skill=skill,days=days)
    if statistics or not ai.configured(config):
        tasklog.fallback('模型未启用')
        return dict(plan(focus,3,'统计建议'),degraded=True,reason=reason)
    try:
        choice=ai.chat(f'场景为{label}。根据样本量和得分率选择一项优先训练的英语能力。仅返回 JSON，skill 为输入中一项能力，days 为 3 至 7 的整数。',
                       json.dumps(evidence,ensure_ascii=False),config=config)
        chosen=next(x for x in evidence if x['skill']==choice['skill'])
        days=choice['days']
        if type(days)!=int or not 3<=days<=7:
            raise ValueError()
        return dict(plan(chosen,days,'AI 选定练习计划'),degraded=False,reason='')
    except (KeyError,TypeError,ValueError,StopIteration):
        tasklog.fallback('未获得有效练习计划')
        return dict(plan(focus,3,'模型不可用 · 统计建议'),degraded=True,reason='模型调用失败或输出无效')


def workbook(rows):
    out=io.BytesIO()
    with xlsxwriter.Workbook(out,{'in_memory':True,'strings_to_formulas':False,'strings_to_urls':False}) as wb:
        sheet=wb.add_worksheet('成绩明细')
        header=wb.add_format(dict(bg_color='#10585B',font_color='white',bold=True))
        sheet.write_row(0,0,['学生','作业','分类','开放时间（北京时间）','状态','得分','满分','百分制','成绩版本'],header)
        sheet.freeze_panes(1,1)
        for col,w in enumerate([19,35,16,26,17,10,10,12,12]):
            sheet.set_column(col,col,w)
        for i,r in enumerate(rows,1):
            maximum=sum(q['points'] for q in r.questions)
            status=('已公布' if r.released else '待公布') if r.scores is not None else ('待复核' if r.submitted else '未交')
            sheet.write_row(i,0,[r.name,r.title,r.category,r.opens,status,r.total,maximum,
                               pct(r.total,maximum) if r.scores is not None else None,r.version])
        sheet.autofilter(0,0,len(rows),8)
    return Response(out.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    headers={'Content-Disposition':'attachment; filename="grades.xlsx"'})


pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))


def document(report):
    out=io.BytesIO()
    pdf=Canvas(out,pagesize=(595,842))
    pdf.setTitle('青禾英语学习报告')
    y=0
    def page():
        nonlocal y
        if y:
            pdf.showPage()
        pdf.setFillColorRGB(.02,.33,.31)
        pdf.rect(0,767,595,75,fill=1,stroke=0)
        pdf.setFont('STSong-Light',21)
        pdf.setFillColorRGB(1,1,1)
        pdf.drawString(38,797,'青禾英语    /    学习报告')
        pdf.setFont('STSong-Light',10)
        pdf.drawRightString(550,797,'第 %d 页'%pdf.getPageNumber())
        y=739
    def line(text,bold=False):
        nonlocal y
        if y<(106 if bold else 62): page()
        text=text.replace('·',' / ').replace('—','暂缺')
        if bold: y-=9
        size=15 if bold else 12
        pdf.setFont('STSong-Light',size)
        pdf.setFillColorRGB(*((.02,.42,.36) if bold else (.1,.2,.27)))
        part=''
        for ch in text.replace('\n',' '):
            if pdf.stringWidth(part+ch,'STSong-Light',size)>502:
                line(part,bold)
                part=''
            part+=ch
        pdf.setFont('STSong-Light',size)
        pdf.drawString(38,y,part)
        y-=30 if bold else 23
    def rate(v):
        return '暂无数据' if v is None else str(v)+'%'
    page()
    line(report['room']+'   /   '+report['name']+'   /   '+report['period'],True)
    line(report['scope']+'   ·   按作业开放时间统计，成绩按百分制折算。')
    line(f"提交 {report['submitted']} / {report['assigned']}     平均分 {report['average'] if report['average'] is not None else '—'}     满分题占比 {rate(report['accuracy'])}")
    line(f"累计授课 {len(report['lessons'])} 课"+('' if report['group'] else f"     学生自报已学 {sum(bool(x.completed) for x in report['lessons'])} 课"))
    for title,key in [('六项能力','skills'),('知识点','topics')]:
        line(title,True)
        for s in report[key]:
            if y<62: page()
            pdf.setFillColorRGB(.10,.21,.30)
            pdf.setFont('STSong-Light',12)
            label=s['name'].replace('·',' / ')
            if pdf.stringWidth(label,'STSong-Light',12)>137:
                line(label)
                label=s['skill']
            pdf.drawString(38,y,label)
            pdf.setFillColorRGB(.88,.93,.92)
            pdf.roundRect(185,y,105,7,3,fill=1,stroke=0)
            pdf.setFillColorRGB(.01,.5,.4)
            if s['rate']:
                pdf.rect(185,y,1.05*s['rate'],7,fill=1,stroke=0)
            pdf.drawString(304,y,rate(s['rate']))
            pdf.drawString(379,y,f"{s['n']} 次有效作答")
            pdf.drawRightString(550,y,s['status'])
            y-=23
    line('复习建议',True)
    line(report['tip'])
    line('作业记录',True)
    for r in report['trend']:
        result=str(r['average']) if r['average'] is not None else '暂无成绩'
        line(f"{r['opens'][:10]}    {r['title']}    已交 {r['submitted']}/{r['assigned']}    百分制得分 {result}")
    pdf.save()
    return Response(out.getvalue(),media_type='application/pdf',
                    headers={'Content-Disposition':'attachment; filename="report.pdf"'})


def routes(ME,DB,manage,require,audit):
    router=APIRouter(prefix='/api/v1/classes/{room}/insights')

    def editor(db,m,room):
        require(m.role=='teacher')
        manage(db,m,room,'publish')

    @router.get('/catalog')
    def catalog(room:UUID,m=ME,db=DB):
        editor(db,m,room)
        return dict(topics=query(db,'SELECT id,name,skill,archived,creator=:m AS mine FROM topics WHERE org=:o ORDER BY skill,name',
                                 o=m.org,m=m.id).all(),
                    papers=query(db,'SELECT id,title,questions,published FROM papers WHERE room=:r AND owner=:m ORDER BY due DESC',
                                 r=room,m=m.id).all(),
                    tags=query(db,'''SELECT t.* FROM question_topics t JOIN papers p ON p.id=t.paper
                              WHERE p.room=:r AND p.owner=:m''',r=room,m=m.id).all())

    @router.post('/recognize/{paper}')
    def recognize(room:UUID,paper:UUID,m=ME,db=DB):
        editor(db,m,room)
        return tailored.recognize(db,m,room,paper,require,Topic,SKILLS)

    @router.get('/assigned')
    def assigned(room:UUID,m=ME,db=DB):
        require(m.role=='student' and query(db,'SELECT 1 FROM access WHERE room=:r AND member=:s',r=room,s=m.id).first())
        return query(db,"""SELECT r.id,r.focus,p.title FROM practice_runs r JOIN tailored_sets d ON d.run=r.id
            JOIN papers p ON p.id=d.paper WHERE r.room=:r AND r.student=:s AND r.finished IS NULL
            ORDER BY r.created DESC""",r=room,s=m.id).all()

    @router.post('/assigned/{key}')
    def begin(room:UUID,key:UUID,m=ME,db=DB):
        practice.authorize(db,m,room,require)
        row=query(db,"""SELECT r.focus,r.items FROM practice_runs r JOIN tailored_sets d ON d.run=r.id
            WHERE r.id=:k AND r.room=:r AND r.student=:s AND r.finished IS NULL""",r=room,s=m.id,k=key).first()
        require(row)
        return dict(id=key,focus=row.focus,source='小禾出题 · 教师已审核',
                    items=[dict(stem=x['stem'],options=x['options']) for x in row['items']])

    @router.post('/topics')
    def add(room:UUID,body:Topic,m=ME,db=DB):
        editor(db,m,room)
        if body.skill not in SKILLS:
            raise HTTPException(422,'能力分类无效')
        return query(db,'INSERT INTO topics(org,creator,name,skill) VALUES(:o,:m,:n,:s) RETURNING id',
                     o=m.org,m=m.id,n=body.name,s=body.skill).one()

    @router.put('/topics/{topic}')
    def archive(room:UUID,topic:UUID,archived:bool,m=ME,db=DB):
        editor(db,m,room)
        require(query(db,'UPDATE topics SET archived=:a WHERE creator=:m AND id=:t RETURNING id',
                      a=archived,m=m.id,t=topic).first())
        return {'ok':True}

    @router.put('/tags/{paper}/{position}')
    def tag(room:UUID,paper:UUID,position:int,body:list[UUID],m=ME,db=DB):
        editor(db,m,room)
        row=query(db,'SELECT questions FROM papers WHERE id=:p AND room=:r AND owner=:m FOR UPDATE',
                  p=paper,r=room,m=m.id).first()
        require(row and 0<=position<len(row.questions))
        if len(set(body))>10:
            raise HTTPException(422,'每题最多 10 个知识点')
        for topic in set(body):
            require(query(db,'''SELECT id FROM topics WHERE id=:t AND org=:o AND
                 (NOT archived OR EXISTS(SELECT 1 FROM question_topics WHERE paper=:p AND position=:i AND topic=:t))''',
                 t=topic,o=m.org,p=paper,i=position).first())
        query(db,'DELETE FROM question_topics WHERE paper=:p AND position=:i',p=paper,i=position)
        for topic in set(body):
            query(db,'INSERT INTO question_topics VALUES(:p,:i,:t)',p=paper,i=position,t=topic)
        audit(db,m,'tag',f'{paper}/{position}')
        return {'ok':True}

    @router.put('/study/{lesson}')
    def study(room:UUID,lesson:UUID,done:bool,m=ME,db=DB):
        require(m.role=='student')
        require(query(db,'''SELECT 1 FROM progress p JOIN access a ON a.room=p.room
                  WHERE a.member=:s AND p.room=:r AND p.lesson=:l''',s=m.id,r=room,l=lesson).first())
        if done:
            query(db,'INSERT INTO study_log(room,lesson,student) VALUES(:r,:l,:s) ON CONFLICT DO NOTHING',r=room,l=lesson,s=m.id)
        else:
            query(db,'DELETE FROM study_log WHERE room=:r AND lesson=:l AND student=:s',r=room,l=lesson,s=m.id)
        return {'ok':True}

    @router.post('/corrections/{paper}/{position}')
    def correct(room:UUID,paper:UUID,position:int,body:Revision,m=ME,db=DB):
        require(m.role=='student')
        row=query(db,'''SELECT p.questions,g.scores FROM papers p JOIN marks g ON p.id=g.paper
          JOIN access a ON a.room=p.room AND a.member=g.student WHERE g.student=:s AND p.id=:p AND p.room=:r
          AND p.show_keys AND g.released IS NOT NULL ORDER BY g.version DESC LIMIT 1''',s=m.id,p=paper,r=room).first()
        require(row and 0<=position<len(row.scores) and row.scores[position]<row.questions[position]['points'])
        return query(db,'''INSERT INTO corrections(paper,student,position,content)
                         VALUES(:p,:s,:i,:c) RETURNING id,position,content,created,paper''',
                     p=paper,s=m.id,i=position,c=body.content).one()

    @router.get('/corrections')
    def history(room:UUID,m=ME,db=DB):
        require(m.role=='student')
        return query(db,'''SELECT c.id,c.paper,c.position,c.content,c.created FROM corrections c
                 JOIN papers p ON p.id=c.paper JOIN access a ON a.room=p.room AND a.member=c.student
                 WHERE c.student=:s AND p.room=:r AND p.show_keys ORDER BY c.created DESC''',s=m.id,r=room).all()

    @router.get('')
    def report(room:UUID,student:UUID|None=None,days:int=28,output:str='view',m=ME,db=DB):
        return build_report(room,student,days,output,m,db)

    def build_report(room,student,days,output,m,db,group_plan=False):
        if days not in (0,7,28,90) or output not in ('view','pdf','xlsx'):
            raise HTTPException(422,'无效报告选项')
        teacher=m.role=='teacher'
        if teacher:
            manage(db,m,room,('publish','grade') if group_plan else 'grade')
        if output=='xlsx':
            require(teacher)
        if teacher and output!='view':
            manage(db,m,room,'export')
        room_row=query(db,'SELECT name FROM classes WHERE id=:r AND org=:o',r=room,o=m.org).first()
        require(room_row)
        name='班级整体'
        if student:
            person=query(db,'''SELECT u.name FROM members x JOIN users u ON u.id=x.account
             WHERE x.active AND x.role='student' AND x.id=:s
             AND (EXISTS(SELECT 1 FROM access WHERE member=x.id AND room=:r)
               OR EXISTS(SELECT 1 FROM attempts a JOIN papers p ON p.id=a.paper
                         WHERE a.student=x.id AND p.room=:r AND p.opens<=a.departed_at))
             AND (:staff OR x.id=:m OR EXISTS(SELECT 1 FROM guardians WHERE parent=:m AND child=x.id))''',
             s=student,r=room,staff=teacher,m=m.id).first()
            require(person)
            name=person.name
        else:
            require(teacher)
        rows=query(db,'''SELECT p.id paper,p.title,p.category,p.questions,u.name,a.student,a.submitted,
            to_char(p.opens AT TIME ZONE 'Asia/Shanghai','YYYY-MM-DD HH24:MI') opens,
            g.total,g.scores,g.version,g.released
            FROM papers p JOIN attempts a ON p.id=a.paper JOIN members x ON x.id=a.student
            JOIN users u ON u.id=x.account
            LEFT JOIN LATERAL (SELECT total,scores,released,version FROM marks
            WHERE paper=p.id AND student=a.student AND (:staff OR released IS NOT NULL)
            ORDER BY version DESC LIMIT 1) g ON true
            WHERE p.room=:r AND p.published IS NOT NULL AND p.opens<=now() AND x.active AND (a.departed_at IS NULL OR p.opens<=a.departed_at)
            AND (:days=0 OR p.opens>=now()-make_interval(days=>:days))
            AND (:whole OR a.student=:s) ORDER BY p.opens,p.id,u.name''',
            staff=teacher and not group_plan,r=room,days=days,whole=not student,s=student or m.id).all()
        if output=='xlsx':
            audit(db,m,'export-grades',room)
            return workbook(rows)
        mapping=defaultdict(list)
        for item in query(db,'''SELECT qt.paper,qt.position,t.id,t.skill,t.name FROM question_topics qt
           JOIN topics t ON qt.topic=t.id JOIN papers p ON p.id=qt.paper WHERE p.room=:r''',r=room):
            mapping[item.paper,item.position].append(item)
        data=summarize(rows,mapping)
        if not teacher:
            for entry in data['trend']:
                entry.pop('correct')
        lessons=query(db,'''SELECT p.lesson,p.taught,b.title book,l.unit,l.title,s.completed
               FROM progress p JOIN lessons l ON l.id=p.lesson JOIN books b ON b.id=l.book
               LEFT JOIN study_log s ON s.room=p.room AND s.lesson=p.lesson AND s.student=:s
               WHERE p.room=:r AND (:staff OR s.completed IS NOT NULL OR EXISTS(
               SELECT 1 FROM access WHERE room=:r AND member=:s))
               ORDER BY p.taught DESC,l.position''',s=student or m.id,r=room,staff=teacher).all()
        data.update(room=room_row.name,name=name,group=not student,lessons=lessons,
                    period=f'近 {days} 天' if days else '全部时间',
                    scope='教师版 · 最新确认成绩' if teacher else '家庭版 · 仅已公布成绩')
        if output=='pdf':
            audit(db,m,'report-pdf',student or room)
            return document(data)
        # Count each lost item once even if the question has multiple topic tags.
        errors=untagged=0
        affected=defaultdict(set)
        lost=defaultdict(int)
        for row in rows:
            if row.scores is None:
                continue
            for i,score in enumerate(row.scores):
                if score>=row.questions[i]['points']:
                    continue
                errors+=1
                tags=mapping[row.paper,i]
                untagged+=not tags
                for tag in tags:
                    affected[tag.id].add(row.student)
                    lost[tag.id]+=1
        ids={(t.skill,t.name):t.id for tags in mapping.values() for t in tags}
        runs=query(db,"""SELECT d.topic,count(DISTINCT d.student) learners,count(*) rounds,
                    sum(cardinality(d.scores)) attempted,sum(cardinality(array_positions(d.scores,true))) passed
                    FROM practice_runs d
                    JOIN members x ON x.id=d.student AND x.active
                    WHERE d.room=:r AND (:whole OR d.student=:s) AND d.finished IS NOT NULL
                    AND (:days=0 OR d.finished>=now()-make_interval(days=>:days))
                    GROUP BY d.topic""",r=room,whole=not student,s=student or m.id,days=days)
        progress={r.topic:dict(r) for r in runs}
        for t in data['topics']:
            key=ids[t['skill'],t['name']]
            t.update(id=key,missed=lost[key],affected=len(affected[key]),practice=progress.get(key),
                     guidance=PRACTICE[SKILLS.index(t['skill'])])
        if m.role=='parent':
            data['week']=dict(query(db,"""SELECT count(*) FILTER(WHERE finished>=now()-interval '7 days') AS rounds,
                count(*) FILTER(WHERE finished>=now()-interval '7 days' AND scores=ARRAY[true,true,true]) AS perfect,
                count(*) FILTER(WHERE finished<now()-interval '7 days') AS previous
                FROM practice_runs WHERE room=:r AND student=:s AND finished>=now()-interval '14 days'""",
                r=room,s=student).one())
        if teacher and not student:
            common=sorted((t for t in data['topics'] if t['affected']>=2),key=lambda t:-t['affected'])
            data['discussion']=[dict(name=t['name'],count=t['affected'],action=CLASS_TASKS[SKILLS.index(t['skill'])])
                                for t in common[:3]]
        data.update(errors=errors,untagged=untagged,review=revision.plan(db,room,student))
        return data

    @router.post('/practice/{topic}')
    def start_practice(room:UUID,topic:UUID,days:int=28,generate:bool=False,m=ME,db=DB):
        practice.authorize(db,m,room,require)
        data=report(room,m.id,days,'view',m,db)
        item=next((x for x in data['topics'] if x['id']==topic and x['missed']),None)
        require(item)
        if generate:
            return practice.generate(db,m,room,item,require)
        return practice.start(db,m,room,item,require)

    @router.post('/practice/{key}/submit')
    def submit_practice(room:UUID,key:UUID,body:practice.Submission,m=ME,db=DB):
        return practice.submit(db,m,room,key,body.answers,require)

    @router.post('/plan')
    def plan(room:UUID,student:UUID|None=None,days:int=28,statistics:bool=False,m=ME,db=DB):
        if m.role!='teacher':
            require(query(db,'SELECT 1 FROM access WHERE room=:r AND member=:s',r=room,s=student).first())
        data=build_report(room,student,days,'view',m,db,group_plan=not student)
        if statistics:
            require(m.role=='teacher')
            return advice(data,audience='teacher' if student else 'class',statistics=True)
        with tasklog.track(m,'insight',room):
            return advice(data,ai.settings(db,m.org,'insight'),'class' if not student else m.role)

    return router
