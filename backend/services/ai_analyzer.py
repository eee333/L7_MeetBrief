from pydantic import BaseModel,ConfigDict
from .transcription import request
from ..config import root,model,cfg

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid')
class Task(Strict):
    description:str
    owner:str|None
    deadline:str|None
class Summary(Strict):
    title:str
    overview:str
    topics:list[str]
    decisions:list[str]
    tasks:list[Task]
    questions:list[str]

def analyze(text):
    prompt=(root/'prompts/meeting_analysis.txt').read_text('utf8')
    result=request('chat/completions',json=dict(model=model,messages=[
        dict(role='system',content=prompt+' Язык ответа '+cfg['SUMMARY_LANGUAGE']),
        dict(role='user',content=text)],response_format=dict(type='json_schema',json_schema=dict(name='summary',strict=True,schema=Summary.model_json_schema()))))
    return Summary.model_validate_json(result['choices'][0]['message']['content']).model_dump()
