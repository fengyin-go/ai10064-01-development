import { $, api, list, action, notify } from './client.js';
async function refresh() {
  const docs = await api('/api/doc-summary/store');
  list(docs, (el, row) => {
    const text = document.createElement('p');
    text.textContent = `${row.id} · ${row.title} (${row.lang})`;
    el.append(text);
  }, '尚未登记原稿。');
}
action($('form'), 'submit', async () => {
  const doc_id = $('code').value.trim();
  $('result').hidden = true;
  await api('/api/doc-summary/store', {doc_id, title: $('title').value, content: $('message').value});
  const proof = await api('/api/editor/drafts', {doc_id, method: $('method').value});
  const check = await api(`/api/editor/drafts/${proof.id}/inspect`, {});
  $('summary').textContent = proof.summary;
  $('quality').textContent = `稿号 ${proof.id} · ${check.grade} · 综合评分 ${check.overall_score}`;
  $('result').hidden = false;
  notify('摘要已保存并完成机检');
  await refresh();
});
refresh().catch(e => notify(e.message, true));
