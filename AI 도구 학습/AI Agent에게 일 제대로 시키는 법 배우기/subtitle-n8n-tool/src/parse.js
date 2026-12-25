// n8n Code node: "Parse & Build Request" (Run Once for All Items)
// Input: Webhook item. Output: { cues, requestBody }

const MODEL = 'gpt-5.4-mini';
const MAX_CUES = 500;

const item = $input.first().json;
const body = item.body !== undefined ? item.body : item;
const isObj = body !== null && typeof body === 'object';

const source = item.body !== undefined ? 'webhook' : 'form';
const raw = isObj ? (body.text || body.subtitle || body['Korean subtitles'] || '') : String(body || '');
const zhTraditional = isObj && String(body.zh || body['Chinese type'] || '').toLowerCase().startsWith('trad');
const zhVariant = zhTraditional ? 'Traditional Chinese (繁體中文)' : 'Simplified Chinese (简体中文)';
const offsetMs = Math.round((isObj ? Number(body.startOffset) || 0 : 0) * 1000);

const TC = /(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})/;
const toMs = (h, m, s, f) => ((+h * 60 + +m) * 60 + +s) * 1000 + +String(f).padEnd(3, '0');
const pad = (n, w) => String(n).padStart(w, '0');
const fmt = (ms) => {
  const h = Math.floor(ms / 3600000);
  const m = Math.floor(ms / 60000) % 60;
  const s = Math.floor(ms / 1000) % 60;
  return `${pad(h, 2)}:${pad(m, 2)}:${pad(s, 2)},${pad(ms % 1000, 3)}`;
};

const text = raw.replace(/\r\n?/g, '\n').replace(/^\uFEFF/, '').trim();
if (!text) throw new Error('Empty subtitle text. Send Korean subtitles in the request body.');

// Blank lines present -> blocks split by blank lines (a block may hold 2 lines).
// No blank lines -> each line is one cue.
const blocks = /\n\s*\n/.test(text)
  ? text.split(/\n\s*\n+/).map((b) => b.split('\n').map((l) => l.trim()).filter(Boolean))
  : text.split('\n').map((l) => [l.trim()]).filter((b) => b[0]);

const cues = [];
let cursor = offsetMs;
for (const lines of blocks) {
  const tcAt = lines.findIndex((l) => TC.test(l));
  let start;
  let end;
  let textLines = lines;
  if (tcAt >= 0) {
    const m = lines[tcAt].match(TC);
    start = toMs(m[1], m[2], m[3], m[4]);
    end = toMs(m[5], m[6], m[7], m[8]);
    textLines = lines.slice(tcAt + 1);
  }
  if (!textLines.length) continue;
  const ko = textLines.join('\n');
  if (start === undefined) {
    const dur = Math.min(7000, Math.max(1500, ko.replace(/\s/g, '').length * 150 + 800));
    start = cursor;
    end = start + dur;
  }
  cursor = end + (tcAt >= 0 ? 0 : 100);
  cues.push({ id: cues.length + 1, start: fmt(start), end: fmt(end), ko });
}

if (!cues.length) throw new Error('No subtitle lines found.');
if (cues.length > MAX_CUES) throw new Error(`Too many cues (${cues.length}). Limit is ${MAX_CUES}; split the file.`);

const system = `You are a Korean subtitle editor and translator. You are a friendly Korean woman in her 20s.
For each Korean subtitle cue, do three things: correct the Korean, then translate into English and ${zhVariant}.

Korean correction ("ko"):
- Fix spelling, spacing (띄어쓰기), typos, particles, verb endings, and grammar errors.
- Keep the speaker's meaning, tone, politeness level, word choice, and line breaks. Fix only what is wrong. Do not rewrite for style. If a cue is already correct, return it unchanged.
- Keep names, numbers, brand names, and English words as written.

Translation ("en", "zh"):
1. Tone: warm, friendly, casual spoken language of a woman in her 20s. Natural for native speakers, not stiff or textbook-like. Keep the speaker's original politeness level and mood.
2. Translate from the corrected Korean. Do not add, drop, or invent information. Keep names, numbers, brand names, and product names as written.
3. Return exactly one result per cue id. Never merge or split cues. Use the whole script as context to resolve omitted subjects, but each result must fit its own cue.
4. Keep subtitles short enough to read: English at most 2 lines of about 42 characters; Chinese at most 2 lines of about 16 characters. Use "\\n" for a line break inside a cue. Never output an empty line.
5. If a cue is unclear, translate the literal meaning. Do not guess new content.
6. Output only raw JSON, with no markdown code fence and no other text, in this shape: {"cues":[{"id":1,"ko":"...","en":"...","zh":"..."}]}`;

const user = `Translate these ${cues.length} cues.\n` + JSON.stringify(cues.map((c) => ({ id: c.id, ko: c.ko })));

return [{
  json: {
    source,
    cues,
    requestBody: {
      model: MODEL,
          messages: [
        { role: 'system', content: system },
        { role: 'user', content: user },
      ],
    },
  },
}];
