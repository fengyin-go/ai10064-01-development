/** AI 文档摘要生成台 - 前端域名数据处理工具集。
 *  对应后端各领域服务的数据流转换逻辑，供 WorkbenchView 和各面板使用。
 */

import type { EntryRow, OverviewResult } from './types'

/** 文档语种分布统计 */
export interface LangDistribution {
  zh: number
  en: number
  ja: number
  ko: number
  other: number
}

/** 摘要生成趋势数据点 */
export interface SummaryTrendPoint {
  date: string
  count: number
  qualityAvg: number
}

/** 质量核验分布 */
export interface QualityDistribution {
  excellent: number
  good: number
  fair: number
  poor: number
}

// ─── 数据转换工具 ───

/** 将后端行数据转换为前端展示格式 */
export function normalizeRows(rows: EntryRow[]): EntryRow[] {
  return rows.map(row => ({
    ...row,
    status: row.status || '草稿',
    pending: row.pending ?? true,
    abnormal: row.abnormal ?? false,
  }))
}

/** 计算语种分布（基于文档登记数据的语种标识） */
export function computeLanguageDistribution(docRows: EntryRow[]): LangDistribution {
  const dist: LangDistribution = { zh: 0, en: 0, ja: 0, ko: 0, other: 0 }
  for (const row of docRows) {
    const lang = String(row['语种标识'] || '').toLowerCase()
    if (lang === 'zh' || lang.startsWith('zh')) dist.zh++
    else if (lang === 'en' || lang.startsWith('en')) dist.en++
    else if (lang === 'ja' || lang.startsWith('ja')) dist.ja++
    else if (lang === 'ko' || lang.startsWith('ko')) dist.ko++
    else dist.other++
  }
  return dist
}

/** 计算摘要生成趋势（基于摘要生成数据） */
export function computeSummaryTrend(summaryRows: EntryRow[]): SummaryTrendPoint[] {
  const dateMap = new Map<string, { count: number; scores: number[] }>()
  for (const row of summaryRows) {
    const date = String(row['生效版本'] || '').slice(0, 10)
    if (!date) continue
    const entry = dateMap.get(date) || { count: 0, scores: [] }
    entry.count++
    dateMap.set(date, entry)
  }
  return Array.from(dateMap.entries())
    .map(([date, entry]) => ({
      date,
      count: entry.count,
      qualityAvg: entry.scores.length
        ? entry.scores.reduce((a, b) => a + b, 0) / entry.scores.length
        : 0,
    }))
    .sort((a, b) => a.date.localeCompare(b.date))
}

/** 计算质量分布（基于质量核验数据） */
export function computeQualityDistribution(qualityRows: EntryRow[]): QualityDistribution {
  const dist: QualityDistribution = { excellent: 0, good: 0, fair: 0, poor: 0 }
  for (const row of qualityRows) {
    const result = String(row['核验结果'] || '')
    if (result.includes('优秀') || result.includes('excellent')) dist.excellent++
    else if (result.includes('良好') || result.includes('good')) dist.good++
    else if (result.includes('一般') || result.includes('fair')) dist.fair++
    else dist.poor++
  }
  return dist
}

/** 计算通过率（基于生效率统计） */
export function computePassRate(efficiencyRows: EntryRow[]): number {
  if (!efficiencyRows.length) return 0
  let totalRate = 0
  for (const row of efficiencyRows) {
    const rate = parseFloat(String(row['通过率'] || '0'))
    if (!isNaN(rate)) totalRate += rate
  }
  return totalRate / efficiencyRows.length
}

/** 计算摘要压缩比分布 */
export function computeCompressionRatio(summaryRows: EntryRow[]): { min: number; max: number; avg: number } {
  const lengths = summaryRows
    .map(row => String(row['摘要文本'] || '').length)
    .filter(len => len > 0)
  if (!lengths.length) return { min: 0, max: 0, avg: 0 }
  return {
    min: Math.min(...lengths),
    max: Math.max(...lengths),
    avg: Math.round(lengths.reduce((a, b) => a + b, 0) / lengths.length),
  }
}

/** 生成关键词词云数据（基于关键词提取记录） */
export function computeKeywordCloud(keywordRows: EntryRow[]): { word: string; weight: number }[] {
  const wordWeight = new Map<string, number>()
  for (const row of keywordRows) {
    const group = String(row['关键词组'] || '')
    const weightStr = String(row['权重排序'] || '1')
    const weight = parseFloat(weightStr) || 1
    for (const word of group.split(/[,;，；\s]+/)) {
      const w = word.trim()
      if (w) wordWeight.set(w, (wordWeight.get(w) || 0) + weight)
    }
  }
  return Array.from(wordWeight.entries())
    .map(([word, weight]) => ({ word, weight }))
    .sort((a, b) => b.weight - a.weight)
    .slice(0, 30)
}

/** 聚合运营概览数据 */
export function aggregateOverview(overview: OverviewResult): {
  totalRecords: number
  pendingCount: number
  abnormalCount: number
  completionRate: number
} {
  const cards = overview.cards || []
  const modules = overview.modules || []
  const totalRecords = cards.find(c => c.label === '记录总数')?.value || 0
  const pendingCount = cards.find(c => c.label === '待处理')?.value || 0
  const abnormalCount = cards.find(c => c.label === '异常量')?.value || 0
  const completedModules = modules.filter(m => !m.pending).length
  return {
    totalRecords: Number(totalRecords),
    pendingCount: Number(pendingCount),
    abnormalCount: Number(abnormalCount),
    completionRate: modules.length ? completedModules / modules.length : 0,
  }
}

/** 检查数据一致性（跨模块关联校验） */
export function validateCrossModuleConsistency(
  docRows: EntryRow[],
  summaryRows: EntryRow[],
  qualityRows: EntryRow[],
): { valid: boolean; issues: string[] } {
  const issues: string[] = []
  const docIds = new Set(docRows.map(r => r['登记编号']))
  // 检查摘要是否引用了不存在的文档
  for (const row of summaryRows) {
    const ref = row['原文编号']
    if (ref && !docIds.has(ref)) {
      issues.push(`摘要 ${row['登记编号']} 引用了不存在的文档 ${ref}`)
    }
  }
  // 检查核验是否指向了不存在的摘要
  const summaryIds = new Set(summaryRows.map(r => r['登记编号']))
  for (const row of qualityRows) {
    const ref = row['摘要编号']
    if (ref && !summaryIds.has(ref)) {
      issues.push(`核验 ${row['登记编号']} 引用了不存在的摘要 ${ref}`)
    }
  }
  return { valid: issues.length === 0, issues }
}