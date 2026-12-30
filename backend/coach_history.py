"""Opt-in standalone chat history. Only server-signed turns may be saved."""
import json
from uuid import UUID

from cryptography.fernet import InvalidToken
from fastapi import HTTPException
from pydantic import BaseModel,Field

import ai
from db import query


class Save(BaseModel):
    conversation:str=Field(min_length=1,max_length=140000)
    thread:UUID|None=None
    version:int=0
    replace:bool=False


class Rename(BaseModel):
    title:str=Field(min_length=1,max_length=48,pattern=r'\S')


def seal(value):
    return ai.cipher(create=True).encrypt(json.dumps(value,ensure_ascii=False).encode())


def unseal(value):
    try:
        return json.loads(ai.cipher().decrypt(bytes(value)))
    except (InvalidToken,OSError,ValueError):
        raise HTTPException(503,'对话暂时无法解密，请联系管理员核对服务器密钥')


def install(router,ME,DB,guard,require,prior,token):
    path='/coach/history'

    def authorize(db,m,room):
        require(m.role=='student')
        guard(room,m,db)
        query(db,"DELETE FROM coach_threads WHERE updated<=now()-interval '30 days'")

    def read(db,m,room,key):
        row=query(db,'''SELECT * FROM coach_threads WHERE student=:s AND room=:r AND id=:k''',
                  s=m.id,r=room,k=key).first()
        require(row)
        return row

    @router.get(path)
    def listing(room:UUID,m=ME,db=DB):
        authorize(db,m,room)
        rows=query(db,'''SELECT id,title,updated FROM coach_threads WHERE student=:s AND room=:r
                      ORDER BY updated DESC''',s=m.id,r=room)
        return [dict(id=x.id,title=unseal(x.title),updated=x.updated) for x in rows]

    @router.get(path+'/{key}')
    def resume(room:UUID,key:UUID,m=ME,db=DB):
        authorize(db,m,room)
        row=read(db,m,room,key)
        turns=unseal(row.transcript)
        return dict(turns=turns,version=row.version,conversation=token(f'{m.org}/{m.id}/{room}',turns))

    @router.post(path)
    def save(room:UUID,body:Save,m=ME,db=DB):
        authorize(db,m,room)
        turns=prior(body.conversation,f'{m.org}/{m.id}/{room}')
        require(turns)
        if not body.thread:
            title=' '.join(turns[0]['question'].split())[:24]
            return query(db,'''INSERT INTO coach_threads(student,room,title,transcript)
                         VALUES(:s,:r,:t,:v) RETURNING id,version''',
                         s=m.id,r=room,t=seal(title),v=seal(turns)).one()
        row=read(db,m,room,body.thread)
        saved=unseal(row.transcript)
        if body.replace:
            saved.pop()
        if turns[:-1]!=saved[-5:]:
            raise HTTPException(409,'对话已变化，请重新打开')
        result=query(db,'''UPDATE coach_threads SET transcript=:v,version=version+1,updated=clock_timestamp()
                     WHERE id=:k AND version=:n RETURNING id,version''',
                     k=row.id,n=body.version,v=seal((saved+[turns[-1]])[-50:])).first()
        if not result:
            raise HTTPException(409,'对话已更新，请重新打开')
        return result

    @router.put(path+'/{key}')
    def rename(room:UUID,key:UUID,body:Rename,m=ME,db=DB):
        authorize(db,m,room)
        read(db,m,room,key)
        query(db,'UPDATE coach_threads SET title=:t WHERE id=:k',t=seal(body.title.strip()),k=key)
        return dict(ok=True)

    @router.delete(path+'/{key}')
    def delete(room:UUID,key:UUID,m=ME,db=DB):
        require(m.role=='student')
        read(db,m,room,key)
        query(db,'DELETE FROM coach_threads WHERE id=:k',k=key)
        return dict(ok=True)
