"""稿件机检、人工签核和复校。"""
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.document_summary import quality_check, align_source_summary
from app.editorial import history, require, save
from app.services import service_for

router = APIRouter(prefix='/api/editor', tags=['核验'])


@router.post('/drafts/{number}/inspect')
def inspect_draft(number: int):
    draft = require('draft', number)
    original, summary = draft['original'], draft['summary']
    scores = quality_check(original, summary, draft['lang'])
    pairs, matched = align_source_summary(original, summary, draft['lang'])
    missing = service_for('source_compare').detect_missing_content(original, summary)
    length = service_for('summary_dict').check_length_compliance(summary, draft['summary_type'])
    return save('inspection', number, dict(scores.model_dump(), alignment=[item.model_dump() for item in pairs],
                                         matched=matched, missing=missing, length=length,
                                         doc_id=draft['doc_id'], title=draft['title'], editor=draft['editor']))


class Correction(BaseModel):
    summary: str = Field(min_length=1, max_length=2000)
    editor: str


@router.post('/drafts/{number}/correct')
def correct(number: int, request: Correction):
    draft = require('draft', number)
    body = {k: v for k, v in draft.items() if k not in ('id', 'created', 'parent', 'kind', 'summary_id')}
    body.update(summary=request.summary, editor=request.editor, method='人工修订', word_count=len(request.summary),
                compression_ratio=round(len(request.summary)/len(draft['original']), 4))
    return save('draft', number, body)


class Review(BaseModel):
    reviewer: str = Field(min_length=1)
    decision: Literal['通过', '退修', '撤回']
    note: str = ''


@router.post('/inspections/{check}/sign')
def sign(check: int, review: Review):
    report = require('inspection', check)
    draft = require('draft', report['parent'])
    if review.decision == '通过' and not report['length']['compliant']:
        raise HTTPException(409, '稿件未满足字典长度要求')
    return save('signature', draft['id'], dict(review.model_dump(), check=check, grade=report['grade'],
                                             doc_id=draft['doc_id'], editor=draft['editor'], title=draft['title']))


def approved(number):
    draft = require('draft', number)
    signs = history('signature', number)
    if not signs or signs[-1]['decision'] != '通过':
        raise HTTPException(409, '请先完成核验并通过签核')
    return draft, signs[-1]


@router.get('/queue')
def queue(reviewer: str = '', decision: str = '', tag: str = ''):
    results = []
    for draft in history('draft'):
        if tag and tag not in draft['tags']:
            continue
        signs = history('signature', draft['id'])
        current = signs[-1] if signs else {'decision': '待核', 'reviewer': ''}
        if decision and current['decision'] != decision:
            continue
        if reviewer and current['reviewer'] != reviewer:
            continue
        results.append(dict(draft=draft['id'], title=draft['title'], editor=draft['editor'],
                            decision=current['decision'], reviewer=current['reviewer']))
    return results


@router.post('/collections/{number}/inspect')
def inspect_collection(number: int):
    collection = require('collection', number)
    checks = [inspect_draft(draft) for draft in collection['drafts']]
    passed = [row['parent'] for row in checks if row['length']['compliant'] and not row['issues']]
    return save('assessment', number, dict(checks=[row['id'] for row in checks], qualified=passed,
                                         pending=[n for n in collection['drafts'] if n not in passed]))
