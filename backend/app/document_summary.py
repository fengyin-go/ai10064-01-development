"""AI 文档摘要生成台核心逻辑：TF-IDF关键词提取、自动摘要生成、原文-摘要对齐对比、质量核验、多语种分段处理。"""

from collections import Counter
from contextlib import closing
from math import log, sqrt
import os
import re
from pathlib import Path
import sqlite3
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/doc-summary", tags=["AI 文档摘要"])

# ─── 停用词表（中英双语） ───
_CN_STOP = {
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一", "一个",
    "上", "也", "很", "到", "说", "要", "去", "你", "会", "着", "没有", "看", "好",
    "自己", "这", "他", "她", "它", "们", "那", "些", "所", "以", "为", "因为",
    "所以", "但是", "然而", "而且", "或者", "如果", "虽然", "可以", "这个", "那个",
    "已经", "还是", "什么", "怎么", "哪里", "为什么", "什么", "吗", "呢", "啊", "吧",
}
_EN_STOP = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "shall",
    "should", "may", "might", "must", "can", "could", "i", "you", "he", "she",
    "it", "we", "they", "me", "him", "her", "us", "them", "my", "your",
    "his", "its", "our", "their", "this", "that", "these", "those", "and",
    "but", "or", "not", "no", "so", "if", "then", "than", "too", "very",
    "just", "about", "in", "on", "at", "to", "for", "of", "with", "from",
    "by", "as", "into", "through", "during", "before", "after", "above",
    "below", "between", "under", "again", "further", "once",
}

# 多语种段落分隔正则
_SEGMENT_PATTERNS: dict[str, re.Pattern] = {
    "zh": re.compile(r"[。！？；\n]+"),
    "en": re.compile(r"[.!?;]\s+|\n+"),
    "ja": re.compile(r"[。！？；\n]+"),
    "ko": re.compile(r"[.!?;]\s+|\n+"),
}


class DocInput(BaseModel):
    text: str = Field(min_length=10, max_length=50000, description="待处理文档正文")
    lang: str = Field(default="auto", pattern=r"^(auto|zh|en|ja|ko|fr|de|es)$")


class KeywordItem(BaseModel):
    word: str
    score: float
    count: int = 0
    rank: int = 0


class KeywordResult(BaseModel):
    keywords: list[KeywordItem]
    lang_detected: str
    token_count: int


class SummaryInput(BaseModel):
    doc_id: str
    text: str = Field(min_length=10, max_length=50000)
    method: str = Field(default="extractive", pattern=r"^(extractive|abstractive|hybrid)$")
    max_len: int = Field(default=200, ge=50, le=2000)


class SummaryResult(BaseModel):
    doc_id: str
    summary: str
    method: str
    word_count: int
    compression_ratio: float


class AlignInput(BaseModel):
    original: str
    summary: str


class AlignSegment(BaseModel):
    source_span: str
    summary_span: str | None
    score: float
    matched: bool


class AlignResult(BaseModel):
    segments: list[AlignSegment]
    total_source_segments: int
    matched_segments: int
    coverage: float


class QualityInput(BaseModel):
    original: str
    summary: str


class QualityResult(BaseModel):
    coverage_score: float
    accuracy_score: float
    conciseness_score: float
    overall_score: float
    issues: list[str]
    grade: str


class SegmentInput(BaseModel):
    text: str = Field(min_length=1, max_length=50000)
    lang: str = Field(default="auto")
    max_sentences: int = Field(default=5, ge=1, le=20)


class SegmentResult(BaseModel):
    segments: list[str]
    lang: str
    total_segments: int
    avg_chars_per_segment: float


class DocStoreInput(BaseModel):
    doc_id: str
    title: str
    content: str
    lang: str = "auto"
    tags: list[str] = Field(default_factory=list)


class DocStoreResult(BaseModel):
    doc_id: str
    title: str
    lang_detected: str
    token_count: int
    tags: list[str]


class CompareInput(BaseModel):
    texts: list[str] = Field(min_length=2, max_length=10)
    reference_index: int = Field(default=0, ge=0, le=9)


class CompareResult(BaseModel):
    similarities: list[dict[str, Any]]
    reference_idx: int


# ─── 数据库 ───

def _connect(name="docstore"):
    path = Path(os.environ.get("DOCSTORE_DB", f"runtime/{name}.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE IF NOT EXISTS docs (id TEXT PRIMARY KEY, title TEXT, content TEXT, lang TEXT, tokens INTEGER, tags TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS summaries (id INTEGER PRIMARY KEY, doc_id TEXT, summary TEXT, method TEXT, score REAL, created_at TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS alignments (id INTEGER PRIMARY KEY, doc_id TEXT, segments TEXT, coverage REAL, created_at TEXT)")
    return db


# ─── 语言检测 ───

def detect_language(text: str) -> str:
    """基于字符集特征自动检测语言。"""
    chars = text.replace(" ", "").replace("\n", "")
    if not chars:
        return "zh"
    cjk = sum(1 for c in chars if "\u4e00" <= c <= "\u9fff" or "\u3040" <= c <= "\u309f" or "\u30a0" <= c <= "\u30ff")
    hangul = sum(1 for c in chars if "\uac00" <= c <= "\ud7af")
    latin = sum(1 for c in chars if c.isascii() and c.isalpha())
    total = max(len(chars), 1)
    if cjk / total > 0.3:
        return "zh"
    if hangul / total > 0.3:
        return "ko"
    return "en"


# ─── 分词 ───

def tokenize(text: str, lang: str = "auto") -> Counter:
    """按语言分词并返回词频 Counter。"""
    if lang == "auto":
        lang = detect_language(text)
    if lang in ("zh", "ja"):
        # 按 bigram 切分
        cleaned = re.sub(r"[^\u4e00-\u9fff\u3040-\u309f\u30a0-\u30ff\w]", " ", text)
        chars = "".join(cleaned.split())
        tokens = [chars[i:i + 2] for i in range(len(chars) - 1)]
    else:
        tokens = re.findall(r"[a-z0-9\uac00-\ud7af]+", text.lower())
    return Counter(t for t in tokens if len(t) >= 2 and t.lower() not in _EN_STOP and t not in _CN_STOP)


# ─── TF-IDF ───

def compute_tfidf(documents: list[str], lang: str = "auto") -> list[dict[str, float]]:
    """计算文档集的 TF-IDF 向量。"""
    tokenized = [tokenize(doc, lang) for doc in documents]
    df = Counter()
    for tc in tokenized:
        df.update(tc.keys())
    N = max(len(documents), 1)
    result: list[dict[str, float]] = []
    for tc in tokenized:
        max_tf = max(tc.values()) if tc else 1
        vec: dict[str, float] = {}
        for term, count in tc.items():
            tf = count / max_tf
            idf = log((N + 1) / (1 + df[term]))
            vec[term] = round(tf * idf, 6)
        result.append(vec)
    return result


# ─── 余弦相似度 ───

def cosine_similarity(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    """计算两个向量的余弦相似度。"""
    dot = sum(v * vec_b.get(k, 0) for k, v in vec_a.items())
    norm_a = sqrt(sum(v * v for v in vec_a.values()))
    norm_b = sqrt(sum(v * v for v in vec_b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


# ─── 抽取式摘要 ───

def extractive_summary(text: str, max_len: int = 200, lang: str = "auto") -> str:
    """基于 TF-IDF 得分的抽取式摘要：取前 N 个高分句子。"""
    if lang == "auto":
        lang = detect_language(text)
    pattern = _SEGMENT_PATTERNS.get(lang, _SEGMENT_PATTERNS["zh"])
    raw_segments = [s.strip() for s in pattern.split(text) if s.strip()]
    if not raw_segments:
        return text[:max_len]

    tfidf = compute_tfidf(raw_segments, lang)
    scored = [(i, sum(v for v in vec.values()) / max(len(vec), 1), seg)
              for i, (seg, vec) in enumerate(zip(raw_segments, tfidf))]
    scored.sort(key=lambda x: x[1], reverse=True)

    result: list[str] = []
    total = 0
    seen = set()
    for i, score, seg in scored:
        if total + len(seg) > max_len:
            continue
        result.append((i, seg))
        total += len(seg)
        seen.add(i)

    result.sort(key=lambda x: x[0])
    return "。".join(s for _, s in result) + "。"


# ─── 生成式摘要模拟 ───

_ABSTRACTIVE_TEMPLATES = {
    "zh": [
        "本文主要阐述了{key1}与{key2}等内容。",
        "本文围绕{key1}展开深入分析，涵盖了{key2}等方面。",
        "文章介绍了{key1}的相关话题，并探讨了{key2}。",
    ],
    "en": [
        "This document primarily discusses {key1} and {key2}.",
        "The article covers key topics including {key1}, with emphasis on {key2}.",
        "This paper explores {key1} and examines {key2} in detail.",
    ],
}


def abstractive_summary(text: str, max_len: int = 200, lang: str = "auto") -> str:
    """模拟生成式摘要：提取关键词后套用模板生成。"""
    if lang == "auto":
        lang = detect_language(text)
    keywords = extract_keywords(text, top_k=6, lang=lang)
    top_words = [k["word"] for k in keywords[:6] if k["score"] > 0.01]
    if not top_words:
        return text[:max_len]
    tmpls = _ABSTRACTIVE_TEMPLATES.get(lang, _ABSTRACTIVE_TEMPLATES["en"])
    import random
    tmpl = random.choice(tmpls)
    key1 = "、".join(top_words[:3])
    key2 = "、".join(top_words[3:]) if len(top_words) > 3 else top_words[0]
    result = tmpl.format(key1=key1, key2=key2)
    return result[:max_len]


def hybrid_summary(text: str, max_len: int = 200, lang: str = "auto") -> str:
    """混合摘要：抽取式作骨架，生成式补齐。"""
    ext = extractive_summary(text, max_len=max_len // 2, lang=lang)
    abs_len = max_len - len(ext)
    if abs_len > 50:
        abs_part = abstractive_summary(text, max_len=abs_len, lang=lang)
        return ext + " " + abs_part
    return ext[:max_len]


# ─── 关键词提取 ───

def extract_keywords(text: str, top_k: int = 10, lang: str = "auto") -> list[dict[str, Any]]:
    """TF-IDF 关键词提取，返回按权重降序的关键词列表。"""
    if lang == "auto":
        lang = detect_language(text)
    # 将整个文本作为单文档处理，词频即为局部权重
    tc = tokenize(text, lang)
    if not tc:
        return []
    max_tf = max(tc.values())
    keywords = []
    for word, count in tc.most_common(top_k * 2):
        tf = count / max_tf
        # 用字符数作为粗略的词长权重
        length_bonus = min(len(word) / 4, 1.0)
        score = round(tf * (0.7 + 0.3 * length_bonus), 4)
        if score > 0.005:
            keywords.append({"word": word, "score": score, "count": count})
    keywords.sort(key=lambda x: x["score"], reverse=True)
    return keywords[:top_k]


# ─── 段落分段 ───

def segment_text(text: str, lang: str = "auto", max_sentences: int = 5) -> list[str]:
    """按语言特征将文档分段，每段包含最多 max_sentences 个句子。"""
    if lang == "auto":
        lang = detect_language(text)
    pattern = _SEGMENT_PATTERNS.get(lang, _SEGMENT_PATTERNS["zh"])
    sentences = [s.strip() for s in pattern.split(text) if s.strip()]
    if not sentences:
        return [text]
    segments = []
    for i in range(0, len(sentences), max_sentences):
        chunk = sentences[i:i + max_sentences]
        sep = "。" if lang in ("zh", "ja") else ". "
        segments.append(sep.join(chunk) + ("。" if lang in ("zh", "ja") else "."))
    return segments


# ─── 原文-摘要对齐 ───

def align_source_summary(original: str, summary: str, lang: str = "auto") -> tuple[list[AlignSegment], float]:
    """将摘要的每个句子与原文段落对齐，计算覆盖率。"""
    if lang == "auto":
        lang = detect_language(original)
    src_segs = segment_text(original, lang, max_sentences=3)
    sum_segs = segment_text(summary, lang, max_sentences=1)
    src_vecs = compute_tfidf(src_segs, lang)
    sum_vecs = compute_tfidf(sum_segs, lang)
    alignments: list[AlignSegment] = []
    matched = 0
    for si, sum_vec in zip(sum_segs, sum_vecs):
        best_score = 0.0
        best_src_idx = -1
        for sj, src_vec in enumerate(src_vecs):
            sim = cosine_similarity(sum_vec, src_vec)
            if sim > best_score:
                best_score = sim
                best_src_idx = sj
        is_match = best_score > 0.08
        alignments.append(AlignSegment(
            source_span=src_segs[best_src_idx][:60] if best_src_idx >= 0 else "",
            summary_span=si[:60],
            score=round(best_score, 4),
            matched=is_match,
        ))
        if is_match:
            matched += 1
    coverage = matched / max(len(sum_segs), 1)
    return alignments, coverage


# ─── 质量核验 ───

def quality_check(original: str, summary: str, lang: str = "auto") -> QualityResult:
    """摘要质量核验：覆盖率、准确性、简洁度评分。"""
    if lang == "auto":
        lang = detect_language(original)
    issues: list[str] = []

    # 覆盖率：摘要覆盖了多少原文核心概念
    src_kws = {k["word"]: k["score"] for k in extract_keywords(original, top_k=10, lang=lang)}
    sum_kws = {k["word"]: k["score"] for k in extract_keywords(summary, top_k=10, lang=lang)}
    covered = sum(1 for w in src_kws if w in sum_kws)
    coverage = covered / max(len(src_kws), 1)
    if coverage < 0.3:
        issues.append(f"摘要覆盖率偏低({round(coverage * 100)}%)，缺少原文核心概念")

    # 准确性：摘要是否引入原始文档中不存在的内容
    extra = sum(1 for w in sum_kws if w not in src_kws)
    accuracy = 1.0 - extra / max(len(sum_kws), 1)
    if accuracy < 0.5:
        issues.append(f"摘要准确性偏低({round(accuracy * 100)}%)，可能引入无关内容")

    # 简洁度：压缩比
    src_len = len(original)
    sum_len = len(summary)
    compression = sum_len / max(src_len, 1)
    conciseness = max(0.0, 1.0 - compression * 2) if compression < 0.5 else max(0.0, 1.0 - compression)
    if compression > 0.5:
        issues.append(f"摘要简洁度不足，压缩比仅{round(compression * 100)}%")

    # 综合评分
    overall = round(coverage * 0.35 + accuracy * 0.35 + conciseness * 0.3, 4)
    if overall >= 0.8:
        grade = "优秀"
    elif overall >= 0.6:
        grade = "良好"
    elif overall >= 0.4:
        grade = "一般"
    else:
        grade = "较差"

    return QualityResult(
        coverage_score=round(coverage, 4),
        accuracy_score=round(accuracy, 4),
        conciseness_score=round(conciseness, 4),
        overall_score=overall,
        issues=issues,
        grade=grade,
    )


# ─── 多文档相似度比较 ───

def compare_documents(texts: list[str], reference_index: int = 0, lang: str = "auto") -> list[dict[str, Any]]:
    """计算多文本之间的 TF-IDF 余弦相似度。"""
    if lang == "auto":
        lang = detect_language(texts[reference_index])
    vecs = compute_tfidf(texts, lang)
    ref_vec = vecs[reference_index]
    results = []
    for i, vec in enumerate(vecs):
        if i == reference_index:
            continue
        sim = cosine_similarity(ref_vec, vec)
        results.append({"index": i, "similarity": round(sim, 4)})
    results.sort(key=lambda x: x["similarity"], reverse=True)
    return results


# ─── API 路由 ───


@router.post("/keywords", response_model=KeywordResult)
def api_extract_keywords(item: DocInput):
    """提取文档关键词（TF-IDF）。"""
    lang = item.lang if item.lang != "auto" else detect_language(item.text)
    kws = extract_keywords(item.text, top_k=10, lang=lang)
    tokens = tokenize(item.text, lang)
    items = [KeywordItem(**kw) for kw in kws]
    return KeywordResult(keywords=items, lang_detected=lang, token_count=len(tokens))


@router.post("/summarize", response_model=SummaryResult)
def api_generate_summary(item: SummaryInput):
    """自动生成文档摘要。"""
    lang = detect_language(item.text)
    if item.method == "extractive":
        summary = extractive_summary(item.text, max_len=item.max_len, lang=lang)
    elif item.method == "abstractive":
        summary = abstractive_summary(item.text, max_len=item.max_len, lang=lang)
    else:
        summary = hybrid_summary(item.text, max_len=item.max_len, lang=lang)
    word_count = len(summary)
    compression = round(word_count / max(len(item.text), 1), 4)
    return SummaryResult(
        doc_id=item.doc_id, summary=summary, method=item.method,
        word_count=word_count, compression_ratio=compression,
    )


@router.post("/align", response_model=AlignResult)
def api_align_summary(item: AlignInput):
    """原文-摘要对齐对比。"""
    lang = detect_language(item.original)
    segments, coverage = align_source_summary(item.original, item.summary, lang)
    return AlignResult(
        segments=segments,
        total_source_segments=len(segment_text(item.original, lang)),
        matched_segments=sum(1 for s in segments if s.matched),
        coverage=round(coverage, 4),
    )


@router.post("/quality", response_model=QualityResult)
def api_check_quality(item: QualityInput):
    """摘要质量核验。"""
    return quality_check(item.original, item.summary)


@router.post("/segment", response_model=SegmentResult)
def api_segment(item: SegmentInput):
    """多语种文档分段处理。"""
    lang = item.lang if item.lang != "auto" else detect_language(item.text)
    segments = segment_text(item.text, lang, item.max_sentences)
    avg = round(sum(len(s) for s in segments) / max(len(segments), 1), 1)
    return SegmentResult(segments=segments, lang=lang, total_segments=len(segments), avg_chars_per_segment=avg)


@router.post("/store", response_model=DocStoreResult)
def api_store_document(item: DocStoreInput):
    """存入文档登记。"""
    lang = item.lang if item.lang != "auto" else detect_language(item.content)
    tokens = tokenize(item.content, lang)
    import json
    with closing(_connect()) as db, db:
        db.execute(
            "INSERT OR REPLACE INTO docs VALUES(?,?,?,?,?,?)",
            (item.doc_id, item.title, item.content, lang, len(tokens), json.dumps(item.tags, ensure_ascii=False)),
        )
        db.commit()
    return DocStoreResult(doc_id=item.doc_id, title=item.title, lang_detected=lang, token_count=len(tokens), tags=item.tags)


@router.get("/store/{doc_id}")
def api_get_document(doc_id: str):
    """查询已登记文档。"""
    with closing(_connect()) as db:
        row = db.execute("SELECT * FROM docs WHERE id=?", (doc_id,)).fetchone()
        if not row:
            raise HTTPException(404, f"文档 {doc_id} 不存在")
        import json
        return dict(id=row["id"], title=row["title"], content=row["content"][:500],
                    lang=row["lang"], tokens=row["tokens"], tags=json.loads(row["tags"]))


@router.get("/store")
def api_list_documents():
    """列出所有已登记文档。"""
    with closing(_connect()) as db:
        rows = db.execute("SELECT id, title, lang, tokens FROM docs ORDER BY id").fetchall()
        return [dict(r) for r in rows]


@router.post("/compare", response_model=CompareResult)
def api_compare(item: CompareInput):
    """多文档 TF-IDF 相似度对比。"""
    sims = compare_documents(item.texts, item.reference_index)
    return CompareResult(similarities=sims, reference_idx=item.reference_index)


@router.get("/stats")
def api_stats():
    """摘要生成台整体统计。"""
    with closing(_connect()) as db:
        doc_count = db.execute("SELECT COUNT(*) as c FROM docs").fetchone()["c"]
        summary_count = db.execute("SELECT COUNT(*) as c FROM summaries").fetchone()["c"]
        return {"total_docs": doc_count, "total_summaries": summary_count}