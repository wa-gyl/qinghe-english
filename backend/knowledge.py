import tasklog
import io
import stat
import zipfile
import zlib
import json
import math
import re
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, ConfigDict
from pypdf import PdfReader
from starlette.concurrency import run_in_threadpool

import ai
import papers
from db import query


class Share(BaseModel):
    shared:bool=False
    readers:list[UUID]=Field(default_factory=list,max_length=100)
    student_safe:bool=False


class Resource(Share):
    model_config=ConfigDict(str_strip_whitespace=True)
    title:str=Field(min_length=1,max_length=120)
    text:str=Field(min_length=1,max_length=60000)
    lesson:UUID|None=None


def validate_book_zip(data,preview=False):
    # Validate a private original without unpacking anything onto disk.
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries=archive.infolist()
            if len(entries)>500 or sum(e.file_size for e in entries)>128*1024**2:
                raise HTTPException(422,'ZIP 最多 500 项，解压后总大小不能超过 128 MB')
            for e in entries:
                parts=e.filename.replace(chr(92),'/').split('/')
                if not parts[0] or ':' in parts[0] or '..' in parts or stat.S_ISLNK(e.external_attr>>16):
                    raise HTTPException(422,'ZIP 中含不安全的路径或链接')
                if e.flag_bits & 1:
                    raise HTTPException(422,'请先取消 ZIP 密码保护')
                if e.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
                    raise HTTPException(422,'请使用普通 ZIP 压缩方式')
            if not any(not e.is_dir() and e.file_size for e in entries) or archive.testzip() is not None:
                raise ValueError()
            if preview:
                docs=sorted((e for e in entries if not e.is_dir() and not e.filename.startswith('__MACOSX/')
                             and not e.filename.split('/')[-1].startswith(('~$','._'))
                             and e.filename.lower().endswith(('.docx','.pdf','.ppt','.pptx'))),key=lambda e:e.filename)
                if not 1<=len(docs)<=20 or sum(e.file_size for e in docs)>16*1024**2:
                    raise HTTPException(422,'知识库 ZIP 需要 1 至 20 份支持的文档，文档解压后合计不超过 16 MB')
                sections=[]
                for doc in docs:
                    try:
                        text=extract(doc.filename,archive.read(doc))
                    except HTTPException as exc:
                        raise HTTPException(422,f'{doc.filename}：{exc.detail}') from None
                    sections.append(f'【{doc.filename}】\n{text}')
                    if sum(map(len,sections))+2*(len(sections)-1)>60000:
                        raise HTTPException(422,'合并后超过 6 万字，请分包导入')
                return '\n\n'.join(sections)
    except (zipfile.BadZipFile,ValueError,RuntimeError,zlib.error,EOFError,OSError):
        raise HTTPException(422,'ZIP 为空、损坏或无法读取，请重新压缩') from None


def extract(filename,raw):
    if filename.lower().endswith('.zip'):
        return validate_book_zip(raw,preview=True)
    if not filename.lower().endswith('.pdf'):
        return papers.extract(filename,raw)
    try:
        reader=PdfReader(io.BytesIO(raw))
        if len(reader.pages)>150:
            raise ValueError()
        text='\n'.join(f'第 {i} 页\n{t}' for i,page in enumerate(reader.pages,1)
                       if (t:=(page.extract_text() or '').strip()))
        if not text or len(text)>60000:
            raise ValueError()
        return text.replace(chr(0),'')
    except Exception:
        raise HTTPException(422,'请使用有文字层的 PDF（最多 150 页、6 万字），或粘贴文字') from None


def split_text(text):
    while len(text)>1200:
        end=max(text.rfind('\n',600,1200),text.rfind('。',600,1200),text.rfind('. ',600,1200))
        end=end+1 if end>0 else 1200
        yield text[:end]
        text=text[end-120:]
    yield text


def encoder(c):
    return json.dumps([c.endpoint,c.model])


def storage(db):
    return bool(query(db,"SELECT 1 FROM pg_extension WHERE extname='vector' AND to_regtype('vector') IS NOT NULL").first())


def tokens(s):
    words=set(re.findall(r"[a-z0-9']+",s.lower()))
    for seq in re.findall('[一-鿿]+',s):
        words.update([seq] if len(seq)==1 else (seq[i:i+2] for i in range(len(seq)-1)))
    return words


def search(db,m,text,room=None,limit=5):
    tasklog.step('检索授权教材')
    # Only explicitly approved, already taught passages can enter the student workflow.
    scope="""r.student_safe AND EXISTS(SELECT 1 FROM progress g JOIN access a ON a.room=g.room
           WHERE g.lesson=r.lesson AND g.room=:room AND a.member=:m AND g.taught<=current_date)""" if m.role=='student' else """
           (r.owner=:m OR r.shared OR :m=ANY(r.readers))"""
    args=dict(o=m.org,m=m.id,room=room)
    sql=""" FROM passages p JOIN resources r ON r.id=p.resource LEFT JOIN lessons l ON l.id=r.lesson
            LEFT JOIN books b ON b.id=l.book WHERE r.org=:o AND """+scope
    rows=query(db,"""SELECT r.title,p.resource,p.position,p.body,l.unit,l.title lesson,b.title book,
              EXISTS(SELECT 1 FROM progress g WHERE g.lesson=r.lesson AND g.room=:room) taught"""+sql,**args).all()
    if not rows:
        tasklog.step('返回检索结果','无可用片段')
        return []
    terms=tokens(text)
    scores={}
    for r in rows:
        key=(r.resource,r.position)
        words=tokens(r.body)
        scores[key]=len(terms & words)+2*len(terms & tokens(r.title+' '+(r.lesson or '')))
        if text.casefold() in r.body.casefold():
            scores[key]+=3
    cfg=ai.settings(db,m.org,'embedding')
    if ai.configured(cfg) and query(db,'SELECT 1'+sql+' AND p.encoder=:e LIMIT 1',**args,e=encoder(cfg)).first():
        try:
            vec=ai.embed(cfg,[text[:1500]])[0]
        except ValueError:
            tasklog.step('改用关键词检索','向量服务不可用','fallback')
            vec=[]
        if vec:
            args.update(e=encoder(cfg),n=len(vec))
            filtered=sql+' AND p.encoder=:e AND cardinality(p.embedding)=:n'
            if storage(db):
                nearest=query(db,"""SELECT p.resource,p.position,1-(CAST(p.embedding AS vector)
                       <=> CAST(:v AS vector)) similarity"""+filtered+' ORDER BY similarity DESC LIMIT 20',
                       **args,v=json.dumps(vec)).all()
                similarities=[((r.resource,r.position),r.similarity) for r in nearest]
            else:
                candidates=query(db,'SELECT p.resource,p.position,p.embedding'+filtered,**args)
                similarities=[((r.resource,r.position),sum(a*b for a,b in zip(vec,r.embedding))/
                               (math.hypot(*vec)*math.hypot(*r.embedding))) for r in candidates]
            for k,value in similarities:
                if value>=0.45:
                    scores[k]+=3*value
    hits=[r for r in rows if scores[r.resource,r.position]>0]
    hits.sort(key=lambda r:(scores[r.resource,r.position]+int(r.taught),r.title,r.position),reverse=True)
    if len(hits)>1:
        ranker=ai.settings(db,m.org,'rerank')
        if ai.configured(ranker):
            try:
                order=ai.rerank(ranker,text,[r.body for r in hits[:20]],limit)
                hits=[hits[i] for i in order]
            except ValueError:
                tasklog.step('保留本地排序','重排序不可用','fallback')
    tasklog.step('返回检索结果',f'命中 {min(limit,len(hits))} 个片段')
    return [dict(source=' · '.join(filter(None,[r.book,r.unit,r.lesson,r.title,f'片段 {r.position}'])),
                 text=r.body) for r in hits[:limit]]


def routes(ME,DB,require,audit):
    router=APIRouter(prefix='/api/v1/library')

    @router.get('')
    def library(m=ME,db=DB):
        require(m.role in ('teacher','admin'))
        rows=query(db,"""SELECT r.id,r.title,r.shared,r.owner=:m mine,r.student_safe,r.readers,
            count(p.position) chunks,count(p.embedding) vectors FROM resources r JOIN passages p ON p.resource=r.id
            WHERE r.org=:o AND (r.owner=:m OR r.shared OR :m=ANY(r.readers)) GROUP BY r.id ORDER BY r.created DESC""",
            m=m.id,o=m.org).all()
        teachers=query(db,"""SELECT x.id,u.name FROM members x JOIN users u ON u.id=x.account
            WHERE x.org=:o AND x.role='teacher' AND x.active AND x.id<>:m ORDER BY u.name""",o=m.org,m=m.id).all()
        lessons=query(db,"""SELECT l.id,b.title book,l.unit,l.title FROM lessons l JOIN books b ON b.id=l.book
            WHERE b.org=:o AND b.owner=:m ORDER BY b.title,l.position""",o=m.org,m=m.id).all()
        return dict(resources=[dict(r,readers=r.readers if r.mine else []) for r in rows],teachers=teachers,
                    lessons=lessons,embedding=ai.configured(ai.settings(db,m.org,'embedding')),pgvector=storage(db),rerank=ai.configured(ai.settings(db,m.org,'rerank')))

    @router.post('/extract')
    async def preview(filename:str,request:Request,m=ME):
        require(m.role in ('teacher','admin'))
        buf=bytearray()
        async for part in request.stream():
            if len(buf)+len(part)>16*1024**2:
                raise HTTPException(413,'文件不能超过 16 MB')
            buf.extend(part)
        return dict(text=await run_in_threadpool(extract,filename,buf))

    def validate(db,m,body,lesson,text):
        require(m.role in ('teacher','admin'))
        if lesson:
            require(query(db,"""SELECT 1 FROM lessons l JOIN books b ON l.book=b.id
                  WHERE l.id=:l AND b.org=:o AND b.owner=:m""",l=lesson,o=m.org,m=m.id).first())
        if body.student_safe and (not lesson or papers.answer_marker(text) or re.search('答案|解析',text)):
            raise HTTPException(422,'学生资料必须关联课次且不得含答案或解析')
        if body.readers:
            count=query(db,"""SELECT count(*) n FROM members WHERE org=:o AND role='teacher'
                AND active AND id=ANY(:ids)""",o=m.org,ids=body.readers).one().n
            require(count==len(body.readers))

    @router.post('')
    def create(body:Resource,m=ME,db=DB):
        validate(db,m,body,body.lesson,body.text)
        key=query(db,"""INSERT INTO resources(org,owner,title,lesson,shared,readers,student_safe)
              VALUES(:o,:m,:t,:l,:s,:r,:a) RETURNING id""",o=m.org,m=m.id,t=body.title,l=body.lesson,
              s=body.shared,r=body.readers,a=body.student_safe).one().id
        for i,text in enumerate(split_text(body.text),1):
            query(db,'INSERT INTO passages(resource,position,body) VALUES(:k,:i,:b)',k=key,i=i,b=text)
        audit(db,m,'知识库入库',key)
        return dict(id=key)

    @router.put('/{key}')
    def share(key:UUID,body:Share,m=ME,db=DB):
        row=query(db,"SELECT lesson FROM resources WHERE org=:o AND owner=:m AND id=:k FOR UPDATE",
                  o=m.org,m=m.id,k=key).first()
        require(row)
        text='\n'.join(r.body for r in query(db,'SELECT body FROM passages WHERE resource=:k',k=key))
        validate(db,m,body,row.lesson,text)
        query(db,'UPDATE resources SET shared=:s,readers=:r,student_safe=:a WHERE id=:k',
              k=key,s=body.shared,r=body.readers,a=body.student_safe)
        audit(db,m,'调整知识库权限',key)
        return {'ok':True}

    @router.delete('/{key}')
    def remove(key:UUID,m=ME,db=DB):
        require(query(db,'DELETE FROM resources WHERE id=:k AND org=:o AND owner=:m RETURNING id',
                      k=key,o=m.org,m=m.id).first())
        audit(db,m,'删除资料',key)
        return {'ok':True}

    @router.post('/{key}/index')
    def index(key:UUID,m=ME,db=DB):
        require(query(db,'SELECT 1 FROM resources WHERE id=:k AND org=:o AND owner=:m FOR UPDATE',
                      k=key,o=m.org,m=m.id).first())
        with tasklog.track(m,'embedding'):
            c=ai.settings(db,m.org,'embedding')
            items=query(db,'SELECT position,body FROM passages WHERE resource=:k ORDER BY position',k=key).all()
            for i in range(0,len(items),8):
                batch=items[i:i+8]
                try:
                    vectors=ai.embed(c,[x.body for x in batch])
                except ValueError as e:
                    raise HTTPException(502,str(e))
                for x,v in zip(batch,vectors):
                    query(db,'UPDATE passages SET embedding=:v,encoder=:e WHERE resource=:k AND position=:i',
                          k=key,i=x.position,v=v,e=encoder(c))
            audit(db,m,'生成教材向量',key)
            return {'ok':True}

    @router.post('/search')
    def lookup(body:papers.Source,m=ME,db=DB):
        require(m.role in ('teacher','admin'))
        with tasklog.track(m,'search'):
            return search(db,m,body.original[:1500])

    return router
