from io import BytesIO
import secrets
from uuid import UUID
from zipfile import ZipFile

import xlsxwriter
from fastapi import Response, APIRouter, HTTPException, Request
from openpyxl import load_workbook
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from db import query, hasher


class Move(BaseModel):
    source: UUID
    destination: UUID | None


def preview(raw,account):
    roles={'学生':'student','教师':'teacher','家长':'parent'}
    try:
        with ZipFile(BytesIO(raw)) as z:
            if len(z.filelist)>200 or sum(x.file_size for x in z.filelist)>8*1024**2:
                raise ValueError()
        book=load_workbook(BytesIO(raw),read_only=True,keep_links=False)
        try:
            sheet=book.worksheets[0]
            if (sheet.max_row or 0)>101 or (sheet.max_column or 0)>3:
                raise HTTPException(422,'请仅保留三列、表头及最多 100 行数据')
            records=[]
            seen=set()
            for i,row in enumerate(sheet.iter_rows(max_row=102,max_col=4),1):
                cells=[str(c.value).strip() if c.value is not None else '' for c in row]
                if i==1:
                    if cells!=['账号','姓名','身份','']:
                        raise HTTPException(422,'首行应为：账号、姓名、身份')
                    continue
                if not any(cells):
                    continue
                login,name,role,extra=cells
                if extra or i>101 or any(c.data_type=='f' for c in row) or any(c in name for c in ',，\t\n\r'):
                    raise HTTPException(422,f'第 {i} 行含公式、额外列或不支持的分隔符')
                if login in seen:
                    raise HTTPException(422,f'第 {i} 行账号重复')
                try:
                    account(login=login,name=name,role=roles.get(role))
                except ValueError:
                    raise HTTPException(422,f'第 {i} 行账号、姓名或身份无效')
                seen.add(login)
                records.append([login,name,role])
            if not records:
                raise HTTPException(422,'未找到账号记录')
            return records
        finally:
            book.close()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422,'无法读取，请使用未加密的标准 XLSX 模板') from None


def routes(ME,DB,admin,require,audit,account):
    router=APIRouter(prefix='/api/v1/admin')

    @router.get('/template.xlsx')
    def template(m=ME):
        admin(m)
        stream=BytesIO()
        with xlsxwriter.Workbook(stream,{'in_memory':True}) as book:
            sheet=book.add_worksheet('账号建档')
            sheet.set_column('A:C',26,book.add_format({'num_format':'@'}))
            sheet.set_row(0,26)
            sheet.write_row('A1',['账号','姓名','身份'],book.add_format({
                'bold':True,'font_color':'white','bg_color':'#116759','valign':'vcenter'}))
            sheet.data_validation('C2:C101',{'validate':'list','source':['教师','学生','家长']})
            sheet.freeze_panes(1,0)
        return Response(stream.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                        headers={'Content-Disposition':'attachment; filename=qinghe-accounts.xlsx'})

    @router.post('/preview')
    async def upload(request:Request,m=ME):
        admin(m)
        data=bytearray()
        async for part in request.stream():
            if len(data)+len(part)>1024**2:
                raise HTTPException(413,'Excel 文件不能超过 1 MB')
            data.extend(part)
        return await run_in_threadpool(preview,data,account)

    @router.get('/operations')
    def overview(m=ME,db=DB):
        admin(m)
        links=query(db,"""SELECT parent,child FROM guardians WHERE org=:o""",o=m.org).all()
        students=query(db,"SELECT room,member FROM access WHERE org=:o AND role='student'",o=m.org).all()
        logs=query(db,"""SELECT a.id,a.at,a.action,a.target,u.name FROM audit a
            JOIN members x ON x.id=a.actor JOIN users u ON u.id=x.account
            WHERE x.org=:o ORDER BY a.id DESC LIMIT 100""",o=m.org).all()
        return dict(links=links,students=students,logs=logs)

    @router.post('/reset/{member}')
    def reset(member:UUID,m=ME,db=DB):
        admin(m)
        user=query(db,"""SELECT u.id,u.login FROM users u JOIN members x ON x.account=u.id
            WHERE x.id=:id AND x.org=:o AND x.active AND x.role!='admin'
            AND NOT EXISTS(SELECT 1 FROM members y WHERE y.account=u.id AND y.id!=x.id)
            FOR UPDATE OF u""",id=member,o=m.org).first()
        require(user)
        password=secrets.token_urlsafe(12)
        query(db,"UPDATE users SET password_hash=:h,reset_until=now()+interval '24 hours' WHERE id=:u",
              h=hasher.hash(password),u=user.id)
        query(db,'DELETE FROM sessions WHERE member=:m',m=member)
        query(db,'DELETE FROM failures WHERE login=:l',l=user.login)
        audit(db,m,'重置密码',user.login)
        return dict(login=user.login,password=password)

    @router.post('/move/{student}')
    def move(student:UUID,body:Move,m=ME,db=DB):
        admin(m)
        args=dict(o=m.org,s=student,r=body.source,d=body.destination)
        require(query(db,"""SELECT 1 FROM access WHERE org=:o AND room=:r AND member=:s
                    AND role='student' FOR UPDATE""",**args).first())
        if body.destination:
            require(body.destination!=body.source and query(db,
                'SELECT 1 FROM classes WHERE org=:o AND id=:d',**args).first())
            if not query(db,"""INSERT INTO access VALUES(:o,:d,:s,'student','{}')
                         ON CONFLICT DO NOTHING RETURNING member""",**args).first():
                raise HTTPException(409,'学生已经在目标班级')
        query(db,'DELETE FROM access WHERE room=:r AND member=:s',**args)
        query(db,"""UPDATE invites SET status='rejected' WHERE applicant=:s AND room=:r
                 AND status='pending'""",**args)
        audit(db,m,'转班' if body.destination else '退班',f'{student} / {body.source} → {body.destination or "退出"}')
        return {'ok':True}

    @router.delete('/guardians/{parent}/{child}')
    def unlink(parent:UUID,child:UUID,m=ME,db=DB):
        admin(m)
        require(query(db,"""DELETE FROM guardians WHERE org=:o AND parent=:p AND child=:c
                    RETURNING child""",o=m.org,p=parent,c=child).first())
        query(db,"UPDATE invites SET status='rejected' WHERE applicant=:p AND child=:c AND status='pending'",
              p=parent,c=child)
        query(db,'DELETE FROM sessions WHERE member=:p',p=parent)
        audit(db,m,'解除绑定',f'{parent} / {child}')
        return {'ok':True}

    return router
