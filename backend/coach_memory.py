"""Private, opt-in learning checkpoints. Never store student messages in the checkpoint."""
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel,Field

from coach_history import seal,unseal
from db import query
import teaching


class Save(BaseModel):
    conversation:str=Field(min_length=1,max_length=140000)
    revision:UUID|None=None


def eligible(turn):
    return turn.get('source')=='小禾 AI 讲解' and turn.get('page') is None


def compress(summary,turns):
    # Bounded extracts of reviewed teaching material, without additional model calls.
    result=list(summary)
    for turn in turns:
        if not eligible(turn):
            continue
        quiz=turn.get('quiz')
        note=quiz['stem'] if quiz else turn['reply']
        item=dict(skill=turn['skill'],stage=turn.get('stage','讲解'),note=' '.join(note.split())[:120])
        if turn.get('examples'):
            item['example']=turn['examples'][0]['en'][:100]
        if item not in result:
            result.append(item)
    return result[-8:]


def checkpoint(summary,turns):
    last=turns[-1]
    state=dict(question='接着上次学',skill=last['skill'],page=None,source=last['source'],
               stage=last.get('stage','讲解'),reply=last['reply'][:300],
               follow_up=last.get('follow_up'),examples=last.get('examples',[])[:1])
    if last.get('teaching'):
        state['teaching']=last['teaching']
    for turn in reversed(turns):
        if turn.get('practice_hint'):
            continue
        if turn.get('quiz'):
            state['quiz']=turn['quiz']
        break
    return dict(summary=compress(summary,turns[:-1]),state=state)


def install(router,ME,DB,guard,require,unpack,pack):
    path='/coach/memory'

    def authorize(db,m,room):
        require(m.role=='student')
        guard(room,m,db)
        query(db,"DELETE FROM coach_memory WHERE updated<=now()-interval '90 days'")
        return dict(o=m.org,r=room,s=m.id)

    def current(db,owner):
        return query(db,'''SELECT snapshot,revision,updated FROM coach_memory
                        WHERE org=:o AND room=:r AND student=:s''',**owner).first()

    def load(row,scope):
        data=unseal(row.snapshot)
        require(data['scope']==scope)
        return data

    def view(row,data):
        state=data['state']
        return dict(revision=row.revision,updated=row.updated,stage=state['stage'],
                    skill=teaching.student_skills[state['skill']][0],note=state['reply'][:72],
                    pending=bool(state.get('quiz')))

    @router.get(path)
    def status(room:UUID,m=ME,db=DB):
        row=current(db,authorize(db,m,room))
        return view(row,load(row,f'{m.org}/{m.id}/{room}')) if row else {}

    @router.post(path+'/resume')
    def resume(room:UUID,revision:UUID,m=ME,db=DB):
        row=current(db,authorize(db,m,room))
        if not row or row.revision!=revision:
            raise HTTPException(409,'学习进度已变化，请刷新后再试')
        scope=f'{m.org}/{m.id}/{room}'
        data=load(row,scope)
        state=data['state']
        return dict(turn=state,conversation=pack(scope,[state],data['summary']))

    @router.put(path)
    def save(room:UUID,body:Save,m=ME,db=DB):
        owner=authorize(db,m,room)
        scope=f'{m.org}/{m.id}/{room}'
        turns,summary=unpack(body.conversation,scope)
        require(turns and eligible(turns[-1]))
        data=dict(scope=scope,**checkpoint(summary,turns))
        if body.revision:
            row=query(db,'''UPDATE coach_memory SET snapshot=:data,updated=clock_timestamp(),revision=gen_random_uuid()
                         WHERE org=:o AND room=:r AND student=:s AND revision=:v RETURNING revision,updated''',
                      **owner,v=body.revision,data=seal(data)).first()
        else:
            row=query(db,'''INSERT INTO coach_memory(org,room,student,snapshot) VALUES(:o,:r,:s,:data)
                         ON CONFLICT DO NOTHING RETURNING revision,updated''',**owner,data=seal(data)).first()
        if not row:
            raise HTTPException(409,'学习进度已更新或清除，请刷新后再试')
        return view(row,data)

    @router.delete(path)
    def forget(room:UUID,revision:UUID,m=ME,db=DB):
        require(m.role=='student' and query(db,'''SELECT 1 FROM access
                WHERE org=:o AND room=:r AND member=:s''',o=m.org,r=room,s=m.id).first())
        row=query(db,'''DELETE FROM coach_memory WHERE org=:o AND room=:r AND student=:s
                     AND revision=:v RETURNING revision''',o=m.org,r=room,s=m.id,v=revision).first()
        if not row:
            raise HTTPException(409,'学习进度已变化，请刷新后再试')
        return dict(ok=True)
