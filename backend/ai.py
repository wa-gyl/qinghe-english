import ipaddress
import json
import os
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx
from cryptography.fernet import Fernet, InvalidToken
from db import root, query

key_file=root/'.ai-key'


def cipher(create=False):
    if create and not key_file.exists():
        try:
            with os.fdopen(os.open(key_file,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
                f.write(Fernet.generate_key())
        except FileExistsError:
            pass
    return Fernet(key_file.read_bytes())


@dataclass
class Config:
    endpoint:str
    model:str
    vision:str
    key:str
    enabled:bool
    tutor:bool
    custom:bool=False


def settings(db=None,org=None):
    row=query(db,'SELECT * FROM ai_settings WHERE org=:o',o=org).first() if db is not None else None
    if not row:
        return Config(os.getenv('AI_CHAT_URL',''),os.getenv('AI_MODEL',''),os.getenv('AI_VISION_MODEL',''),
                      os.getenv('AI_KEY',''),True,os.getenv('TUTOR_AI')=='1')
    try:
        key=cipher().decrypt(row.secret).decode()
    except (InvalidToken,OSError,ValueError):
        key=''
    return Config(row.endpoint,row.model,row.vision,key,row.enabled,row.tutor,True)


def configured(config=None):
    c=config or settings()
    try:
        url=urlsplit(c.endpoint)
        return bool(c.enabled and url.scheme=='https' and url.hostname and not url.username
                    and c.model.strip() and c.key.strip())
    except ValueError:
        return False


def public_target(endpoint):
    try:
        url=httpx.URL(endpoint)
        if (url.scheme!='https' or not url.host or url.port is not None or url.userinfo
                or '?' in endpoint or '#' in endpoint or '\\' in endpoint or url.path=='/'):
            raise ValueError()
        addresses=[ipaddress.ip_address(x[4][0]) for x in socket.getaddrinfo(url.host,443,type=socket.SOCK_STREAM)]
        if not addresses or any(not ip.is_global or ip.is_multicast for ip in addresses):
            raise ValueError()
        return url,next((ip for ip in addresses if ip.version==4),addresses[0])
    except (ValueError,OSError,httpx.InvalidURL,UnicodeError):
        raise ValueError('请输入可解析的公网 HTTPS 接口完整地址，不含账号、参数或片段') from None


def chat(system,content,*,vision=False,timeout=20,config=None):
    c=config or settings()
    if not configured(c):
        raise ValueError('模型未配置')
    model=(c.vision if vision else None) or c.model
    try:
        headers={'Authorization':'Bearer '+c.key}
        body=dict(model=model,response_format={'type':'json_object'},messages=[
            dict(role='system',content=system),dict(role='user',content=content)])
        if c.custom:
            # Connect to the checked address while verifying TLS against the original host.
            url,ip=public_target(c.endpoint)
            host=url.raw_host.decode()
            headers['Host']=url.netloc.decode()
            with httpx.Client(trust_env=False,timeout=timeout) as client:
                response=client.post(url.copy_with(host=str(ip)),headers=headers,json=body,
                                     extensions={'sni_hostname':host})
        else:
            response=httpx.post(c.endpoint,timeout=timeout,headers=headers,json=body)
        response.raise_for_status()
        data=json.loads(response.json()['choices'][0]['message']['content'])
        if not isinstance(data,dict):
            raise ValueError()
        return data
    except (httpx.HTTPError,ValueError,KeyError,TypeError,IndexError):
        raise ValueError('模型服务或返回格式异常') from None
