"""签核稿排版、发版与渠道取件。"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.editorial import history, require, save
from app.proofing import approved
from app.services import service_for

router = APIRouter(prefix='/api/editor', tags=['分发'])


class Layout(BaseModel):
    platform: str = '微博'
    template: str = ''


@router.post('/drafts/{number}/layout')
def typeset(number: int, layout: Layout):
    draft, signature = approved(number)
    tweets = service_for('tweet_gen')
    text = tweets.generate_tweet(draft['summary'], layout.platform)
    compliance = tweets.check_platform_compliance(text, layout.platform)
    notice = ''
    if layout.template:
        notice = service_for('notify_temp').render_template(layout.template, {
            '标题': draft['title'], '摘要': text, '平台': layout.platform, '审核人': signature['reviewer']})
    return save('layout', number, dict(layout.model_dump(), text=text, notice=notice,
                                       compliance=compliance, signature=signature['id'], editor=draft['editor'],
                                       title=draft['title'], doc_id=draft['doc_id']))


class Edition(BaseModel):
    issue: str = Field(min_length=1)
    layouts: list[int] = Field(min_length=1, max_length=100)
    publisher: str


@router.post('/editions')
def publish(request: Edition):
    articles = []
    for item in request.layouts:
        page = require('layout', item)
        if not page['compliance']['compliant']:
            raise HTTPException(409, '渠道字数超限')
        articles.append({k: page[k] for k in ('id', 'platform', 'text', 'notice', 'title', 'doc_id')})
    return save('edition', None, dict(request.model_dump(), articles=articles))


@router.post('/editions/{number}/withdraw')
def withdraw(number: int):
    edition = require('edition', number)
    return save('withdrawal', number, dict(issue=edition['issue'], layouts=edition['layouts']))


@router.get('/editions/{number}/download')
def download(number: int, platform: str = ''):
    edition = require('edition', number)
    if history('withdrawal', number):
        raise HTTPException(410, '该期已撤回')
    pages = [p for p in edition['articles'] if not platform or p['platform'] == platform]
    return dict(issue=edition['issue'], articles=pages)


class Pickup(BaseModel):
    channel: str
    recipient: str = Field(min_length=1)


@router.post('/editions/{number}/pickup')
def pickup(number: int, request: Pickup):
    package = download(number, request.channel)
    if not package['articles']:
        raise HTTPException(404, '本期无该渠道的稿件')
    notices = [page['notice'] for page in package['articles'] if page['notice']]
    return save('pickup', number, dict(request.model_dump(), issue=package['issue'], notices=notices,
                                       pages=[page['id'] for page in package['articles']]))


@router.post('/pickups/{number}/ack')
def confirm(number: int):
    receipt = require('pickup', number)
    return save('delivery', number, dict(recipient=receipt['recipient'], accepted=receipt['pages'],
                                         channel=receipt['channel'], issue=receipt['issue']))


@router.get('/editions/{number}/balance')
def balance(number: int):
    edition = require('edition', number)
    delivered = []
    pending = []
    for receipt in history('pickup', number):
        confirmations = history('delivery', receipt['id'])
        if confirmations:
            delivered.extend(row['accepted'] for row in confirmations)
        else:
            pending.append(receipt['id'])
    return dict(issue=edition['issue'], delivered=delivered, pending=pending)
