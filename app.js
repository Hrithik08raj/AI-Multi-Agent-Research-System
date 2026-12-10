const $ = s => document.querySelector(s);
const STEPS = [['search','Search agent','Finds sources'],['reader','Reader agent','Reads the best page'],['writer','Writer','Drafts the report'],['critic','Critic','Reviews and scores']];
const EXAMPLES = ['How do mRNA vaccines work?','Impact of quantum computing on cryptography','State of solid-state batteries'];
const state = {};
let es = null, running = false;

// Demo mode: opening index.html straight from disk (file://) or adding ?demo to the URL
const DEMO = location.protocol === 'file:' || new URLSearchParams(location.search).has('demo');
$('#demoBadge').hidden = !DEMO;

// Theme
const root = document.documentElement;
try { root.dataset.theme = localStorage.theme || (matchMedia('(prefers-color-scheme:dark)').matches ? 'dark' : 'light'); } catch {}
$('#themeBtn').onclick = () => {
  const t = root.dataset.theme === 'dark' ? 'light' : 'dark';
  root.dataset.theme = t;
  try { localStorage.theme = t; } catch {}
};

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const host = u => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return u; } };

EXAMPLES.forEach(t => {
  const b = el('button', 'chip', t); b.type = 'button';
  b.onclick = () => { $('#topic').value = t; $('#form').requestSubmit(); };
  $('#chips').append(b);
});

$('#form').onsubmit = e => { e.preventDefault(); run($('#topic').value.trim()); };

function buildSteps() {
  const ol = $('#steps'); ol.innerHTML = '';
  STEPS.forEach(([id, name, desc], i) => {
    const li = el('li', 'step'); li.id = 's-' + id; li.dataset.status = 'pending';
    const w = el('div'); w.append(el('b', '', name), el('small', '', desc));
    li.append(el('span', 'dot', String(i + 1)), w);
    ol.append(li);
  });
}
function setStep(id, status) {
  const li = $('#s-' + id); if (!li) return;
  li.dataset.status = status;
  if (status === 'done') li.querySelector('.dot').textContent = '✓';
}
function busy(on) { running = on; $('#go').disabled = on; $('#go').textContent = on ? 'Researching…' : 'Research'; }

function run(topic) {
  if (!topic) return;
  if (topic.length < 3) {
    fail('Please enter at least 3 characters to research.');
    return;
  }
  es && es.close();
  Object.keys(state).forEach(k => delete state[k]);
  state.topic = topic;
  $('#error').hidden = true; $('#results').hidden = true; $('#pipeline').hidden = false;
  buildSteps(); busy(true);
  $('#pipeline').scrollIntoView({ behavior: 'smooth', block: 'center' });
  if (DEMO) return demo(topic);
  es = new EventSource('/api/research?topic=' + encodeURIComponent(topic));
  es.onmessage = e => {
    try { handle(JSON.parse(e.data)); }
    catch { fail('Received an invalid response from the server.'); }
  };
  es.onerror = () => { es.close(); if (running) fail('Lost connection to the server. Check that it is running (uvicorn server:app) and try again.'); };
}

function handle(ev) {
  if (ev.type === 'step') setStep(ev.step, 'active');
  else if (ev.type === 'result') { state[ev.step] = ev.content; setStep(ev.step, 'done'); }
  else if (ev.type === 'error') fail(ev.message);
  else if (ev.type === 'done') { es && es.close(); busy(false); render(); }
}
function fail(msg) {
  es && es.close(); busy(false);
  document.querySelectorAll('.step[data-status="active"]').forEach(li => {
    li.dataset.status = 'error';
    const dot = li.querySelector('.dot');
    if (dot) dot.textContent = '!';
  });
  const e = $('#error'); e.textContent = msg || 'Something went wrong. Try again.'; e.hidden = false;
}

function parseCritic(raw) {
  const t = raw.replace(/\*+/g, '').replace(/^#+\s*/gm, '');
  const grab = (a, b) => { const m = t.match(new RegExp(a + '\\s*:?\\s*([\\s\\S]*?)' + (b ? '(?=' + b + ')' : '$'), 'i')); return m ? m[1].trim() : ''; };
  const list = s => s.split('\n').map(x => x.replace(/^\s*(?:[-•*]|\d+\.)\s*/, '').trim()).filter(Boolean);
  return { score: (t.match(/Score:\s*([\d.]+)/i) || [])[1], good: list(grab('Strengths', 'Areas to Improve')), bad: list(grab('Areas to Improve', 'One[- ]line verdict')), verdict: grab('One[- ]line verdict') };
}
function renderCritic(c) {
  const box = $('#critic'); box.innerHTML = '';
  const s = parseFloat(c.score), ok = !isNaN(s);
  const ring = el('div', 'ring'); ring.style.setProperty('--p', ok ? s * 10 : 0); ring.append(el('span', '', ok ? String(s) : '–'));
  const head = el('div', 'critic-h'), w = el('div');
  w.append(el('h3', '', 'Critic’s review'), el('p', 'verdict', c.verdict));
  head.append(ring, w); box.append(head);
  [['What works', c.good, 'good'], ['To improve', c.bad, 'bad']].forEach(([title, items, k]) => {
    if (!items.length) return;
    box.append(el('h4', k, title));
    const ul = el('ul', 'pts'); items.forEach(i => ul.append(el('li', '', i))); box.append(ul);
  });
  if (!c.good.length && !c.bad.length) box.append(el('p', 'verdict', state.critic || ''));
}

function render() {
  const reportEl = $('#report');
  const md = state.writer || '';
  if (typeof marked !== 'undefined' && typeof DOMPurify !== 'undefined') {
    reportEl.innerHTML = DOMPurify.sanitize(marked.parse(md));
  } else {
    reportEl.textContent = '';
    reportEl.append(el('pre', '', md));
  }
  reportEl.querySelectorAll('a').forEach(a => { a.target = '_blank'; a.rel = 'noopener noreferrer'; });
  renderCritic(parseCritic(state.critic || ''));
  const urls = ((state.writer || '') + ' ' + (state.reader || '') + ' ' + (state.search || '')).match(/https?:\/\/(?:[^\s()\]>"']|\([^\s()\]>"']*\))+/g) || [];
  const ul = $('#sources'); ul.innerHTML = '';
  const uniqueUrls = [...new Set(urls.map(u => u.replace(/[.,;:!?]+$/, '')))].slice(0, 12);
  if (uniqueUrls.length) {
    uniqueUrls.forEach(u => {
      const a = el('a', '', host(u)); a.href = u; a.title = u; a.target = '_blank'; a.rel = 'noopener noreferrer';
      const li = el('li'); li.append(a); ul.append(li);
    });
  } else {
    ul.append(el('li', 'verdict', 'No external URLs extracted.'));
  }
  $('#raw').textContent = 'SEARCH RESULTS\n' + (state.search || '') + '\n\nSCRAPED CONTENT\n' + (state.reader || '');
  $('#results').hidden = false;
  $('#results').scrollIntoView({ behavior: 'smooth' });
}

$('#copyBtn').onclick = async e => {
  try { await navigator.clipboard.writeText(state.writer || ''); e.target.textContent = 'Copied'; setTimeout(() => e.target.textContent = 'Copy', 1500); } catch {}
};
$('#dlBtn').onclick = () => {
  const url = URL.createObjectURL(new Blob([state.writer || ''], { type: 'text/markdown' }));
  const a = el('a'); a.href = url;
  const slug = (state.topic || 'report').slice(0, 40).replace(/\W+/g, '-').replace(/^-|-$/g, '') || 'report';
  a.download = slug + '.md'; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

if (!DEMO) {
  fetch('/api/health').then(r => r.ok ? r.json() : null).then(h => {
    if (h && (!h.keys_configured?.google || !h.keys_configured?.tavily)) {
      const missing = [!h.keys_configured?.google && 'GOOGLE_API_KEY', !h.keys_configured?.tavily && 'TAVILY_API_KEY'].filter(Boolean).join(', ');
      fail(`Server is running, but ${missing} is missing from .env.`);
    }
  }).catch(() => {});
}

// Fake pipeline so you can preview the UI without a backend
async function demo(topic) {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const D = {
    search: 'Title : NIST post-quantum cryptography\nURL : https://www.nist.gov/pqc\nsnippet : NIST has standardized the first post-quantum algorithms.\n----\nTitle : Post-quantum cryptography\nURL : https://en.wikipedia.org/wiki/Post-quantum_cryptography\nsnippet : Cryptography believed to be secure against quantum computers.',
    reader: 'Excerpt scraped from the most relevant page appears here.',
    writer: `# ${topic}\n\n## Introduction\nThis is a sample report so you can see how the interface looks. Your real report from the writer agent replaces this text.\n\n## Key Findings\n1. **Standards are arriving.** New algorithms are being standardized.\n2. **Migration takes years.** Organizations need an inventory of their cryptography.\n3. **Harvest now, decrypt later** is a real concern for long-lived secrets.\n\n## Conclusion\nStart planning early.\n\n## Sources\n- https://www.nist.gov/pqc\n- https://en.wikipedia.org/wiki/Post-quantum_cryptography`,
    critic: 'Score: 8/10\n\nStrengths:\n- Clear structure\n- Claims are tied to sources\n\nAreas to Improve:\n- Add more recent statistics\n\nOne line verdict:\nSolid and readable, but it needs fresher data.'
  };
  for (const [id] of STEPS) { handle({ type: 'step', step: id }); await wait(1300); handle({ type: 'result', step: id, content: D[id] }); }
  handle({ type: 'done' });
}
