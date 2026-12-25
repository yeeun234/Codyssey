// n8n Code node: "Validate & Build SRT" (Run Once for All Items)
// Korean SRT uses the LLM's grammar/spelling-corrected text; falls back to the original if empty.

const { cues, source } = $('Parse & Build Request').first().json;
const content = $input.first().json.choices?.[0]?.message?.content;

// The Codyssey proxy has no JSON mode, so strip code fences / extra text around the JSON.
const rawText = String(content || '').replace(/^\s*```(?:json)?\s*/i, '').replace(/\s*```\s*$/, '');
const first = rawText.search(/[\[{]/);
const last = Math.max(rawText.lastIndexOf('}'), rawText.lastIndexOf(']'));
let data;
try {
  data = JSON.parse(first >= 0 && last > first ? rawText.slice(first, last + 1) : rawText);
} catch (e) {
  throw new Error('LLM did not return JSON: ' + String(content).slice(0, 200));
}
const list = Array.isArray(data) ? data : data.cues;
if (!Array.isArray(list)) throw new Error('LLM JSON has no "cues" array.');

const byId = new Map(list.map((x) => [Number(x.id), x]));
const clean = (s) => String(s || '').replace(/\r/g, '').split('\n').map((l) => l.trim()).filter(Boolean).join('\n');

const missing = [];
const rows = cues.map((c) => {
  const t = byId.get(c.id);
  const ko = clean(t && t.ko) || c.ko;
  const en = clean(t && t.en);
  const zh = clean(t && t.zh);
  if (!en || !zh) missing.push(c.id);
  return { ...c, ko, en, zh };
});
if (missing.length) {
  throw new Error(`Translation missing for cue id(s): ${missing.join(', ')}. Run again.`);
}

// Lines the AI changed in Korean. The "교정 있음?" IF node branches on correctedCount.
const changes = rows
  .filter((r) => r.ko !== cues[r.id - 1].ko)
  .map((r) => `${r.id}. ${cues[r.id - 1].ko.replace(/\n/g, ' / ')}  →  ${r.ko.replace(/\n/g, ' / ')}`);

const toSrt = (key) => rows.map((r) => `${r.id}\n${r.start} --> ${r.end}\n${r[key]}\n`).join('\n');

return [{
  json: {
    source,
    cueCount: rows.length,
    correctedCount: changes.length,
    changesText: changes.join('\n'),
    ko: toSrt('ko'),
    en: toSrt('en'),
    zh: toSrt('zh'),
  },
}];
