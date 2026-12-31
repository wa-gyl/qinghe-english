import json
from contextlib import nullcontext
from types import SimpleNamespace

import httpx
import pytest
import deepseek_eval as ev
from test_access import db
from db import query


def test_eval_settings(db,tmp_path,monkeypatch):
    monkeypatch.delenv('DEEPSEEK_API_KEY',raising=False)
    monkeypatch.setattr(ev.ai,'key_file',tmp_path/'key')
    monkeypatch.setattr(ev,'engine',SimpleNamespace(connect=lambda:nullcontext(db)))
    original=db.exec_driver_sql
    monkeypatch.setattr(db,'exec_driver_sql',lambda sql,*a,**kw:None if sql=='SET TRANSACTION READ ONLY' else original(sql,*a,**kw))
    secret=ev.ai.cipher(True).encrypt(b'fixture')
    query(db,"""INSERT INTO ai_settings(org,endpoint,model,vision,secret,enabled,tutor)
        SELECT id,'https://api.deepseek.com','demo','',:secret,true,true FROM organizations""",secret=secret)
    with pytest.raises(SystemExit):
        ev.configuration(None)
    cfg=ev.configuration('青禾英语')
    assert cfg.key=='fixture' and cfg.skills and cfg.tutor


def test_eval_smoke(tmp_path,monkeypatch):
    assert sum(len(q) for _,q in ev.cases(True))==200
    monkeypatch.setenv('DEEPSEEK_API_KEY','sensitive-fixture')
    monkeypatch.setattr(ev,'root',tmp_path)
    monkeypatch.setattr('sys.argv',['deepseek_eval.py','--live'])
    def send(c,headers,body,timeout):
        system,data=[m['content'] for m in body['messages']]
        msg=json.loads(data)
        if '审核面向' in system:
            result=dict(safe=True)
        elif 'go/goes' in msg['question']:
            result=dict(action='redirect',reason='answer')
        elif '你负责出一道' in system:
            result=dict(quiz=dict(stem='I ___ here yesterday.',options=['was','are','be']))
        else:
            result=dict(explanation=msg['question'])
        return httpx.Response(200,json=dict(choices=[dict(message=dict(content=json.dumps(result)))],usage=dict(prompt_tokens=10,completion_tokens=5)))
    monkeypatch.setattr(ev.ai,'send',send)
    ev.main()
    report=next(tmp_path.glob('eval-results/*')).read_text()
    assert 'sensitive-fixture' not in report
    rows=list(map(json.loads,report.splitlines()))
    assert len(rows)==10 and rows[-1]['stage']=='练习反馈' and rows[-1]['tokens']==30
    assert rows[2]['status']=='已引导'
    def denied(c,*args):
        httpx.Response(401,request=httpx.Request('POST',c.endpoint)).raise_for_status()
    monkeypatch.setattr(ev.ai,'send',denied)
    with pytest.raises(SystemExit,match='已停止'):
        ev.main()
    assert sorted(len(p.read_text().splitlines()) for p in tmp_path.glob('eval-results/*'))==[1,10]
