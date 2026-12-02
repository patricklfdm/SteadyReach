const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const template = fs.readFileSync(path.resolve(__dirname, '../ras_workflow/templates/app_sources.js'), 'utf8');

function el(tag, text) {
  return {tag, text, children: [], append(...items) { this.children.push(...items); }};
}
for (const lang of ['en', 'zh']) {
  const tr = (en, zh) => lang === 'en' ? en : zh;
  const context = vm.createContext({el, tr,
    details(parent, en, zh) {
      const box = el('details', tr(en, zh));
      parent.append(box);
      return box;
    },
    table(parent, headings, rows) { parent.append({headings, rows}); }
  });
  vm.runInContext(template, context);
  const panel = el('section');
  context.renderGaugeEvidence(panel, []);
  assert.equal(panel.children.length, 0);
  const source = {path: 'projects/example/sources/frequency original.json', sha256: 'frequency'};
  const crestFile = {path: 'projects/example/sources/crests.json', sha256: 'crests'};
  const frequency = {route: 'USGS_GageStats', status: 'MATCH_CANDIDATE', sources: [source],
    matches: [{source, station: '01234567', name: 'Example River', period: 100, method: 'WPK',
      distance_m: 0, value: 1200, citation: 'Example study'}]};
  const crests = {route: 'NOAA_NWPS_crests', status: 'SAVED_EVIDENCE', saved_at: '2020-01-01',
    failures: ['service unavailable'], stations: [{source: crestFile, lid: 'TEST', name: 'Example River',
      distance_m: 15, events: [{date: '2000-01-01', stage: 0, stage_unit: 'ft', flow: null, old_datum: true, qualifier: 'P'}]}]};
  context.renderGaugeEvidence(panel, [frequency, crests]);
  const box = panel.children[0];
  assert.equal(box.text, tr('Nearby flood records · 1 frequency estimate / 1 crest', '附近洪水资料 · 1 条频率估计／1 条历史洪峰'));
  const [stats, events] = box.children.filter(row => row.tag === 'details');
  assert.equal(stats.children[0].rows[0].join('|'), 'Q100|' + tr('Weighted', '加权') + '|1200|Example study');
  assert.equal(events.children[0].rows[0].join('|'), '2000-01-01|0 ft|—|' + tr('Yes','是') + '|P');
  assert.equal(stats.children[1].href, 'file/projects/example/sources/frequency%20original.json');
  assert.equal(events.children[1].href, 'file/projects/example/sources/crests.json');
  assert.ok(box.children.some(row => row.text === 'service unavailable'));
  assert.ok(box.children.some(row => row.text?.includes('2020-01-01')));
}
console.log('PASS bilingual public gauge history, methods, qualifiers and local source links');
