import json
import os
from urllib.parse import urlsplit

import httpx


def configured():
    try:
        url=urlsplit(os.getenv('AI_CHAT_URL',''))
        return bool(url.scheme=='https' and url.hostname and not url.username
                    and os.getenv('AI_MODEL','').strip() and os.getenv('AI_KEY','').strip())
    except ValueError:
        return False


def chat(system,content,*,vision=False,timeout=20):
    if not configured():
        raise ValueError('模型未配置')
    model=(os.getenv('AI_VISION_MODEL') if vision else None) or os.environ['AI_MODEL']
    try:
        response=httpx.post(os.environ['AI_CHAT_URL'],timeout=timeout,
            headers={'Authorization':'Bearer '+os.environ['AI_KEY']},
            json=dict(model=model,response_format={'type':'json_object'},messages=[
                dict(role='system',content=system),dict(role='user',content=content)]))
        response.raise_for_status()
        data=json.loads(response.json()['choices'][0]['message']['content'])
        if not isinstance(data,dict):
            raise ValueError()
        return data
    except (httpx.HTTPError,ValueError,KeyError,TypeError,IndexError):
        raise ValueError('模型服务或返回格式异常') from None
