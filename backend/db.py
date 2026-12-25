from pathlib import Path
from sqlalchemy import create_engine, text
from argon2 import PasswordHasher
import os

root = Path(__file__).resolve().parents[1]
password = (root/'.env').read_text().strip().split('=',1)[1]
engine = create_engine('postgresql+psycopg://postgres:'+password+'@127.0.0.1:55432/qinghe',pool_pre_ping=True)
hasher = PasswordHasher()

def query(db, sql, **kw):
    return db.execute(text(sql),kw).mappings()

def apply_migrations(db):
    db.exec_driver_sql('CREATE TABLE IF NOT EXISTS migrations(version int primary key)')
    applied = set(db.exec_driver_sql('SELECT version FROM migrations').scalars())
    for script in sorted((root / 'backend').glob('[0-9][0-9][0-9].sql')):
        version = int(script.stem)
        if version not in applied:
            db.exec_driver_sql(script.read_text())
            query(db, 'INSERT INTO migrations VALUES(:version)', version=version)


def migrate():
    with engine.begin() as db:
        apply_migrations(db)


def seed(db, password):
    for prefix,orgname in [('', '青禾英语'), ('other_', '星光英语')]:
        org = query(db,'INSERT INTO organizations(name) VALUES(:n) RETURNING id',n=orgname).one().id
        ids = {}
        for login,name in [('admin','林校长'),('teacher','周老师'),('student','林小雨'),('parent','陈女士'),('student2','王乐')]:
            account=query(db,'INSERT INTO users(login,name,password_hash) VALUES(:l,:n,:h) RETURNING id',
                          l=prefix+login,n=name,h=hasher.hash(password)).one().id
            ids[login]=query(db,'INSERT INTO members(org,account,role) VALUES(:o,:u,:r) RETURNING id',
                             o=org,u=account,r=login.rstrip('2')).one().id
        for name,student in [('珊瑚一班','student'),('海星二班','student2')]:
            room=query(db,'INSERT INTO classes(org,name) VALUES(:o,:n) RETURNING id',o=org,n=name).one().id
            query(db,"INSERT INTO access VALUES(:o,:r,:m,'student','{}')",o=org,r=room,m=ids[student])
            if student=='student':
                query(db,"INSERT INTO access VALUES(:o,:r,:m,'teacher','{view,grade,publish,teach,enroll,record,edit,approve}')",o=org,r=room,m=ids['teacher'])
        query(db,'INSERT INTO guardians(org,parent,child) VALUES(:o,:p,:c)',o=org,p=ids['parent'],c=ids['student'])

if __name__=='__main__':
    migrate()
    with engine.begin() as db:
        if os.getenv('DEMO_PASSWORD') and not query(db,'SELECT id FROM users').first():
            seed(db,os.environ['DEMO_PASSWORD'])
            print('新建模拟账号的初始密码，仅显示一次：',os.environ['DEMO_PASSWORD'])
