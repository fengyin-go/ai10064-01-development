"""从文档库取出原文，按编辑选择的范围编稿。"""
from contextlib import closing
from datetime import datetime, timezone
import json
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.document_summary import (_connect, SummaryInput, api_generate_summary,
                                  extract_keywords, segment_text, compare_documents)
from app.services import service_for

router = APIRouter(prefix='/api/editor', tags=['组稿'])


def connect():
    db = _connect()
    db.execute('''CREATE TABLE IF NOT EXISTS editorial (
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL, parent INTEGER,
        body TEXT NOT NULL, created TEXT NOT NULL)''')
    return db


def save(kind, parent, body):
    now = datetime.now(timezone.utc).isoformat()
    with closing(connect()) as db, db:
        entry = db.execute('INSERT INTO editorial(kind,parent,body,created) VALUES (?,?,?,?)',
                           (kind, parent, json.dumps(body, ensure_ascii=False), now))
        return dict(body, id=entry.lastrowid, parent=parent, kind=kind, created=now)


def history(kind, parent=None):
    with closing(connect()) as db:
        records = db.execute('SELECT * FROM editorial WHERE kind=? AND (? IS NULL OR parent=?) ORDER BY id',
                             (kind, parent, parent))
        return [dict(json.loads(r['body']), id=r['id'], parent=r['parent'], created=r['created'], kind=kind)
                for r in records]


def require(kind, number):
    with closing(connect()) as db:
        row = db.execute('SELECT * FROM editorial WHERE id=? AND kind=?', (number, kind)).fetchone()
        if not row:
            raise HTTPException(404, f'{kind} {number} 不存在')
        return dict(json.loads(row['body']), id=row['id'], parent=row['parent'], created=row['created'], kind=kind)


def document(doc_id):
    with closing(connect()) as db:
        row = db.execute('SELECT * FROM docs WHERE id=?', (doc_id,)).fetchone()
        if not row:
            raise HTTPException(404, f'未登记原文 {doc_id}')
        return dict(row, tags=json.loads(row['tags']))


class Draft(BaseModel):
    doc_id: str
    method: Literal['extractive', 'abstractive', 'hybrid'] = 'extractive'
    max_len: int = Field(200, ge=50, le=2000)
    editor: str = '编辑部'
    sections: list[int] = Field(default_factory=list)
    summary_type: str = '中摘要'


@router.get('/sources/{doc_id}')
def outline(doc_id: str):
    row = document(doc_id)
    text = row['content']
    lang = row['lang']
    sentences = segment_text(text, lang, 1)
    terms = extract_keywords(text, lang=lang)
    return dict(doc_id=doc_id, title=row['title'], lang=lang, tags=row['tags'],
                sentences=sentences, keywords=terms, content=text)


@router.post('/drafts')
def compose(request: Draft):
    source = outline(request.doc_id)
    parts = source['sentences']
    selected = request.sections or list(range(1, len(parts)+1))
    if any(n < 1 or n > len(parts) for n in selected):
        raise HTTPException(422, '段号超出原文范围')
    text = '\n'.join(parts[n-1] for n in selected) if request.sections else source['content']
    if not 10 <= len(text) <= 50000:
        raise HTTPException(422, '选稿正文需为10至50000字')
    result = api_generate_summary(SummaryInput(doc_id=request.doc_id, text=text,
                                               method=request.method, max_len=request.max_len))
    rules = service_for('gen_rule').find_rules_for_type(request.summary_type)
    body = dict(result.model_dump(), original=text, title=source['title'], lang=source['lang'],
                tags=source['tags'], sections=selected, editor=request.editor, summary_type=request.summary_type,
                rules=[item['规则名称'] for item in rules], keywords=source['keywords'])
    with closing(connect()) as db, db:
        entry = db.execute('INSERT INTO summaries(doc_id, summary, method, created_at) VALUES (?,?,?,?)',
                           (request.doc_id, result.summary, request.method, datetime.now(timezone.utc).isoformat()))
        body['summary_id'] = entry.lastrowid
    return save('draft', None, body)


class Collection(BaseModel):
    docs: list[str] = Field(min_length=1, max_length=100)
    editor: str = '编辑部'


@router.post('/collections')
def compile_collection(request: Collection):
    drafts = []
    for code in request.docs:
        item = compose(Draft(doc_id=code, editor=request.editor))
        drafts.append(item['id'])
    return save('collection', None, dict(docs=request.docs, drafts=drafts, editor=request.editor))


@router.get('/similar/{doc_id}')
def related(doc_id: str):
    reference = document(doc_id)
    with closing(connect()) as db:
        others = db.execute('SELECT * FROM docs WHERE id!=? ORDER BY id', (doc_id,)).fetchall()
    if not others:
        return []
    ranking = compare_documents([reference['content']] + [row['content'] for row in others])
    return [dict(doc_id=others[match['index']-1]['id'], similarity=match['similarity']) for match in ranking]


@router.get('/records/{kind}')
def records(kind: str, parent: int | None = None, keyword: str = '', editor: str = ''):
    items = history(kind, parent)
    if editor:
        items = [r for r in items if r.get('editor') == editor]
    if keyword:
        items = [r for r in items if keyword.casefold() in r.get('title', '').casefold()]
    return items
