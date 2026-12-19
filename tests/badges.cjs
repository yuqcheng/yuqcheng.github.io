// Exercise the badge logic in the external page script with offline fixtures only.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const script = fs.readFileSync(path.join(__dirname, '../assets/main.js'), 'utf8');
const start = script.indexOf('(() => {', script.indexOf('// The scheduled build'));
assert.notEqual(start, -1, 'Could not locate the badge renderer');
const code = script.slice(start);
const ids = ['paper-a', 'paper-b'];
const cluster = '9876543210123456789';

function check(records) {
  const badges = new Map();
  const document = {
    getElementById(id) {
      if (id === 'scholar-data') return {textContent:JSON.stringify(records)};
      if (id === 'scholar-badge') return {content: {firstElementChild: {cloneNode(deep) {
        assert.ok(deep);
        return {label:{}, querySelector(q){ assert.equal(q,'.count'); return this.label; },
          setAttribute(k,v){this[k]=v;}};
      }}}};
      if (!ids.includes(id)) return null;
      return {
        matches(q) {return q === '#papers article';},
        querySelector(q) {
          if (q === 'h3 a') return {textContent:'Title & ' + id};
          assert.equal(q,'.links');
          return {append(space,badge) {assert(!badges.has(id)); badges.set(id,badge);}};
        }
      };
    }
  };
  vm.runInNewContext(code, {document});
  const visible = ids.filter(id=> Number.isSafeInteger(records[id]?.count) && records[id].count>30);
  assert.deepEqual([...badges.keys()],visible);
  for (const [id,badge] of badges) {
    const url = new URL(badge.href);
    assert.equal(url.hostname, 'scholar.google.com');
    assert.equal(url.protocol, 'https:');
    if(records[id].cluster === cluster) assert.equal(url.searchParams.get('cites'),cluster);
    else assert.equal(url.searchParams.get('q'), '"Title & ' + id + '"');
    assert.equal(badge.label.textContent,records[id].count.toLocaleString('en-US'));
    assert(badge['aria-label'].includes(records[id].updated));
  }
}
check({});
for (const count of [undefined, null, 0, 29, 30, 31, 1001, -1, 31.2, '50']) {
  check(Object.fromEntries(ids.map((id,i)=>[id,{count,cluster:i%2 ? cluster : null,updated:'2026-01-02'}])));
}
console.log('Badge threshold, formatting and Google Scholar links verified.');
