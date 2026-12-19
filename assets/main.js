(() => {
  const list = document.querySelector('#papers');
  const papers = Array.from(list.querySelectorAll('article'));
  const topics = Array.from(document.querySelectorAll('.topic'));
  const menu = document.querySelector('.views');
  const toggles = Array.from(menu.querySelectorAll('button'));
  const navigation = Array.from(document.querySelectorAll('nav a'));
  const byID = id => document.getElementById(id);
  const hashID = () => location.hash.slice(1);
  const lookup = id => papers.find(p => p.id === id);
  const header = document.querySelector('header');

  function markSection() {
    const anchor = header.offsetHeight + 30;
    let current = 'about';
    for (const link of navigation) {
      const section = byID(link.hash.slice(1));
      if (section.getBoundingClientRect().top <= anchor) current = section.id;
    }
    if (Math.ceil(window.scrollY + window.innerHeight) >= document.documentElement.scrollHeight - 2) {
      const hash = hashID();
      const section = navigation.find(a => a.hash === location.hash);
      if (section && byID(hash).getBoundingClientRect().top >= anchor - 22) current = hash;
      else if (lookup(hash) && byID(hash) && byID(hash).getBoundingClientRect().top >= header.offsetHeight) current = 'publications';
      else if (window.scrollY > 2) current = navigation[navigation.length - 1].hash.slice(1);
    }
    for (const a of navigation) {
      if (a.hash === '#' + current) a.setAttribute('aria-current','location');
      else a.removeAttribute('aria-current');
    }
  }

  function changeView(view) {
    const nodes = [];
    if (view === 'topic') {
      for (const group of topics) {
        const subset = papers.filter(p => p.dataset.area === group.dataset.area);
        if (!subset.length) continue;
        const label = document.createElement('h3');
        label.textContent = group.querySelector('h3').textContent;
        nodes.push(label, ...subset);
      }
      nodes.push(...papers.filter(p => !nodes.includes(p)));
    } else {
      nodes.push(...papers);
    }
    list.replaceChildren(...nodes);
    for (const btn of toggles) btn.setAttribute('aria-pressed', String(btn.dataset.view === view));
    const equal = document.querySelector('.equal');
    if (equal) equal.hidden = !papers.some(p => p.hasAttribute('data-equal'));
    byID('results').textContent = papers.length + (view === 'topic' ? ' papers grouped by research topic.' : ' papers displayed.');
    markSection();
  }

  for (const button of toggles) {
    button.addEventListener('click', () => {
      const before = byID('publications').getBoundingClientRect().top;
      changeView(button.dataset.view);
      if (before < header.offsetHeight) byID('publications').scrollIntoView({block:'start'});
    });
  }
  for (const link of document.querySelectorAll('a[href^="#"]')) {
    link.addEventListener('click', e => {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const id = link.hash.slice(1);
      if (link.hash === location.hash) {
        e.preventDefault();
        byID(id).scrollIntoView({block:'start'});
        markSection();
      }
    });
  }
  window.addEventListener('hashchange', () => {
    const id = hashID();
    if (lookup(id)) {
      byID(id).scrollIntoView({block:'start'});
    }
    markSection();
  });
  menu.hidden = false;
  window.addEventListener('scroll',markSection,{passive:true});
  window.addEventListener('resize',markSection);
  window.addEventListener('load',markSection);
  markSection();
})();

// The scheduled build writes citation counts into the page as JSON.
(() => {
  const scholarRecords = JSON.parse(document.getElementById('scholar-data').textContent);
  const template = document.getElementById('scholar-badge');
  for (const [id, record] of Object.entries(scholarRecords)) {
    const count = record?.count;
    if (!Number.isSafeInteger(count) || count <= 30) continue;
    const paper = document.getElementById(id);
    if (!paper?.matches('#papers article')) continue;
    const title = paper.querySelector('h3 a').textContent;
    const badge = template.content.firstElementChild.cloneNode(true);
    badge.querySelector('.count').textContent = count.toLocaleString('en-US');
    const cluster = record.cluster;
    const hasCitedBy = typeof cluster === 'string' && /^[0-9]{1,24}$/.test(cluster);
    badge.href = 'https://scholar.google.com/scholar?' + (hasCitedBy
      ? 'hl=en&cites=' + cluster
      : 'q=' + encodeURIComponent('"' + title + '"'));
    badge.title = 'Google Scholar · ' + count.toLocaleString('en-US') + ' citations as of ' + record.updated;
    badge.setAttribute('aria-label', badge.title + ' for ' + title);
    paper.querySelector('.links').append(' ', badge);
  }
})();
