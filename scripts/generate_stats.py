#!/usr/bin/env python3
"""Build assets/stats.svg and README.md from ALL your GitHub repositories, private ones included.
Needs the GitHub CLI, logged in (gh auth login). Only counts are written out, never repository names.
In GitHub Actions it also refuses to write public-only numbers and never prints private names."""
import argparse, collections, datetime, json, math, os, re, subprocess, sys

USER = "POuria25"
SEC, NET, VPN, AI, FLOW, SYS, GAME, APP, LEARN, OTHER = ("Cybersecurity", "Networking", "VPN & proxies", "AI & agents",
    "Automation", "Systems & algorithms", "Games", "Apps & web", "Learning", "Other")

# Fix a wrong topic of a PUBLIC repo here. For a private one, add a topic tag on GitHub
# (cybersecurity, networking, vpn, ai, automation, game, algorithm, app): never write its name here.
TOPIC = {}
def _known(topic, names): TOPIC.update({n: topic for n in names.split()})
_known(SEC, "Solidity-Vulnerability-Cheatsheet Cybersecurity-Projects Cybersecurity-Mastery-Roadmap PayloadsAllTheThings HeroMap")
_known(NET, "Socket-Programming-DNS-Tunneling---Server-Side Socket-Programming-DNS-Tunneling---Client-Side Wordle-platform-Server-and-client-side Network-Engineering-Pouria-Katouzian-s-Exam-Trainer Ngnix- Microservice-Social-Media-")
_known(AI, "phone-llm-server Artificial-Intelligence-Pacman-Bayes-filter Introduction-to-Artificial-Intelligence-Part-1")
_known(FLOW, "n8n_job_apply_automation Translator")
_known(GAME, "worms Raycasting Tower-Defense-game-INFO0027- B52-Bomber Porsche-Chasing Cosmic-Navigator")
_known(SYS, "OS-Project-1 OS-Project-2 Beta---Assembly---Revision---Code Sparse-Matrix Sparse-Matrix- Image-Manipulation-and-Processing-Tool-Part1 SDA-Project-2-Binary-Tree-Search INFO0027-Smart-Keyboard INFO0947-Projet-1---Multiplicite INFO0947-Projet-3-R-cursivit-et-limination-de-la-R-cursivit- Objet-Oriented-Programming-Projects-Project-1---Markov-Model Sudoku-Create-solve-and-uniqueness-of-solution-")
_known(APP, "JavaScript-Calculator Calculator Employee-Records-Manager PostgreSQL SEO_Zero_to_Hero TradingView_indicator About")
_known(LEARN, "build-your-own-x project-based-learning")

RULES = [(SEC, r"secur|cyber|\bctf\b|pentest|exploit|vuln|forensic|malware|solidity|audit|\bxss\b|csrf|overflow|payload|\bsoc\b|\bids\b"),
    (VPN, r"vpn|proxy|wireguard|\btor\b|relay|bypass|censor"), (AI, r"\bai\b|llm|agent|\brag\b|machine learning|\bml\b|neural|deep learning|ollama"),
    (FLOW, r"n8n|workflow|automat|\bbot\b|pipeline|scrap"), (NET, r"network|socket|\bdns\b|\btcp\b|\budp\b|\bhttp\b|server|backend|microservice|gns3|\bbgp\b"),
    (GAME, r"game|chess"), (SYS, r"kernel|\bos\b|compiler|assembly|matrix|algorithm|data structure|\btree\b"), (APP, r"\bapp\b|web|site|android|flutter|language")]

NOTES = {"PostgreSQL", "Ngnix-", "SEO_Zero_to_Hero", "TradingView_indicator", "Solidity-Vulnerability-Cheatsheet",
         "Network-Engineering-Pouria-Katouzian-s-Exam-Trainer", "About", USER}   # not counted as code projects
LANG = {"OS-Project-2": "C"}                                                    # code is inside an archive

LANG_COLOR = {"Python": "#007AFF", "C": "#00A6A6", "C++": "#FF3B30", "Java": "#FF9500", "JavaScript": "#FFCC00", "COBOL": "#34C759",
    "Go": "#32ADE6", "Assembly": "#8E8E93", "TypeScript": "#0A5BD3", "HTML": "#A2845E", "Dart": "#0F766E", "Rust": "#8B4513", "Shell": "#30D158", "Solidity": "#636366"}
TOPIC_STYLE = {SEC: ("#FF3B30", '<path d="M22 9l11 4v8c0 7-5 12-11 14-6-2-11-7-11-14v-8z"/>'),
    NET: ("#007AFF", '<path d="M22 13L12 31M22 13l10 18M12 31h20" fill="none"/><circle cx="22" cy="13" r="4.5"/><circle cx="12" cy="31" r="4.5"/><circle cx="32" cy="31" r="4.5"/>'),
    VPN: ("#34C759", '<rect x="12" y="20" width="20" height="15" rx="3"/><path d="M16 20v-4a6 6 0 0112 0v4" fill="none"/>'),
    AI: ("#1D1D1F", '<path d="M22 8c2 9 5 12 14 14-9 2-12 5-14 14-2-9-5-12-14-14 9-2 12-5 14-14z"/>'),
    FLOW: ("#FF9500", '<path d="M12 20a10 10 0 0118-4m2 8a10 10 0 01-18 4" fill="none"/><path d="M31 9v8h-8M13 35v-8h8" fill="none"/>'),
    SYS: ("#636366", '<rect x="13" y="13" width="18" height="18" rx="3"/><path d="M18 13V8M26 13V8M18 36v-5M26 36v-5M13 18H8M13 26H8M36 18h-5M36 26h-5" fill="none"/>'),
    GAME: ("#00C7BE", '<path d="M16 15h12c9 0 11 18 5 18-4 0-4-5-7-5h-8c-3 0-3 5-7 5-6 0-4-18 5-18z"/>'),
    APP: ("#32ADE6", '<rect x="10" y="10" width="10" height="10" rx="3"/><rect x="24" y="10" width="10" height="10" rx="3"/><rect x="10" y="24" width="10" height="10" rx="3"/><rect x="24" y="24" width="10" height="10" rx="3"/>'),
    LEARN: ("#A2845E", '<path d="M9 12c5-2 9-1 13 2 4-3 8-4 13-2v21c-5-2-9-1-13 2-4-3-8-4-13-2z"/>'),
    OTHER: ("#8E8E93", '<circle cx="12" cy="22" r="3.5"/><circle cx="22" cy="22" r="3.5"/><circle cx="32" cy="22" r="3.5"/>')}

def topic_of(r):
    if r["name"] in TOPIC: return TOPIC[r["name"]]
    tags = " ".join(t["name"] for t in (r.get("repositoryTopics") or []))
    for part in (tags, f'{r["name"]} {r.get("description") or ""}'):   # your topic tags win
        text = re.sub(r"[-_]+", " ", part).lower()
        found = next((t for t, rx in RULES if re.search(rx, text)), None)
        if found: return found
    return OTHER

def load(path):
    if path:
        with open(path, encoding="utf-8-sig") as f: return json.load(f)
    # REST list of the token owner's repositories; a fine-grained token only needs Metadata: read
    done = subprocess.run(["gh", "api", "--paginate", "user/repos?affiliation=owner&per_page=100"], capture_output=True, text=True, encoding="utf-8")
    if done.returncode: sys.exit(f"gh failed, nothing written: {done.stderr.strip()}")
    out, pos, found = done.stdout.strip(), 0, []
    while pos < len(out):   # one JSON array per page
        page, pos = json.JSONDecoder().raw_decode(out, pos)
        found += page
        while pos < len(out) and out[pos].isspace(): pos += 1
    return [{"name": r["name"], "isPrivate": r["private"], "isFork": r["fork"], "description": r["description"],
             "primaryLanguage": {"name": r["language"]} if r["language"] else None,
             "repositoryTopics": [{"name": n} for n in r.get("topics") or []]}
            for r in found if r["owner"]["login"].lower() == USER.lower()]

NAME = "Pouria Katouzian"
SHORT = {SEC: "Security", NET: "Network", VPN: "VPN", AI: "AI", FLOW: "Automation", SYS: "Systems", GAME: "Games", APP: "Apps", LEARN: "Learning", OTHER: "Other"}
MONO = 'SFMono-Regular,Menlo,Consolas,"Cascadia Mono","DejaVu Sans Mono",monospace'

def terminal(a, css):
    """Black banner that types whoami and prints the name, then repeats."""
    cycle, cw, x0 = 10.0, 12.0, 52
    def show(cls, start, end=cycle):
        s, e = 100 * start / cycle, 100 * end / cycle
        off = f"{e:.2f}%,100%{{opacity:0}}" if end < cycle else "100%{opacity:1}"
        css.append(f"@keyframes {cls}{{0%,{s:.2f}%{{opacity:0}}{s+.01:.2f}%,{e-.01:.2f}%{{opacity:1}}{off}}}.{cls}{{animation:{cls} {cycle}s linear infinite}}")
    def line(x, y, text, color, cls="", extra=""):
        a(f'<text class="mono {cls}" x="{x}" y="{y}" textLength="{len(text)*cw:.0f}" lengthAdjust="spacingAndGlyphs" style="fill:{color}" {extra}>{text}</text>')
    a('<rect x="24" y="30" width="752" height="140" rx="18" fill="#000" fill-opacity=".16" filter="url(#sh)"/>')
    a('<rect x="24" y="24" width="752" height="140" rx="18" fill="#050505"/>')
    for i, c in enumerate(("#FF5F57", "#FEBC2E", "#28C840")): a(f'<circle cx="{48+i*20}" cy="44" r="6" fill="{c}"/>')
    prompt, cmd = "pouria@github:~$ ", "whoami"
    line(x0, 82, prompt.strip(), "#1FAF4A")
    cx = x0 + len(prompt) * cw
    for i, ch in enumerate(cmd):
        show(f"k{i}", .8 + i * .22)
        line(cx + i * cw, 82, ch, "#39FF6A", f"k{i}")
    # first cursor follows the typing, then disappears
    steps = "".join(f"{100*(.8+i*.22)/cycle:.2f}%{{transform:translateX({(i+1)*cw:.0f}px)}}" for i in range(len(cmd)))
    css.append(f"@keyframes move{{0%{{transform:translateX(0);opacity:1}}{steps}25%{{transform:translateX({len(cmd)*cw:.0f}px);opacity:1}}25.01%,100%{{transform:translateX({len(cmd)*cw:.0f}px);opacity:0}}}}.c1{{opacity:0;animation:move {cycle}s step-end infinite}}")
    a(f'<rect class="c1" x="{cx}" y="65" width="11" height="21" fill="#39FF6A"/>')
    show("out", 2.7); line(x0, 113, NAME, "#B6FFC9", "out", 'font-weight="700"')
    show("next", 2.9); a('<g class="next">'); line(x0, 144, prompt.strip(), "#1FAF4A"); a(f'<rect class="blink" x="{cx}" y="127" width="11" height="21" fill="#39FF6A"/></g>')

def build(repos):
    total = len(repos); private = sum(r["isPrivate"] for r in repos); public = total - private; forks = sum(r["isFork"] for r in repos)
    langs = collections.Counter()
    for r in repos:
        if r["isFork"] or r["name"] in NOTES: continue
        name = LANG.get(r["name"]) or (r.get("primaryLanguage") or {}).get("name")
        if name: langs[name] += 1
    langs = langs.most_common(); code = sum(n for _, n in langs)
    rings = langs if len(langs) <= 8 else langs[:7] + [("Other", sum(n for _, n in langs[7:]))]
    count = collections.Counter(topic_of(r) for r in repos); forked = collections.Counter(topic_of(r) for r in repos if r["isFork"])
    topics = [(t, count[t], forked[t]) for t in TOPIC_STYLE if count[t]]
    today = datetime.date.today().strftime("%d %B %Y").lstrip("0")

    W = 800; trows = math.ceil(len(topics) / 3); H = 1288 + trows * 136 + 20
    css = ['text{font-family:-apple-system,"SF Pro Display",Inter,"Segoe UI",Roboto,sans-serif;fill:#1D1D1F}.g{fill:#6E6E73}.b{font-weight:700}.s{font-weight:600}',
           f'.mono{{font-family:{MONO};font-size:20px}}.blink{{animation:blink 1.1s step-end infinite}}@keyframes blink{{50%{{opacity:0}}}}',
           '.ring{animation:draw 1.3s cubic-bezier(.2,.8,.2,1) both}@keyframes draw{from{stroke-dasharray:0 2000}}',
           '.col{transform-box:fill-box;transform-origin:center bottom;animation:rise 1.1s cubic-bezier(.2,.8,.2,1) both}@keyframes rise{from{transform:scaleY(.02)}}']
    s = []; a = s.append
    # white page with very faint colour behind the glass
    blobs = [(120, 300, 150, "#007AFF"), (700, 470, 130, "#5AC8FA"), (230, 720, 150, "#34C759"), (690, 1010, 160, "#007AFF"), (110, 1200, 150, "#FF9500"), (660, 1480, 170, "#5AC8FA")]
    a(f'<rect width="{W}" height="{H}" fill="#fff"/><g id="glow" filter="url(#wash)">' + "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" fill-opacity=".17"/>' for x, y, r, c in blobs) + '</g>')
    ids = iter(range(100))
    def card(x, y, w, h, r=28):
        i = next(ids)
        a(f'<rect x="{x+6}" y="{y+12}" width="{w-12}" height="{h-6}" rx="{r}" fill="#1B2A4A" fill-opacity=".11" filter="url(#sh)"/>')
        a(f'<clipPath id="c{i}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath><g clip-path="url(#c{i})"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff"/><use href="#glow"/></g>')
        a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="url(#glass)"/>')
        a(f'<rect x="{x+.75}" y="{y+.75}" width="{w-1.5}" height="{h-1.5}" rx="{r-.75}" fill="none" stroke="url(#rim)" stroke-width="1.5"/>')
        a(f'<rect x="{x+2.5}" y="{y+2.5}" width="{w-5}" height="{h-5}" rx="{r-2.5}" fill="none" stroke="url(#shine)" stroke-width="2.5"/>')

    terminal(a, css)
    a(f'<text x="32" y="214" font-size="38" class="b">GitHub</text><text x="32" y="242" font-size="18" class="g">Publish, read and learn</text><text x="768" y="242" font-size="15" class="g" text-anchor="end">{today}</text>')
    card(24, 262, 752, 134)
    a(f'<text x="56" y="342" font-size="64" class="b">{total}</text><text x="58" y="372" font-size="17" class="g">repositories</text>')
    bx, bw = 270, 470; pw = bw * private / total if total else 0
    a(f'<clipPath id="split"><rect x="{bx}" y="299" width="{bw}" height="22" rx="11"/></clipPath><g clip-path="url(#split)"><rect x="{bx}" y="299" width="{bw}" height="22" fill="#32ADE6"/><rect x="{bx}" y="299" width="{pw:.1f}" height="22" fill="#1D1D1F"/></g>')
    for x, c, n, label in ((bx, "#1D1D1F", private, "private"), (bx + 165, "#32ADE6", public, "public"), (bx + 330, None, forks, "forked to learn")):
        if c: a(f'<circle cx="{x+6}" cy="349" r="6" fill="{c}"/>')
        a(f'<text x="{x+(20 if c else 0)}" y="356" font-size="20" class="b">{n} <tspan font-size="16" class="g" font-weight="400">{label}</tspan></text>')

    # one chart for languages: concentric rings, longest = most projects
    a('<text x="32" y="440" font-size="24" class="b">Languages</text>')
    a(f'<text x="768" y="440" font-size="15" class="g" text-anchor="end">{code} code projects</text>')
    card(24, 456, 752, 404)
    cx, cy, top = 410, 658, max((n for _, n in rings), default=1)
    for i, (name, n) in enumerate(rings):
        r = 172 - i * 19; C = 2 * math.pi * r; col = LANG_COLOR.get(name, "#8E8E93")
        a(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-opacity=".12" stroke-width="13" stroke-linecap="round" stroke-dasharray="{.75*C:.1f} {C:.1f}" transform="rotate(-90 {cx} {cy})"/>')
        a(f'<circle class="ring" style="animation-delay:{i*.07:.2f}s" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="13" stroke-linecap="round" stroke-dasharray="{.75*C*n/top:.1f} {C:.1f}" transform="rotate(-90 {cx} {cy})"/>')
        a(f'<text x="{cx-18}" y="{cy-r+5}" font-size="15" class="s" text-anchor="end">{name}  <tspan class="b" style="fill:{col if col != "#FFCC00" else "#B58900"}">{n}</tspan></text>')

    # one chart for topics: columns, faded top part = forked
    a('<text x="32" y="904" font-size="24" class="b">Topics</text>')
    card(24, 920, 752, 352)
    a('<rect x="52" y="944" width="14" height="14" rx="4" fill="#6E6E73"/><text x="74" y="956" font-size="14" class="g">mine</text>')
    a('<rect x="128" y="944" width="14" height="14" rx="4" fill="#6E6E73" fill-opacity=".3"/><text x="150" y="956" font-size="14" class="g">forked to learn</text>')
    base, step, most = 1180, 720 / max(len(topics), 1), max((n for _, n, _ in topics), default=1)
    for i, (t, n, f) in enumerate(topics):
        mid = 40 + step * i + step / 2; col, glyph = TOPIC_STYLE[t]; h = max(34, 180 * n / most); mine = h * (n - f) / n
        a(f'<linearGradient id="col{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{col}"/><stop offset="1" stop-color="{col}" stop-opacity=".6"/></linearGradient>')
        a(f'<clipPath id="p{i}"><rect x="{mid-17:.1f}" y="{base-h:.1f}" width="34" height="{h:.1f}" rx="17"/></clipPath><g class="col" style="animation-delay:{i*.06:.2f}s"><g clip-path="url(#p{i})">')
        a(f'<rect x="{mid-17:.1f}" y="{base-h:.1f}" width="34" height="{h-mine:.1f}" fill="{col}" fill-opacity=".28"/><rect x="{mid-17:.1f}" y="{base-mine:.1f}" width="34" height="{mine:.1f}" fill="url(#col{i})"/>')
        a(f'<rect x="{mid-11:.1f}" y="{base-h+8:.1f}" width="5" height="{max(h-24,6):.1f}" rx="2.5" fill="#fff" fill-opacity=".35"/></g></g>')
        a(f'<text x="{mid:.1f}" y="{base-h-10:.1f}" font-size="19" class="b" text-anchor="middle">{n}</text>')
        a(f'<g transform="translate({mid-18:.1f} {base+14}) scale(.82)"><rect width="44" height="44" rx="13" fill="{col}"/><g fill="#fff" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">{glyph}</g></g>')
        a(f'<text x="{mid:.1f}" y="{base+72}" font-size="13" class="s" text-anchor="middle">{SHORT[t]}</text>')

    tw = (752 - 2 * 14) / 3
    for i, (t, n, f) in enumerate(topics):
        x = 24 + (i % 3) * (tw + 14); y = 1288 + (i // 3) * 136; col, glyph = TOPIC_STYLE[t]
        card(x, y, tw, 122, 26)
        a(f'<rect x="{x+18}" y="{y+18}" width="44" height="44" rx="13" fill="{col}"/><g transform="translate({x+18} {y+18})" fill="#fff" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">{glyph}</g>')
        a(f'<text x="{x+tw-20}" y="{y+52}" font-size="34" class="b" text-anchor="end">{n}</text><text x="{x+18}" y="{y+90}" font-size="17" class="s">{t.replace("&", "&amp;")}</text>')
        a(f'<text x="{x+18}" y="{y+110}" font-size="13" class="g">{f"{f} forked to learn" if f else "all my own"}</text>')

    css.append('@media (prefers-reduced-motion:reduce){*{animation:none!important}.c1{display:none}}')
    defs = f'''<defs><filter id="wash" filterUnits="userSpaceOnUse" x="-200" y="-200" width="1200" height="{H+400}"><feGaussianBlur stdDeviation="55"/></filter>
<filter id="sh" x="-20%" y="-30%" width="140%" height="170%"><feGaussianBlur stdDeviation="11"/></filter>
<linearGradient id="glass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".78"/><stop offset=".5" stop-color="#fff" stop-opacity=".46"/><stop offset="1" stop-color="#fff" stop-opacity=".66"/></linearGradient>
<linearGradient id="rim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#C9D1DE"/><stop offset=".25" stop-color="#E9EDF4"/><stop offset=".6" stop-color="#DDE3EC"/><stop offset="1" stop-color="#B8C3D4"/></linearGradient>
<linearGradient id="shine" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="#fff" stop-opacity=".2"/><stop offset=".7" stop-color="#fff" stop-opacity=".2"/><stop offset="1" stop-color="#fff"/></linearGradient></defs>'''
    head = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="whoami: {NAME}. {total} repositories, {private} private, {public} public">'
    svg = "\n".join([head, "<style>" + "\n".join(css) + "</style>", defs] + s + ["</svg>"])

    md = [f"## My GitHub\n\nGitHub is not just a place to publish code. It is a place to read and learn.\n",
          f'<p align="center">\n  <img src="assets/stats.svg" alt="{NAME}: {total} repositories, {private} private, {public} public" width="100%">\n</p>\n',
          "## Code Projects by Language\n\n| Language | Projects |\n|:--|--:|"] + [f"| {n} | {c} |" for n, c in langs] + [
          "\n## Repositories by Topic\n\n| Topic | Repositories | Forked to learn |\n|:--|--:|--:|"] + [f"| {t} | {n} | {f} |" for t, n, f in topics]
    return svg, "\n".join(md) + "\n"

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--from", dest="src", help="read a saved JSON list instead of calling gh")
    repos = load(p.parse_args().src)
    private, ci = sum(r["isPrivate"] for r in repos), bool(os.environ.get("GITHUB_ACTIONS"))
    if ci and not private: sys.exit("The token sees no private repository, so nothing was written. Check the STATS_TOKEN secret.")
    svg, md = build(repos)
    os.makedirs("assets", exist_ok=True)
    open("assets/stats.svg", "w", encoding="utf-8").write(svg); open("README.md", "w", encoding="utf-8").write(md)
    print(f"{len(repos)} repositories, {private} private.")
    if not ci:   # Actions logs of a public repo are public
        print("Check the topics of your private ones:")
        for r in sorted(repos, key=lambda r: r["name"].lower()):
            if r["isPrivate"]: print(f"  {topic_of(r):<22} {r['name']}")
