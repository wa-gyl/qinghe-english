import tasklog
import ai
import hashlib
from starlette.concurrency import run_in_threadpool
import secrets
import os
from uuid import UUID
from fastapi import FastAPI, HTTPException, Request, Response, Depends
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated, Literal
from datetime import date
from urllib.parse import quote
from sqlalchemy.exc import IntegrityError
from argon2.exceptions import VerifyMismatchError
from db import engine, query, hasher, root

app=FastAPI(title='青禾英语',docs_url=None,redoc_url=None)
@app.exception_handler(RequestValidationError)
async def invalid_input(request,exc):
    if request.method=='PUT' and request.scope['route'].name=='save_paper':
        return JSONResponse(papers.input_errors(exc.errors()),422)
    return JSONResponse({"detail":"请检查输入内容"},422)

api='/api/v1'
dummy=hasher.hash(secrets.token_hex())
permissions=['view','publish','grade','record','edit','export','approve','teach']

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

@app.middleware('http')
async def guard(request:Request,call_next):
    if request.method not in ('GET','HEAD') and request.headers.get('X-Qinghe')!='1':
        response=JSONResponse({'detail':'请求来源无效'},403)
    else:
        response=await call_next(request)
    asset=request.url.path.startswith('/assets/') and response.status_code==200
    response.headers['Cache-Control']='public, max-age=31536000, immutable' if asset else 'no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['Content-Security-Policy']=("default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
        "object-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
        "media-src 'self' blob: data:; worker-src 'self' blob:; form-action 'self'")
    response.headers['X-Frame-Options']='DENY'
    return response

def connection():
    with engine.begin() as db:
        yield db
DB=Depends(connection,scope='function')

def current(request:Request,db=DB):
    m=query(db,'''SELECT m.id,m.org,m.role,m.account,u.name,o.name institution
      FROM sessions s JOIN members m ON s.member=m.id JOIN users u ON u.id=m.account
      JOIN organizations o ON m.org=o.id WHERE s.token_hash=:t AND m.active AND s.expires>now()''',
      t=digest(request.cookies.get('sid',''))).first()
    if not m:
        raise HTTPException(401,'请重新登录')
    return m
ME=Depends(current)

class Credentials(BaseModel):
    login:str=Field(min_length=1,max_length=80)
    password:str=Field(min_length=1,max_length=128)
    replacement:str|None=Field(default=None,min_length=10,max_length=128)

@app.post(api+'/auth/login')
def login(body:Credentials,response:Response,request:Request,db=DB):
    key=body.login.strip()
    source=request.client.host
    query(db,'SELECT pg_advisory_xact_lock(hashtext(:ip))',ip=source)
    query(db,"DELETE FROM failures WHERE since<clock_timestamp()-interval '10 minutes'")
    limits=query(db,'''SELECT count(*) total,count(*) FILTER(WHERE login=:l) own
                       FROM failures WHERE source=:ip''',ip=source,l=key).one()
    if limits.own>=8 or limits.total>=40:
        return JSONResponse({'detail':'尝试过多，请稍后重试'},429)
    row=query(db,'''SELECT m.id,m.active,m.approval,u.id account,u.password_hash,u.reset_until,u.reset_until<=now() expired FROM users u JOIN members m ON m.account=u.id
       WHERE u.login=:l ORDER BY m.active DESC,m.id LIMIT 1 FOR UPDATE OF u''',l=key).first()
    try:
        hasher.verify(row.password_hash if row else dummy,body.password)
    except VerifyMismatchError:
        query(db,'INSERT INTO failures(login,source,since) VALUES(:l,:ip,clock_timestamp())',l=key,ip=source)
        return JSONResponse({'detail':'账号或密码不正确'},401)
    query(db,'DELETE FROM failures WHERE login=:l AND source=:ip',l=key,ip=source)
    if not row.active:
        reason={'pending':'教师账号待审核，请联系管理员通过审核后再登录',
                'rejected':'教师账号审核未通过，请联系管理员'}
        return JSONResponse({'detail':reason.get(row.approval,'账号未启用，请联系管理员')},403)
    if row.reset_until:
        if row.expired:
            raise HTTPException(403,'临时密码已过期，请联系管理员')
        if not body.replacement:
            return {'reset':True}
        if body.replacement==body.password:
            raise HTTPException(422,'新密码不能与临时密码相同')
        query(db,'UPDATE users SET password_hash=:h,reset_until=NULL WHERE id=:u',
              h=hasher.hash(body.replacement),u=row.account)
        audit(db,row,'完成初次改密',row.id)
    token=secrets.token_urlsafe(32)
    query(db,'DELETE FROM sessions WHERE token_hash=:t OR expires<=now()',t=digest(request.cookies.get('sid','')))
    query(db,'INSERT INTO sessions(token_hash,member) VALUES(:t,:m)',t=digest(token),m=row.id)
    response.set_cookie('sid',token,max_age=28800,httponly=True,samesite='strict',secure=bool(os.getenv('CODESPACES')) or request.url.scheme=='https')
    return {'ok':True}

@app.post(api+'/auth/logout')
def logout(request:Request,response:Response,db=DB):
    query(db,'DELETE FROM sessions WHERE token_hash=:t',t=digest(request.cookies.get('sid','')))
    response.delete_cookie('sid')
    return {'ok':True}

class Password(BaseModel):
    current:str=Field(max_length=128)
    new:str=Field(min_length=10,max_length=128)

@app.put(api+'/me/password')
def change(body:Password,m=ME,db=DB):
    h=query(db,'SELECT password_hash FROM users WHERE id=:u FOR UPDATE',u=m.account).one().password_hash
    try:
        hasher.verify(h,body.current)
    except VerifyMismatchError:
        raise HTTPException(400,'当前密码不正确')
    query(db,'UPDATE users SET password_hash=:h WHERE id=:u',h=hasher.hash(body.new),u=m.account)
    query(db,'DELETE FROM sessions WHERE member IN (SELECT id FROM members WHERE account=:u)',u=m.account)
    return {'ok':True}

@app.get(api+'/me')
def me(m=ME,db=DB):
    people=[]
    if m.role=='admin':
        people=query(db,'''SELECT m.id,u.name,m.role,u.login FROM members m JOIN users u ON m.account=u.id
          WHERE m.org=:o AND m.active ORDER BY m.role,u.name''',o=m.org).all()
    if m.role=='parent':
        people=query(db,'''SELECT m.id,u.name,m.role FROM guardians g JOIN members m ON m.id=g.child
          JOIN users u ON m.account=u.id WHERE g.parent=:p AND m.active''',p=m.id).all()
    archives=[]
    if m.role in ('student','parent'):
        archives=query(db,'''SELECT DISTINCT c.id,c.name,a.student,u.name learner FROM attempts a
          JOIN papers p ON p.id=a.paper JOIN classes c ON c.id=p.room
          JOIN members s ON s.id=a.student JOIN users u ON u.id=s.account
          WHERE c.org=:o AND s.active AND a.departed_at IS NOT NULL AND p.opens<=a.departed_at
          AND (s.id=:m OR EXISTS(SELECT 1 FROM guardians WHERE parent=:m AND child=s.id))
          ORDER BY c.name,u.name''',o=m.org,m=m.id).all()
    return dict(m,people=people,rooms=rooms(m,db),archives=archives,
                specialties=teaching.available(db,m.org) if m.role=='teacher' else [])

def rooms(m,db):
    return query(db,'''SELECT c.id,c.name,a.permissions FROM classes c
      LEFT JOIN access a ON a.room=c.id AND a.member=:m
      WHERE c.org=:o AND (:role='admin' OR (:role='student' AND a.member IS NOT NULL)
      OR (:role='teacher' AND 'view'=ANY(a.permissions))
      OR EXISTS(SELECT 1 FROM guardians g JOIN access x ON x.member=g.child
        JOIN members child ON child.id=g.child WHERE child.active AND x.room=c.id AND g.parent=:m))
      ORDER BY c.name''',o=m.org,m=m.id,role=m.role).all()

@app.get(api+'/classes/{room}')
def detail(room:UUID,m=ME,db=DB):
    if room not in [r.id for r in rooms(m,db)]:
        raise HTTPException(403,'无权查看此班级')
    return query(db,'''SELECT a.member,u.name,a.role,a.permissions FROM access a JOIN members x
      ON x.id=a.member JOIN users u ON u.id=x.account WHERE x.active AND a.room=:r AND
      (:role IN ('admin','teacher') OR (a.role='teacher' AND 'view'=ANY(a.permissions)) OR a.member=:m OR
       EXISTS(SELECT 1 FROM guardians WHERE parent=:m AND child=a.member)) ORDER BY a.role,u.name''',
      r=room,m=m.id,role=m.role).all()

Name=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=90)]

def require(ok):
    if not ok:
        raise HTTPException(403,'没有此操作权限')

def admin(m):
    require(m.role=='admin')

@app.get(api+'/admin/tasks')
def ai_tasks(status:str='',kind:str='',page:int=1,m=ME,db=DB):
    admin(m)
    require(1<=page<=1000000)
    kinds=task_names()
    return dict(kinds=kinds,**tasklog.history(db,m.org,status,kind,page))

def task_names():
    kinds={k:v[0] for k,v in ai.agents.items() if k!='rerank'}
    kinds.update(self_quiz='学生自主出题',recognize='识别知识点',tailored='个性化出题',practice='专项练习',voice='语音对话',pronunciation='发音评测',search='教材检索',script='课件讲稿',test='模型测试')
    return kinds


@app.get(api+'/ai/my-tasks')
def my_tasks(m=ME,db=DB):
    require(m.role=='teacher')
    names=task_names()
    rows=query(db,'''SELECT kind,status,started,
        (SELECT x->>'diagnosis' FROM jsonb_array_elements(steps) WITH ORDINALITY AS d(x,n)
         WHERE x ? 'diagnosis' ORDER BY n DESC LIMIT 1) diagnosis
        FROM ai_tasks WHERE org=:o AND actor=:m AND role='teacher'
        ORDER BY started DESC,id DESC LIMIT 10''',o=m.org,m=m.id)
    return [dict(kind=names.get(r.kind,'教学任务'),status=r.status,started=r.started,
                 diagnosis=r.diagnosis or ('请联系管理员在「AI 管理中心」检查服务配置' if r.status=='failed' else '')) for r in rows]


class ModelConfig(BaseModel):
    endpoint:str=Field(min_length=1,max_length=512)
    model:Name
    vision:str=Field(default='',max_length=90)
    key:str=Field(default='',max_length=4096)
    enabled:bool
    tutor:bool


@app.get(api+'/admin/ai')
def ai_status(agent:str="default",m=ME,db=DB):
    admin(m)
    require(agent=='default' or agent in ai.agents)
    c=ai.settings(db,m.org,agent)
    ready=ai.configured(c)
    history=query(db,"""SELECT id,prompt,enabled,created FROM agent_versions WHERE org=:o AND agent=:a
              ORDER BY id DESC LIMIT 20""",o=m.org,a=agent).all()
    saved=ai.profile(db,m.org,agent)
    extra=dict(agents={k:v[0] for k,v in ai.agents.items()},history=history,
               default_prompt=ai.agents.get(agent,('',''))[1],prompt=c.prompt,
               active=history[0].enabled if history else True,
               override=bool(saved))
    if agent=='default':
        extra['coach']={k:classroom.coach_unavailable(ai.settings(db,m.org,k))
                        for k in ('tutor','speaking')}
    return dict(ready=ready,custom=c.custom,enabled=saved.enabled if saved else c.enabled,has_key=bool(c.custom and c.key),
                endpoint=c.endpoint if c.custom else '',model=c.model if c.custom else '',
                vision=c.vision if c.custom else '',tutor=c.tutor,**extra)


@app.put(api+'/admin/ai')
def save_ai(body:ModelConfig,agent:str="default",m=ME,db=DB):
    admin(m)
    require(agent=='default' or agent in ai.agents)
    endpoint=body.endpoint.strip()
    if agent not in ('embedding','rerank'):
        endpoint=ai.chat_endpoint(endpoint)
    try:
        if not ai.official(endpoint):
            ai.public_target(endpoint)
    except ValueError as e:
        raise HTTPException(422,str(e))
    key=body.key.strip()
    if not key:
        old=ai.settings(db,m.org,agent)
        if not ai.profile(db,m.org,agent) or old.endpoint!=endpoint or not old.key:
            raise HTTPException(422,'首次配置或更换接口地址时，请重新填写 API Key')
        key=old.key
    if not key.isascii() or not key.isprintable() or ' ' in key:
        raise HTTPException(422,'请检查 API Key，不能包含空格或换行')
    try:
        secret=ai.cipher(create=True).encrypt(key.encode())
    except (OSError,ValueError):
        raise HTTPException(503,'请检查服务器 .ai-key 文件和目录权限')
    query(db,"""INSERT INTO ai_settings(org,agent,endpoint,model,vision,secret,enabled,tutor)
        VALUES(:o,:a,:e,:m,:v,:s,:enabled,:t) ON CONFLICT(org,agent) DO UPDATE SET
        endpoint=excluded.endpoint,model=excluded.model,vision=excluded.vision,
        secret=excluded.secret,enabled=excluded.enabled,tutor=excluded.tutor""",
        o=m.org,a=agent,e=endpoint,m=body.model,v=body.vision.strip(),s=secret,enabled=body.enabled,t=body.tutor)
    audit(db,m,'更新 AI 配置',agent)
    return {'ok':True}


class Preference(BaseModel):
    prompt:str=Field(max_length=2000)
    enabled:bool


@app.put(api+'/admin/agents/{agent}')
def preference(agent:str,body:Preference,m=ME,db=DB):
    admin(m)
    require(agent in ai.agents)
    query(db,'''INSERT INTO agent_versions(org,agent,prompt,enabled,editor) VALUES(:o,:a,:p,:e,:m)''',
          o=m.org,a=agent,p=body.prompt.strip() or ai.agents[agent][1],e=body.enabled,m=m.id)
    audit(db,m,'更新教学偏好',agent)
    return {'ok':True}


@app.delete(api+'/admin/agents/{agent}/model')
def inherit(agent:str,m=ME,db=DB):
    admin(m)
    require(agent in ai.agents)
    query(db,'DELETE FROM ai_settings WHERE org=:o AND agent=:a',o=m.org,a=agent)
    audit(db,m,'移除独立模型',agent)
    return {'ok':True}


COACH_CASES={'tutor':('grammar_tutor','怎样判断时态？'),'speaking':('pronunciation_coach','怎么练习重音？')}


@app.get(api+'/ai/readiness')
def readiness(m=ME,db=DB):
    require(m.role in ('teacher','admin'))
    off={r.skill for r in query(db,'SELECT skill FROM disabled_skills WHERE org=:o',o=m.org)}
    agents={}
    for key,(name,_) in ai.agents.items():
        cfg=ai.settings(db,m.org,key,load_skills=False)
        enabled=cfg.enabled
        if key in COACH_CASES:
            enabled=enabled and cfg.tutor and COACH_CASES[key][0] not in off
        agents[key]=dict(name=name,enabled=enabled,configured=ai.configured(cfg),vision=bool(cfg.vision.strip()))
    row=speech.settings(db,m)
    voice=bool(row and row.enabled)
    if voice:
        try:
            voice=bool(ai.cipher().decrypt(row.secret))
        except (ai.InvalidToken,OSError,ValueError):
            voice=False
    return dict(agents=agents,speech=dict(enabled=voice),embedding=agents['embedding']['configured'],
                rerank=agents['rerank']['configured'])


@app.post(api+'/admin/ai/coach-test')
def coach_test(agent:str='tutor',continuous:bool=False,m=ME,db=DB):
    admin(m)
    return coach_sample(agent,continuous,m,db)


class CoachPreview(BaseModel,extra='forbid'):
    room:UUID
    agent:Literal['tutor','speaking']


@app.post(api+'/ai/coach-preview')
def coach_preview(body:CoachPreview,m=ME,db=DB):
    require(m.role=='teacher')
    manage(db,m,body.room,'view')
    result=coach_sample(body.agent,False,m,db,body.room)
    if result['source']=='实测失败':
        raise ai.unavailable(502)
    return dict(source=result['source'],text=result['text'])


def coach_sample(agent,continuous,m,db,room=None):
    require(agent in COACH_CASES)
    with tasklog.track(m,'test',room) as task:
        c=ai.settings(db,m.org,agent)
        reason=classroom.coach_unavailable(c)
        if reason:
            if room:
                raise ai.unavailable()
            raise HTTPException(503,reason)
        skill,text=COACH_CASES[agent]
        if query(db,'SELECT 1 FROM disabled_skills WHERE org=:o AND skill=:k',o=m.org,k=skill).first():
            raise HTTPException(422,teaching.basics[skill][1]+'技能已停用，请联系机构管理员在「AI 管理中心」启用')
        history=[]
        results=[]
        for question in ([text,'换个例子，用一句英语说明，再让我试一试。'] if continuous else [text]):
            key=classroom.route_skill(question,skill if not history else '',history)
            tasklog.step('连续追问' if history else '小禾固定示例',teaching.basics[key][1])
            try:
                result=classroom.hint(question,None,c,allowed=teaching.student_skills[key][2].split(),skill=key,history=history)
            except HTTPException as exc:
                if exc.status_code not in (502,503,504):
                    raise
                task.status='failed'
                results.append(dict(source='实测失败',text=exc.detail))
                break
            results.append(result)
            if result.get('source')!='小禾 AI 讲解':
                break
            history.append(dict(question=question,skill=key,reply=result['text'],follow_up=result.get('follow_up',''),page=None))
        diagnosis=next((s['diagnosis'] for s in reversed(task.steps) if 'diagnosis' in s),None)
        return dict(results[-1],model=c.model,diagnosis=diagnosis,rounds=results,task_id=task.fields['id'])



@app.post(api+'/admin/ai/test')
def ai_test(agent:str="default",m=ME,db=DB):
    admin(m)
    require(agent=='default' or agent in ai.agents)
    with tasklog.track(m,'test'):
        tasklog.step('检查配置',ai.agents[agent][0] if agent!='default' else '默认模型')
        c=ai.settings(db,m.org,agent)
        try:
            if agent=='rerank':
                ai.rerank(c,'test',['test','example'],1)
                return {'ok':True}
            if agent=='embedding':
                ai.embed(c,['test'])
                return {'ok':True}
            c.prompt=''
            c.skills=()
            if ai.chat('仅返回 JSON 对象 {"ok":true}', 'ping',config=c).get('ok') is True:
                return {'ok':True}
            ai.fail('接口已连接，但未按测试要求返回 {"ok":true}')
        except ai.ModelError as exc:
            raise HTTPException(502,str(exc))
        except ValueError:
            pass
        raise HTTPException(502,'请检查接口地址、密钥、模型名称及接口响应格式')

def manage(db,m,room,permission='publish'):
    r=next((x for x in rooms(m,db) if x.id==room),None)
    choices=(permission,) if isinstance(permission,str) else permission
    require(r and (m.role=='admin' or (m.role=='teacher' and any(key in r.permissions for key in choices))))

def audit(db,m,action,target):
    query(db,'INSERT INTO audit(actor,action,target) VALUES(:m,:a,:t)',m=m.id,a=action,t=str(target))

@app.exception_handler(IntegrityError)
async def conflict(request,exc):
    return JSONResponse({'detail':'记录重复或关联无效，请刷新后检查'},409)

class Account(BaseModel):
    login:Annotated[str,StringConstraints(pattern=r'^[a-zA-Z0-9_.-]{3,48}$')]
    name:Name
    role:Literal['student','parent','teacher']
    room:UUID|None=None
    child:UUID|None=None

@app.post(api+'/members')
def create_accounts(records:Annotated[list[Account],Field(min_length=1,max_length=100)],m=ME,db=DB):
    admin(m)
    classes={r.id:r.name for r in rooms(m,db)}
    children={r.id:f'{r.name}（{r.login}）' for r in query(db,"""SELECT x.id,u.name,u.login
        FROM members x JOIN users u ON x.account=u.id WHERE x.org=:o AND x.active AND x.role='student'""",o=m.org)}
    for i,a in enumerate(records,1):
        if a.room and (a.role=='parent' or a.room not in classes):
            raise HTTPException(422,f'第 {i} 行班级无效，请重新选择本机构班级')
        if a.child and (a.role!='parent' or a.child not in children):
            raise HTTPException(422,f'第 {i} 行绑定对象无效，请选择本机构已启用的学生')
    results=[]
    for a in records:
        password=secrets.token_urlsafe(12)
        u=query(db,'''INSERT INTO users(login,name,password_hash) VALUES(:l,:n,:h)
                 ON CONFLICT(login) DO NOTHING RETURNING id''',l=a.login,n=a.name,h=hasher.hash(password)).first()
        if not u:
            results.append(dict(login=a.login,status='账号已存在'))
            continue
        member=query(db,'''INSERT INTO members(org,account,role) VALUES(:o,:a,:r) RETURNING id''',
                     o=m.org,a=u.id,r=a.role).one().id
        audit(db,m,'create',u.id)
        status='已创建'
        if a.room:
            rights=permissions if a.role=='teacher' else []
            query(db,'INSERT INTO access(org,room,member,role,permissions) VALUES(:o,:r,:m,:role,:p)',
                  o=m.org,r=a.room,m=member,role=a.role,p=rights)
            audit(db,m,'建档分班',f'{member} / {a.room}')
            status+=' · 已加入'+classes[a.room]
        if a.child:
            query(db,'INSERT INTO guardians(org,parent,child) VALUES(:o,:p,:c)',o=m.org,p=member,c=a.child)
            audit(db,m,'建档绑定',f'{member} / {a.child}')
            status+=' · 已绑定'+children[a.child]
        results.append(dict(login=a.login,password=password,status=status))
    return results

class Decision(BaseModel):
    approve:bool

@app.patch(api+'/teachers/{teacher}')
def decide_teacher(teacher:UUID,body:Decision,m=ME,db=DB):
    admin(m)
    row=query(db,"""UPDATE members SET active=:a,approval=:s WHERE org=:o AND id=:t
           AND role='teacher' AND approval='pending' RETURNING id""",a=body.approve,
           s='approved' if body.approve else 'rejected',o=m.org,t=teacher).first()
    if not row:
        raise HTTPException(409,'申请已处理或不存在')
    audit(db,m,'teacher:'+str(body.approve),teacher)
    return {'ok':True}

class ClassName(BaseModel):
    name:Name

@app.post(api+'/classes')
def create_room(body:ClassName,m=ME,db=DB):
    admin(m)
    return query(db,'INSERT INTO classes(org,name) VALUES(:o,:n) RETURNING id',o=m.org,n=body.name).one()

@app.patch(api+'/classes/{room}')
def rename(room:UUID,body:ClassName,m=ME,db=DB):
    admin(m)
    manage(db,m,room)
    query(db,'UPDATE classes SET name=:n WHERE id=:r',n=body.name,r=room)
    return {'ok':True}

class Application(BaseModel):
    room:UUID|None=None
    login:Name|None=None
    name:Name|None=None

def check_target(db,org,member,room,child):
    person=query(db,"SELECT role FROM members WHERE id=:m AND org=:o AND active FOR UPDATE",
                 m=member,o=org).first()
    require(person and bool(room)!=bool(child))
    if room:
        require(person.role in ('teacher','student') and query(db,
            "SELECT 1 FROM classes WHERE id=:r AND org=:o",r=room,o=org).first())
        if query(db,"SELECT 1 FROM access WHERE member=:m AND (room=:r OR role='student')",
                 m=member,r=room).first():
            raise HTTPException(409,'学生已有班级，请联系管理员转班' if person.role=='student' else '已任教该班')
    else:
        require(person.role=='parent' and query(db,
            "SELECT 1 FROM members WHERE id=:c AND org=:o AND role='student' AND active",c=child,o=org).first())
        if query(db,'SELECT 1 FROM guardians WHERE parent=:m AND child=:c',m=member,c=child).first():
            raise HTTPException(409,'已绑定该学生')
    return person.role

@app.post(api+'/requests')
def apply(body:Application,m=ME,db=DB):
    child=None
    if m.role=='parent':
        match=query(db,"""SELECT x.id FROM members x JOIN users u ON u.id=x.account
            WHERE x.org=:o AND x.active AND x.role='student' AND u.login=:l AND u.name=:n""",
            o=m.org,l=body.login,n=body.name).first()
        if not match or body.room:
            raise HTTPException(422,'请核对本机构学生账号和姓名')
        child=match.id
    check_target(db,m.org,m.id,body.room,child)
    if query(db,"""SELECT 1 FROM invites WHERE applicant=:m AND status='pending'
             AND (:student OR room=:r OR child=:c)""",m=m.id,student=m.role=='student',r=body.room,c=child).first():
        raise HTTPException(409,'已有待审批的申请，请勿重复提交')
    query(db,"""INSERT INTO invites(digest,org,room,child,issuer,applicant,status)
          VALUES(:d,:o,:r,:c,:m,:m,'pending')""",d=secrets.token_hex(32),o=m.org,r=body.room,c=child,m=m.id)
    return {'ok':True}

def assign_member(db,m,member,room,child):
    role=check_target(db,m.org,member,room,child)
    if room:
        query(db,"INSERT INTO access VALUES(:o,:r,:m,:role,:p)",o=m.org,r=room,m=member,
              role=role,p=permissions if role=='teacher' else [])
    else:
        query(db,'INSERT INTO guardians(org,parent,child) VALUES(:o,:m,:c)',o=m.org,m=member,c=child)
    query(db,"""UPDATE invites SET status=CASE WHEN room=:r OR child=:c THEN 'approved' ELSE 'rejected' END
          WHERE applicant=:m AND status='pending' AND (:student OR room=:r OR child=:c)""",
          m=member,student=role=='student',r=room,c=child)
    audit(db,m,'确认归属',f'{member} / {room or child}')

class Assignment(BaseModel):
    member:UUID
    room:UUID|None=None
    child:UUID|None=None

@app.post(api+'/admin/assign')
def direct(body:Assignment,m=ME,db=DB):
    admin(m)
    assign_member(db,m,body.member,body.room,body.child)
    return {'ok':True}

@app.delete(api+'/admin/staff/{room}/{teacher}')
def remove_teacher(room:UUID,teacher:UUID,m=ME,db=DB):
    admin(m)
    require(query(db,"DELETE FROM access WHERE org=:o AND room=:r AND member=:t AND role='teacher' RETURNING member",
                  o=m.org,r=room,t=teacher).first())
    audit(db,m,'解除任教',f'{teacher} / {room}')
    return {'ok':True}

@app.patch(api+'/requests/{key}')
def decide(key:str,body:Decision,m=ME,db=DB):
    admin(m)
    x=query(db,"""SELECT i.* FROM invites i JOIN members x ON x.id=i.applicant
            WHERE i.org=:o AND i.digest=:d AND i.status='pending' FOR UPDATE OF x""",
            o=m.org,d=key).first()
    if not x or not query(db,"SELECT 1 FROM invites WHERE digest=:d AND status='pending' FOR UPDATE",d=key).first():
        raise HTTPException(409,'申请已处理或不存在')
    if body.approve:
        assign_member(db,m,x.applicant,x.room,x.child)
    else:
        query(db,"UPDATE invites SET status='rejected' WHERE digest=:d",d=key)
    audit(db,m,'request:'+str(body.approve),key)
    return {'ok':True}

@app.get(api+'/office')
def office(m=ME,db=DB):
    accounts=[]
    pending=[]
    overview=[]
    if m.role=='admin':
        overview=query(db,'''SELECT c.id,c.name,count(l.id) lessons,count(p.taught) taught,
            (array_agg(l.unit ORDER BY p.taught DESC NULLS LAST,l.position DESC)
              FILTER (WHERE p.taught IS NOT NULL))[1] AS unit,
            (SELECT string_agg(u.name,'、' ORDER BY u.name) FROM access a
             JOIN members x ON x.id=a.member JOIN users u ON u.id=x.account
             WHERE a.room=c.id AND a.role='teacher' AND x.active) AS teachers
            FROM classes c LEFT JOIN class_books cb ON cb.room=c.id
            LEFT JOIN lessons l ON l.book=cb.book
            LEFT JOIN progress p ON p.room=c.id AND p.lesson=l.id
            WHERE c.org=:o GROUP BY c.id ORDER BY c.name''',o=m.org).all()
        accounts=query(db,"""SELECT x.id,u.name,u.login,x.role,x.approval,x.active,
            CASE WHEN u.reset_until<=now() THEN '临时密码已过期'
                 WHEN u.reset_until IS NOT NULL THEN '需用临时密码改密'
                 WHEN EXISTS(SELECT 1 FROM failures f WHERE f.login=u.login AND f.since>=now()-interval '10 minutes'
                    GROUP BY source HAVING count(*)>=8) THEN '部分来源登录受限'
            END AS warning
            FROM members x JOIN users u ON x.account=u.id
            WHERE x.org=:o AND x.role!='admin'
            ORDER BY (x.approval='pending') DESC,u.login""",o=m.org).all()
        pending=[x for x in accounts if x.approval=='pending']
    requests=query(db,"""SELECT i.digest,i.status,x.role,u.name,u.login,c.name room,CASE WHEN :admin THEN k.login END child_login,CASE WHEN :admin OR i.status='approved' THEN k.name ELSE '待核验学生' END child FROM invites i
        JOIN members x ON x.id=i.applicant JOIN users u ON u.id=x.account
        LEFT JOIN classes c ON c.id=i.room LEFT JOIN members s ON s.id=i.child LEFT JOIN users k ON k.id=s.account
        WHERE i.org=:o AND (i.applicant=:m OR (i.status='pending' AND :admin))""",o=m.org,m=m.id,admin=m.role=='admin').all()
    available=[]
    if m.role=='teacher' or (m.role=='student' and not rooms(m,db)):
        available=query(db,"""SELECT id,name FROM classes c WHERE org=:o
            AND NOT EXISTS(SELECT 1 FROM access WHERE member=:m AND room=c.id)
            AND NOT EXISTS(SELECT 1 FROM invites WHERE applicant=:m AND room=c.id AND status='pending')
            ORDER BY name""",o=m.org,m=m.id).all()
    return dict(available=available,pending=pending,requests=requests,accounts=accounts,overview=overview)

class Lesson(BaseModel):
    unit:Name
    title:Name

class Book(BaseModel):
    title:Name
    edition:Name
    lessons:Annotated[list[Lesson],Field(min_length=1,max_length=300)]

@app.post(api+'/books')
def create_book(body:Book,m=ME,db=DB):
    require(m.role=='teacher')
    book=query(db,'INSERT INTO books(org,owner,title,edition) VALUES(:o,:m,:t,:e) RETURNING id',
               o=m.org,m=m.id,t=body.title,e=body.edition).one()
    for i,l in enumerate(body.lessons):
        query(db,'INSERT INTO lessons(book,position,unit,title) VALUES(:b,:i,:u,:t)',b=book.id,i=i,u=l.unit,t=l.title)
    return book

def own(db,m,book):
    require(query(db,'SELECT id FROM books WHERE id=:b AND owner=:m AND org=:o',b=book,m=m.id,o=m.org).first())

@app.get(api+'/books')
def books(m=ME,db=DB):
    require(m.role=='teacher')
    return query(db,'''SELECT b.id,b.title,b.edition,f.filename FROM books b LEFT JOIN materials f ON b.id=f.book
      WHERE b.owner=:m ORDER BY b.title''',m=m.id).all()

@app.put(api+'/books/{book}/file')
async def upload(book:UUID,filename:Name,request:Request,m=ME,db=DB):
    own(db,m,book)
    data=bytearray()
    async for part in request.stream():
        if len(data)+len(part)>16777216:
            raise HTTPException(413,'教材不能超过 16 MB')
        data.extend(part)
    formats={'zip':b'PK','pdf':b'%PDF-','docx':b'PK','pptx':b'PK','ppt':bytes.fromhex('d0cf11e0'),'jpg':b'\xff\xd8','png':b'\x89PNG'}
    ext=filename.lower().split('.')[-1]
    if ext not in formats or not data.startswith(formats[ext]) or '/' in filename or chr(92) in filename:
        raise HTTPException(422,'文件类型或文件头不匹配')
    if ext=='zip':
        await run_in_threadpool(knowledge.validate_book_zip,data)
    query(db,'''INSERT INTO materials VALUES(:b,:n,:d) ON CONFLICT(book) DO UPDATE SET
          filename=excluded.filename,content=excluded.content''',b=book,n=filename,d=bytes(data))
    return {'ok':True}

@app.get(api+'/books/{book}/file')
def download(book:UUID,m=ME,db=DB):
    own(db,m,book)
    row=query(db,'SELECT * FROM materials WHERE book=:b',b=book).first()
    if not row:
        raise HTTPException(404,'未上传')
    return Response(bytes(row.content),media_type='application/octet-stream',
        headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(row.filename)})

@app.put(api+'/classes/{room}/books/{book}')
def assign(room:UUID,book:UUID,m=ME,db=DB):
    manage(db,m,room)
    own(db,m,book)
    query(db,'INSERT INTO class_books VALUES(:o,:r,:b) ON CONFLICT DO NOTHING',o=m.org,r=room,b=book)
    return {'ok':True}

@app.get(api+'/classes/{room}/progress')
def progress(room:UUID,m=ME,db=DB):
    require(any(x.id==room for x in rooms(m,db)))
    return query(db,'''SELECT b.title book,b.edition,l.id,l.unit,l.title,p.taught FROM class_books a
        JOIN books b ON b.id=a.book JOIN lessons l ON l.book=b.id LEFT JOIN progress p ON p.lesson=l.id AND p.room=a.room
        WHERE a.room=:r ORDER BY b.title,b.edition,b.id,l.position''',r=room).all()

@app.put(api+'/classes/{room}/progress/{lesson}')
def teach(room:UUID,lesson:UUID,taught:date,m=ME,db=DB):
    require(m.role=='teacher')
    manage(db,m,room,'teach')
    result=query(db,'''INSERT INTO progress SELECT a.room,a.book,l.id,:m,:t FROM class_books a
       JOIN lessons l ON a.book=l.book WHERE a.room=:r AND l.id=:l
       ON CONFLICT(room,lesson) DO UPDATE SET teacher=:m,taught=:t RETURNING lesson''',
       r=room,l=lesson,m=m.id,t=taught).first()
    if not result:
        raise HTTPException(404,'该班未选用此课程')
    return {'ok':True}

import teaching
app.include_router(teaching.routes(ME,DB,admin,audit))
import knowledge
import agents
app.include_router(knowledge.routes(ME,DB,require,audit))
app.include_router(agents.routes(ME,DB,manage,require,audit))
import operations
app.include_router(operations.routes(ME,DB,admin,require,audit,Account))
import papers
app.include_router(papers.routes(ME,DB,manage,require))
import grading
app.include_router(grading.routes(ME,DB,manage,require,audit))
import insights
app.include_router(insights.routes(ME,DB,manage,require,audit))
import speech
app.include_router(speech.routes(ME,DB,admin,audit))
import classroom
app.include_router(classroom.routes(ME,DB,manage,require,audit))
import messages
app.include_router(messages.routes(ME,DB,detail,require,audit))
app.mount('/',StaticFiles(directory=root/'frontend/dist',html=True,check_dir=False))
