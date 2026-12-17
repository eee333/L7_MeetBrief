def render(m,fmt,content):
    seconds=round(m.duration)
    meta=f'{m.name}  •  {m.date.replace("T"," ")}  •  {seconds//60}:{seconds%60:02}'
    sections=[]
    if content!='transcript':
        for key,title in zip(['overview','topics','decisions','tasks','questions'],['Краткое содержание','Ключевые темы','Принятые решения','Задачи и поручения','Открытые вопросы']):
            value=m.summary[key]
            if key=='tasks' and value:
                value=[['Задача','Ответственный','Срок']]+[[t[k] or 'Не указано' for k in ('description','owner','deadline')] for t in value]
            sections.append((title,value or 'Не зафиксировано'))
    if content!='summary': sections.append(('Расшифровка',m.transcript))
    if fmt=='pdf':
        from .pdf import build
        return build(m.title,meta,sections)
    md=fmt=='md'
    lines=[('# ' if md else '')+m.title,meta]
    for title,v in sections:
        lines.append(('## ' if md else '')+title)
        if isinstance(v,list):
            if isinstance(v[0],list):
                rows=[' | '.join(x.replace('|','/').replace('\n',' ') for x in row) for row in v]
                if md: rows.insert(1,'--- | --- | ---')
            else: rows=['- '+x for x in v]
            v='\n'.join(rows)
        lines.append(v)
    return '\n\n'.join(lines)
