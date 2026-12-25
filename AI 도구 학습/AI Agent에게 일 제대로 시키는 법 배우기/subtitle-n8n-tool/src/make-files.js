// n8n Code node: SRT text -> downloadable files (form workflow).
// Path A ("교정 있음") also gets corrections.txt; path B gets only the three SRT files.
const j = $input.first().json;
const mk = (text, name, mime) => this.helpers.prepareBinaryData(Buffer.from(text, 'utf8'), name, mime);

const binary = {
  ko: await mk(j.ko, 'subtitle.ko.srt', 'application/x-subrip'),
  en: await mk(j.en, 'subtitle.en.srt', 'application/x-subrip'),
  zh: await mk(j.zh, 'subtitle.zh.srt', 'application/x-subrip'),
};
if (j.correctedCount > 0) {
  binary.changes = await mk(`한국어 교정 ${j.correctedCount}건\n\n${j.changesText}\n`, 'corrections.txt', 'text/plain');
}

return [{ json: { correctedCount: j.correctedCount }, binary }];
