from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from db import query

Text = Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=1000)]

class Question(BaseModel):
    teacher: UUID
    body: Text

class Leave(BaseModel):
    student: UUID
    starts: date
    ends: date
    body: Text

class Response(BaseModel):
    status: Literal['approved','rejected','answered']
    reply: Text

def routes(ME,DB,detail,require,audit):
    router=APIRouter(prefix='/api/v1/classes/{room}/messages')

    def scope(room,m,db):
        require(m.role in ('teacher','student','parent'))
        people=detail(room,m,db)
        return {p.member:p for p in people}

    @router.get('')
    def inbox(room:UUID,m=ME,db=DB):
        people=scope(room,m,db)
        approve=m.role=='teacher' and 'approve' in people[m.id].permissions
        return query(db,"""SELECT x.id,x.body,x.starts,x.ends,x.status,x.reply,x.created,x.handled,
          x.seen,s.name student,t.name teacher FROM messages x
          JOIN members a ON a.id=x.student AND a.active JOIN users s ON s.id=a.account
          JOIN access c ON c.member=x.student AND c.room=x.room
          LEFT JOIN members b ON b.id=coalesce(x.handler,x.teacher) LEFT JOIN users t ON t.id=b.account
          WHERE x.room=:r AND (x.teacher=:m OR (:approve AND x.teacher IS NULL) OR
            (x.sender=:m AND (x.student=:m OR EXISTS
              (SELECT 1 FROM guardians WHERE parent=:m AND child=x.student))))
          ORDER BY coalesce(x.handled,x.created) DESC""",r=room,m=m.id,approve=approve).all()

    @router.post('/questions')
    def ask(room:UUID,body:Question,m=ME,db=DB):
        people=scope(room,m,db)
        t=people.get(body.teacher)
        require(m.role=='student' and t and t.role=='teacher' and 'view' in t.permissions)
        return query(db,"""INSERT INTO messages(room,sender,student,teacher,body)
          VALUES(:r,:m,:m,:t,:b) RETURNING id""",r=room,m=m.id,t=t.member,b=body.body).one()

    @router.post('/leave')
    def leave(room:UUID,body:Leave,m=ME,db=DB):
        people=scope(room,m,db)
        child=people.get(body.student)
        require(m.role=='parent' and child and child.role=='student')
        if body.ends<body.starts:
            raise HTTPException(422,'结束日期不能早于开始日期')
        if not any('approve' in p.permissions for p in people.values() if p.role=='teacher'):
            raise HTTPException(409,'本班暂无请假审批教师，请联系管理员授权')
        return query(db,"""INSERT INTO messages(room,sender,student,starts,ends,body)
          VALUES(:r,:m,:s,:a,:z,:b) RETURNING id""",r=room,m=m.id,s=child.member,
          a=body.starts,z=body.ends,b=body.body).one()

    @router.put('/{key}')
    def respond(room:UUID,key:UUID,body:Response,m=ME,db=DB):
        people=scope(room,m,db)
        require(m.role=='teacher')
        answer=body.status=='answered'
        require(answer or 'approve' in people[m.id].permissions)
        changed=query(db,"""UPDATE messages SET status=:status,reply=:reply,handler=:m,handled=now()
          WHERE id=:key AND room=:r AND status='pending'
          AND ((:answer AND teacher=:m) OR (NOT :answer AND teacher IS NULL))
          AND EXISTS (SELECT 1 FROM access a JOIN members s ON s.id=a.member
            WHERE a.room=:r AND a.member=messages.student AND s.active) RETURNING id""",
          status=body.status,reply=body.reply,m=m.id,key=key,r=room,answer=answer).first()
        if not changed:
            raise HTTPException(409,'记录已处理或不可用，请刷新')
        audit(db,m,body.status,key)
        return changed

    @router.put('/{key}/seen')
    def seen(room:UUID,key:UUID,m=ME,db=DB):
        scope(room,m,db)
        require(query(db,"""UPDATE messages SET seen=true WHERE room=:r AND id=:k AND sender=:m
          AND handled IS NOT NULL AND (student=:m OR EXISTS
          (SELECT 1 FROM guardians WHERE parent=:m AND child=messages.student)) RETURNING id""",
          r=room,k=key,m=m.id).first())
        return {'ok':True}

    return router
