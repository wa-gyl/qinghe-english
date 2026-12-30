"""Only record fixed labels and counts. Never persist model input, output or exceptions."""
import json
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError

from db import engine, query

# Separate short transactions keep running tasks visible and failures survive request rollback.
journal = create_engine(engine.url, pool_size=2, max_overflow=2, pool_pre_ping=True)
current = ContextVar('ai_task', default=None)


class Task:
    def __init__(self, member, kind, room):
        self.fields = dict(id=uuid4(), org=member.org, actor=member.id, role=member.role,
                           kind=kind, room=room)
        self.started = monotonic()
        self.steps = []
        self.status = 'running'

    def save(self):
        try:
            with journal.begin() as conn:
                query(conn, """INSERT INTO ai_tasks(id,org,actor,role,room,kind,status,steps,elapsed)
                      VALUES(:id,:org,:actor,:role,:room,:kind,:status,CAST(:steps AS jsonb),:elapsed)
                      ON CONFLICT(id) DO UPDATE SET status=excluded.status,steps=excluded.steps,
                      elapsed=excluded.elapsed,updated=clock_timestamp()""",
                      **self.fields, status=self.status, steps=json.dumps(self.steps), elapsed=self.elapsed())
        except SQLAlchemyError:
            logging.error('AI task log unavailable: %s', self.fields['id'])

    def elapsed(self):
        return int((monotonic()-self.started)*1000)

    def finish(self, status):
        last = self.steps[-1]
        last.update(status=status, ms=self.elapsed()-last['offset'])


def step(name, note='', previous='success'):
    task = current.get()
    if task is None:
        return
    if task.steps:
        task.finish(previous)
    task.steps.append(dict(name=name, note=note, status='running', offset=task.elapsed()))
    task.save()


def tokens(prompt,completion):
    task=current.get()
    if task and task.steps and all(type(x) is int and 0<=x<=100000000 for x in (prompt,completion)):
        task.steps[-1].update(prompt_tokens=prompt,completion_tokens=completion)
        task.steps[-1]['note']+=f' · 输入 {prompt} / 输出 {completion} tokens'


def diagnose(reason):
    task=current.get()
    if task and task.steps:
        task.steps[-1]['diagnosis']=reason


def block(reason):
    step(reason)
    if current.get():
        current.get().status = 'blocked'


def fallback(reason):
    step('使用本地结果', reason, 'fallback')
    if current.get():
        current.get().status = 'fallback'


@contextmanager
def track(member, kind, room=None):
    task = Task(member, kind, room)
    token = current.set(task)
    try:
        step('准备任务')
        yield task
        if task.status == 'running':
            task.status = 'success'
    except Exception as exc:
        code = getattr(exc, 'status_code', None)
        task.status = 'blocked' if code in (403, 423) else 'failed'
        task.steps[-1]['note'] = {
            403:'权限不足', 423:'测试期间暂停答疑', 422:'输入未通过检查',
            502:'模型调用或结果校验失败', 503:'助手未启用或未配置', 504:'模型请求超时'
        }.get(code, '执行异常，请检查服务状态')
        raise
    finally:
        current.reset(token)
        task.finish(task.status)
        task.save()


def history(db, org, status, kind, page):
    rows = query(db, """WITH tasks AS (
        SELECT *, CASE WHEN status='running' AND updated < now()-interval '15 minutes'
            THEN 'stale' ELSE status END AS state FROM ai_tasks WHERE org=:org
        )
        SELECT t.id,t.kind,t.role,t.started,t.state AS status,t.steps,c.name AS room,
        CASE WHEN t.role='student' THEN NULL ELSE u.name END AS actor,
        CASE WHEN t.state='running' THEN (extract(epoch FROM clock_timestamp()-t.started)*1000)::bigint
             ELSE t.elapsed END AS elapsed
        FROM tasks t LEFT JOIN classes c ON c.org=t.org AND c.id=t.room
        LEFT JOIN members m ON m.org=t.org AND m.id=t.actor LEFT JOIN users u ON u.id=m.account
        WHERE (:state='' OR t.state=:state) AND (:kind='' OR t.kind=:kind)
        ORDER BY t.started DESC,t.id DESC LIMIT 21 OFFSET :skip""",
        org=org,state=status,kind=kind,skip=(page-1)*20).all()
    return dict(items=[dict(r) for r in rows[:20]], more=len(rows)>20)
