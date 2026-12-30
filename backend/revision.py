"""Spaced review from the latest released marks and completed practice, in Beijing time."""
from collections import defaultdict
from datetime import timedelta,timezone

from db import query

INTERVALS=(1,3,7,14,30)


def schedule(start,rounds,today):
    due=start+timedelta(days=1)
    passed=0
    mistakes=0
    last=None
    for day,correct in rounds:
        last=correct
        if correct<3:
            mistakes+=1
            passed=0
            due=day+timedelta(days=1)
        elif due and day>=due:
            passed+=1
            due=day+timedelta(days=INTERVALS[passed]) if passed<len(INTERVALS) else None
    level=3 if due is None else 2 if passed else 1 if last else 0
    return dict(due=due,ready=bool(due and due<=today),passed=passed,level=level,
                mistakes=mistakes,last=last,rounds=len(rounds))


def plan(db,room,student):
    # Always use the full released history, even when the report covers only the last week.
    params=dict(room=room,student=student,whole=student is None)
    rows=query(db,"""WITH latest AS (
        SELECT DISTINCT ON (g.paper,g.student) g.paper,g.student,g.scores,g.released
        FROM marks g JOIN papers p ON p.id=g.paper
        JOIN access a ON a.member=g.student AND a.room=p.room
        JOIN members m ON m.id=a.member AND m.active
        WHERE p.room=:room AND p.published IS NOT NULL AND p.opens<=now()
          AND g.released IS NOT NULL AND (:whole OR g.student=:student)
        ORDER BY g.paper,g.student,g.version DESC
    )
    SELECT g.student,t.id,t.name,t.skill,max(g.released) AS started,count(*) AS lost
    FROM latest g JOIN question_topics qt ON qt.paper=g.paper
    JOIN topics t ON t.id=qt.topic JOIN papers p ON p.id=g.paper
    WHERE CAST(g.scores->>qt.position AS numeric)<CAST(p.questions->qt.position->>'points' AS numeric)
    GROUP BY g.student,t.id,t.name,t.skill""",**params).all()
    if not rows:
        return []
    today=query(db,
        "SELECT CAST(clock_timestamp() AT TIME ZONE 'Asia/Shanghai' AS date) AS today").one().today
    starts={(r.student,r.id):r.started for r in rows}
    history=defaultdict(list)
    for run in query(db,"""SELECT student,topic,finished,CAST(finished AT TIME ZONE 'Asia/Shanghai' AS date) AS day,
             cardinality(array_positions(scores,true)) AS correct FROM practice_runs
             WHERE room=:room AND (:whole OR student=:student) AND finished>=:first AND scores IS NOT NULL
             ORDER BY finished,id""",**params,first=min(starts.values())):
        key=run.student,run.topic
        if key in starts and run.finished>=starts[key]:
            history[key].append((run.day,run.correct))
    grouped={}
    individual=[]
    for row in rows:
        start=row.started.astimezone(timezone(timedelta(hours=8))).date()
        state=schedule(start,history[row.student,row.id],today)
        info=dict(id=row.id,name=row.name,skill=row.skill)
        if student:
            individual.append(dict(**info,**state,lost=row.lost))
        else:
            group=grouped.setdefault(row.id,dict(**info,learners=0,ready=0,completed=0,repeat=0))
            group['learners']+=1
            group['ready']+=state['ready']
            group['completed']+=state['due'] is None
            group['repeat']+=state['mistakes']>=2 and state['passed']==0
    if student:
        return sorted(individual,key=lambda x:(not x['ready'],x['due'] is None,x['due'],-x['mistakes'],-x['lost'],x['name']))
    return sorted(grouped.values(),key=lambda x:(-x['ready'],-x['repeat'],-x['learners'],x['name']))
