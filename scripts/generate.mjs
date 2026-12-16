// Generates animated contribution-square SVG cards. No dependencies.
// Run: node scripts/generate.mjs   (uses GITHUB_TOKEN if present for real stats)
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
const cfg = JSON.parse(readFileSync(new URL('../profile.config.json', import.meta.url)));
let photo = [];
try { photo = JSON.parse(readFileSync(new URL('../photo-grid.json', import.meta.url))); } catch {}
const G = ['#161b22', '#0e4429', '#006d32', '#26a641', '#39d353'];
const BG = '#0d1117', TX = '#e6edf3', MU = '#7d8590', W = 880;
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const style = `<style>
text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:${TX}}
.mu{fill:${MU}} .gr{fill:#39d353}
@keyframes build{0%{opacity:0;transform:scale(.2)}12%{opacity:1;transform:scale(1)}82%{opacity:1}92%,100%{opacity:0}}
@keyframes rise{0%{opacity:0;transform:translateY(8px)}12%{opacity:1;transform:translateY(0)}82%{opacity:1}92%,100%{opacity:0}}
.b{transform-box:fill-box;transform-origin:center;animation:build 9s ease-in-out infinite}
.r{animation:rise 9s ease-in-out infinite}
</style>`;
const svg = (h, body) => `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${h}" viewBox="0 0 ${W} ${h}">${style}<rect width="${W}" height="${h}" rx="12" fill="${BG}"/>${body}</svg>`;
const sq = (x, y, s, lvl, d) => `<rect class="b" style="animation-delay:${d}s" x="${x}" y="${y}" width="${s}" height="${s}" rx="2" fill="${G[lvl]}"/>`;
const title = (t, y = 34) => `<text x="28" y="${y}" font-size="15" font-weight="bold" class="gr">${esc(t)}</text>`;

// 5x7 pixel font
const F = {A:'01110 10001 10001 11111 10001 10001 10001',D:'11110 10001 10001 10001 10001 10001 11110',H:'10001 10001 10001 11111 10001 10001 10001',I:'01110 00100 00100 00100 00100 00100 01110',K:'10001 10010 10100 11000 10100 10010 10001',L:'10000 10000 10000 10000 10000 10000 11111',M:'10001 11011 10101 10101 10001 10001 10001',N:'10001 11001 10101 10011 10001 10001 10001',U:'10001 10001 10001 10001 10001 10001 01110',Z:'11111 00001 00010 00100 01000 10000 11111',' ':'00000 00000 00000 00000 00000 00000 00000'};
function pixelText(text, x, y, cell, delay0) {
  let out = '', cx = x;
  for (const ch of text.toUpperCase()) {
    const glyph = (F[ch] || F[' ']).split(' ');
    glyph.forEach((row, ry) => [...row].forEach((bit, rx) => {
      out += sq(cx + rx * (cell + 2), y + ry * (cell + 2), cell, bit === '1' ? 4 : 0, delay0 + (cx - x) / 900 + ry * 0.03);
    }));
    cx += 5 * (cell + 2) + 8;
    if (cx > W - 60) { cx = x; y += 7 * (cell + 2) + 16; }
  }
  return out;
}

// 1 Header
let header = '';
const cell = 7;
photo.forEach((row, y) => row.forEach((lvl, x) => { header += sq(28 + x * (cell + 1.6), 24 + y * (cell + 1.6), cell, lvl, (x + y) * 0.012); }));
header += pixelText('KAZI', 400, 40, 6, 0.4);
header += pixelText('AHAMMAD', 400, 108, 6, 0.7);
header += pixelText('ULLAH', 400, 176, 6, 1.0);
header += `<text class="r" style="animation-delay:1.4s" x="400" y="255" font-size="17">${esc(cfg.tagline)}</text>`;
header += `<text class="r mu" style="animation-delay:1.6s" x="400" y="285" font-size="14">Chattogram, Bangladesh · @${cfg.username}</text>`;

// 2 About (git log)
let about = title('$ git log --oneline about-me');
cfg.about.forEach((line, i) => {
  const y = 78 + i * 42;
  about += `<circle class="b" style="animation-delay:${0.3 + i * 0.35}s" cx="44" cy="${y - 5}" r="6" fill="#39d353"/>`;
  if (i < cfg.about.length - 1) about += `<line x1="44" y1="${y + 2}" x2="44" y2="${y + 36}" stroke="#006d32" stroke-width="3"/>`;
  about += `<text class="r" style="animation-delay:${0.3 + i * 0.35}s" x="70" y="${y}" font-size="16"><tspan class="gr">${(0xa1b2c3 + i * 0x111).toString(16).slice(0, 7)}</tspan>  ${esc(line)}</text>`;
});

// 3 Stack
let stack = title('Stack');
cfg.stack.forEach((s, i) => {
  const x = 28 + (i % 4) * 212, y = 56 + Math.floor(i / 4) * 74;
  stack += `<g class="r" style="animation-delay:${0.2 + i * 0.18}s"><rect x="${x}" y="${y}" width="196" height="58" rx="10" fill="#161b22" stroke="#006d32"/>${[0,1,2,3].map(k => sq(x + 14 + k * 14, y + 22, 11, 1 + ((i + k) % 4), 0.2 + i * 0.18 + k * 0.05)).join('')}<text x="${x + 78}" y="${y + 36}" font-size="16" font-weight="bold">${esc(s)}</text></g>`;
});

// 4 Stats towers
async function fetchStats() {
  const token = process.env.GITHUB_TOKEN;
  if (!token) return null;
  const q = `query{viewer{login repositories(first:100,ownerAffiliations:OWNER,isFork:false){totalCount nodes{stargazerCount languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}} pullRequests{totalCount} issues{totalCount} contributionsCollection{totalCommitContributions contributionCalendar{totalContributions weeks{contributionDays{contributionCount date}}}}}}`;
  const r = await fetch('https://api.github.com/graphql', { method: 'POST', headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }, body: JSON.stringify({ query: q }) });
  if (!r.ok) return null;
  const j = await r.json(); const v = j?.data?.viewer; if (!v) return null;
  const weeks = v.contributionsCollection.contributionCalendar.weeks;
  const days = weeks.flatMap(w => w.contributionDays);
  let streak = 0, best = 0;
  for (const d of days) { streak = d.contributionCount > 0 ? streak + 1 : 0; best = Math.max(best, streak); }
  const nodes = v.repositories.nodes || [];
  const stars = nodes.reduce((a, n) => a + (n.stargazerCount || 0), 0);
  const langBytes = new Map();
  for (const n of nodes) for (const e of n.languages?.edges || []) {
    const cur = langBytes.get(e.node.name) || { name: e.node.name, color: e.node.color || '#39d353', size: 0 };
    cur.size += e.size; langBytes.set(e.node.name, cur);
  }
  const langTotal = [...langBytes.values()].reduce((a, l) => a + l.size, 0);
  let languages = null;
  if (langTotal > 0) {
    languages = [...langBytes.values()].sort((a, b) => b.size - a.size).slice(0, 5)
      .map(l => ({ name: l.name, color: l.color, percent: Math.round(100 * l.size / langTotal) }));
    // Normalize to exactly 100 squares on the largest language.
    languages[0].percent += 100 - languages.reduce((a, l) => a + l.percent, 0);
  }
  return { commits: v.contributionsCollection.totalCommitContributions, prs: v.pullRequests.totalCount, issues: v.issues.totalCount, repos: v.repositories.totalCount, stars, languages, weeks, best, total: v.contributionsCollection.contributionCalendar.totalContributions };
}
const live = await fetchStats().catch(() => null);
const stats = live || cfg.stats;
let statsSvg = title(live ? 'Stats (live)' : 'Stats');
const items = [['Commits', stats.commits], ['PRs', stats.prs], ['Issues', stats.issues], ['Stars', stats.stars], ['Repos', stats.repos]];
const max = Math.max(...items.map(i => i[1]), 1);
items.forEach(([label, val], i) => {
  const x = 70 + i * 165, blocks = Math.max(1, Math.round(10 * Math.log10(val + 1) / Math.log10(max + 1)));
  for (let b = 0; b < blocks; b++) statsSvg += sq(x, 210 - b * 17, 14, 1 + (b % 4), 0.2 + i * 0.15 + b * 0.07);
  statsSvg += `<text class="r" style="animation-delay:${0.5 + i * 0.15}s" x="${x - 8}" y="52" font-size="22" font-weight="bold">${val}</text><text class="mu" x="${x - 8}" y="238" font-size="14">${label}</text>`;
});

// 5 Languages 100 squares (live from GitHub when a token is present)
const langData = live?.languages || cfg.languages;
let lang = title(live?.languages ? 'Languages (live) — 100 squares = 100%' : 'Languages — 100 squares = 100%');
const cells = [];
langData.forEach(l => { for (let i = 0; i < l.percent; i++) cells.push(l.color); });
while (cells.length < 100) cells.push(G[0]);
cells.slice(0, 100).forEach((c, i) => {
  const x = 28 + (i % 25) * 20, y = 56 + Math.floor(i / 25) * 20;
  lang += `<rect class="b" style="animation-delay:${i * 0.015}s" x="${x}" y="${y}" width="16" height="16" rx="3" fill="${c}"/>`;
});
langData.forEach((l, i) => { lang += `<text class="r" style="animation-delay:${0.8 + i * 0.15}s" x="${560}" y="${74 + i * 26}" font-size="15"><tspan fill="${l.color}">■</tspan> ${esc(l.name)} ${l.percent}%</text>`; });

// 6 Streak / contribution year
let streakSvg = title(live ? `Contributions — ${live.total} this year · longest streak ${live.best} days` : 'Contributions');
if (live?.weeks) {
  live.weeks.forEach((w, wi) => w.contributionDays.forEach((d, di) => {
    const lvl = d.contributionCount === 0 ? 0 : d.contributionCount < 3 ? 1 : d.contributionCount < 6 ? 2 : d.contributionCount < 10 ? 3 : 4;
    streakSvg += sq(28 + wi * 15.4, 56 + di * 15.4, 12, lvl, wi * 0.02);
  }));
} else {
  for (let wi = 0; wi < 53; wi++) for (let di = 0; di < 7; di++) streakSvg += sq(28 + wi * 15.4, 56 + di * 15.4, 12, (wi * 7 + di) % 11 === 0 ? 3 : (wi + di) % 5 === 0 ? 1 : 0, wi * 0.02);
  streakSvg += `<text class="mu" x="28" y="185" font-size="13">Sample data — real numbers load via GitHub Actions</text>`;
}

// 7 Projects
let proj = title('Projects');
cfg.projects.forEach((p, i) => {
  const x = 28 + (i % 2) * 420, y = 56 + Math.floor(i / 2) * 92;
  proj += `<g class="r" style="animation-delay:${0.2 + i * 0.2}s"><rect x="${x}" y="${y}" width="404" height="78" rx="10" fill="#161b22" stroke="#006d32"/><text x="${x + 18}" y="${y + 32}" font-size="17" font-weight="bold" class="gr">${esc(p.name)}</text><text x="${x + 18}" y="${y + 58}" font-size="14" class="mu">${esc(p.desc)}</text></g>`;
});

// 8 Links
let links = title('Links');
cfg.links.forEach((l, i) => {
  const x = 28 + i * 212;
  links += `<g class="r" style="animation-delay:${0.2 + i * 0.18}s"><rect x="${x}" y="56" width="196" height="52" rx="26" fill="#0e4429" stroke="#39d353"/><text x="${x + 98}" y="89" font-size="16" font-weight="bold" text-anchor="middle">${esc(l.label)}</text></g>`;
});

// 9 Footer
let footer = `<text x="28" y="44" font-size="16"><tspan class="gr">$</tspan> git push origin main</text>`;
for (let i = 0; i < 40; i++) footer += sq(28 + i * 20, 62, 16, 4, 0.3 + i * 0.06);
footer += `<text class="r gr" style="animation-delay:3s" x="28" y="112" font-size="15">Everything up-to-date</text>`;

mkdirSync(new URL('../assets/', import.meta.url), { recursive: true });
const cards = { header: svg(380, header), about: svg(260, about), stack: svg(220, stack), stats: svg(260, statsSvg), languages: svg(210, lang), streak: svg(200, streakSvg), projects: svg(260, proj), links: svg(140, links), footer: svg(140, footer) };
for (const [name, content] of Object.entries(cards)) writeFileSync(new URL(`../assets/${name}.svg`, import.meta.url), content);
console.log('generated', Object.keys(cards).join(', '), live ? '(live stats)' : '(config stats)');
