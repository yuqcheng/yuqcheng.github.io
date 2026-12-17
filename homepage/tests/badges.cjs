// Exercise the actual inline script with offline fixtures only.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync('index.html', 'utf8');
const script = html.split('// The scheduled build')[1].split('</script>')[0];
const code = script.slice(script.indexOf('(() => {'));
const ids = Array.from(html.matchAll(/<article id="([^"]+)"/g), m => m[1]);
const cluster = '9876543210123456789';
assert.ok(ids.length > 0);

function check(records) {
  const badges = new Map();
  const document = {
    getElementById(id) {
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
  const live = code.replace(/\/\* scholar:start \*\/[\s\S]*?\/\* scholar:end \*\//, JSON.stringify(records));
  vm.runInNewContext(live, {document});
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
