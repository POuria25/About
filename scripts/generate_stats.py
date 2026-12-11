#!/usr/bin/env python3
"""Build assets/stats-light.svg, assets/stats-dark.svg and README.md from ALL your GitHub repositories, private ones included.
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
SHORT = {SEC: "Security", NET: "Network", VPN: "VPN", AI: "AI", FLOW: "Auto", SYS: "Systems", GAME: "Games", APP: "Apps", LEARN: "Learning", OTHER: "Other"}
MONO = 'SFMono-Regular,Menlo,Consolas,"Cascadia Mono","DejaVu Sans Mono",monospace'
RAW = f"https://raw.githubusercontent.com/{USER}/About/main/assets"   # both READMEs load the images from here
START, DUR = 2.0, 2.0   # seconds: the numbers start rising after the terminal has answered

# The page behind the image stays transparent, so it always has GitHub's own background colour
THEMES = {
    "light": dict(text="#1F2328", muted="#59636E", own="#1D1D1F", blob=.13, track=.13, glass=(.65, .40, .55), colors={},
                  rim=(("#C9D1DE", 1), ("#E9EDF4", 1), ("#B8C3D4", 1)), shine=("#fff", 1, .2, 1), shadow=.10),
    "dark": dict(text="#F0F6FC", muted="#9198A1", own="#E6EDF3", blob=.17, track=.20, glass=(.085, .030, .055),
                 colors={AI: "#BF5AF2", SYS: "#98989D", OTHER: "#6E7681"},
                 rim=(("#fff", .24), ("#fff", .08), ("#fff", .18)), shine=("#fff", .22, 0, .10), shadow=0),
}

def terminal(a, css):
    """Black banner: types whoami once when the page opens, prints the name, then waits with a blinking cursor."""
    cw, x0 = 12, 28
    def line(y, x, text, color, delay=None, bold=False):
        extra = f";animation-delay:{delay:.2f}s" if delay is not None else ""
        weight = ' font-weight="700"' if bold else ""
        a(f'<text class="mono{" on" if delay is not None else ""}" x="{x}" y="{y}" textLength="{len(text)*cw}" lengthAdjust="spacingAndGlyphs" '
          f'style="fill:{color}{extra}"{weight}>{text}</text>')
    a('<rect x="4.5" y="4.5" width="871" height="145" rx="18" fill="#050505" stroke="#30363D"/>')
    for i, c in enumerate(("#FF5F57", "#FEBC2E", "#28C840")): a(f'<circle cx="{28+i*20}" cy="26" r="6" fill="{c}"/>')
    prompt, cmd = "POuria25@github:~$ ", "whoami"
    cx = x0 + len(prompt) * cw
    line(64, x0, prompt.strip(), "#1FAF4A")
    keys = ["0%{transform:translateX(0);opacity:1}"]
    for i, ch in enumerate(cmd):
        line(64, cx + i * cw, ch, "#39FF6A", .5 + i * .18)
        keys.append(f"{100*(.5+i*.18)/1.75:.2f}%{{transform:translateX({(i+1)*cw}px);opacity:1}}")
    keys.append(f"100%{{transform:translateX({len(cmd)*cw}px);opacity:0}}")
    css.append(f"@keyframes move{{{''.join(keys)}}}.c1{{opacity:0;animation:move 1.75s step-end both}}")
    a(f'<rect class="c1" x="{cx}" y="47" width="11" height="21" fill="#39FF6A"/>')
    line(96, x0, NAME, "#B6FFC9", 1.7, bold=True)
    line(128, x0, prompt.strip(), "#1FAF4A", 1.9)
    a(f'<g class="on" style="animation-delay:1.9s"><rect class="blink" x="{cx}" y="111" width="11" height="21" fill="#39FF6A"/></g>')

def build(repos, theme):
    th = THEMES[theme]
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
    color = lambda t: th["colors"].get(t, TOPIC_STYLE[t][0])

    W = 880; H = 756 + math.ceil(len(topics) / 5) * 120
    css = [f'text{{font-family:-apple-system,"SF Pro Display",Inter,"Segoe UI",Roboto,sans-serif;fill:{th["text"]}}}.g{{fill:{th["muted"]}}}.b{{font-weight:700}}.s{{font-weight:600}}',
           f'.mono{{font-family:{MONO};font-size:20px}}.on{{animation:on .01s linear both}}@keyframes on{{from{{opacity:0}}to{{opacity:1}}}}',
           '.blink{animation:blink 1.1s step-end 1.9s infinite}@keyframes blink{50%{opacity:0}}',
           f'.rise{{animation:{DUR}s cubic-bezier(.25,.46,.45,.94) {START}s both}}.cnt{{animation:{DUR}s step-end {START}s both}}',
           '.ring{animation-name:draw}@keyframes draw{from{stroke-dasharray:0 2000}}',
           '.col{transform-box:fill-box;transform-origin:center bottom;animation-name:up}@keyframes up{from{transform:scaleY(.001)}}',
           '.bar{transform-box:fill-box;transform-origin:left center;animation-name:grow}@keyframes grow{from{transform:scaleX(.001)}}']
    s = []; a = s.append; ids = iter(range(1000)); made = set()

    def counter(x, y, n, size, anchor="start", cls="b", fill=""):
        """A number that counts from 0 up to n (SVG images cannot run JavaScript, so it is a sliding strip)."""
        steps = min(n, 40); values = sorted({round(n * i / steps) for i in range(steps + 1)}) if n else [0]
        lh = round(size * 1.4); off = (len(values) - 1) * lh; width = size * .75 * len(str(n)) + 6
        left = {"start": x - 3, "middle": x - width / 2, "end": x - width + 3}[anchor]
        key, i = f"k{n}x{lh}", next(ids)
        if off and key not in made:
            made.add(key)
            frames = "".join(f"{100*(1-math.sqrt(1-v/n)):.2f}%{{transform:translateY(-{k*lh}px)}}" for k, v in enumerate(values))
            css.append(f"@keyframes {key}{{{frames}}}.{key}{{animation-name:{key}}}")
        a(f'<clipPath id="n{i}"><rect x="{left:.1f}" y="{y-size*.98:.1f}" width="{width:.1f}" height="{size*1.25:.1f}"/></clipPath><g clip-path="url(#n{i})"><g class="cnt {key}" transform="translate(0 {-off})">')
        tint = f' style="fill:{fill}"' if fill else ""
        for k, v in enumerate(values):
            a(f'<text x="{x:.1f}" y="{y+k*lh:.1f}" font-size="{size}" class="{cls}" text-anchor="{anchor}"{tint}>{v}</text>')
        a('</g></g>')

    def card(x, y, w, h, r=24):
        i = next(ids)
        if th["shadow"]: a(f'<rect x="{x+6}" y="{y+10}" width="{w-12}" height="{h-8}" rx="{r}" fill="#1B2A4A" fill-opacity="{th["shadow"]}" filter="url(#sh)"/>')
        a(f'<clipPath id="c{i}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath><g clip-path="url(#c{i})">' + (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff"/>' if theme == "light" else "") + '<use href="#glow"/></g>')
        a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="url(#glass)"/>')
        a(f'<rect x="{x+.75}" y="{y+.75}" width="{w-1.5}" height="{h-1.5}" rx="{r-.75}" fill="none" stroke="url(#rim)" stroke-width="1.5"/>')
        a(f'<rect x="{x+2}" y="{y+2}" width="{w-4}" height="{h-4}" rx="{r-2}" fill="none" stroke="url(#shine)" stroke-width="2"/>')

    terminal(a, css)
    a(f'<text x="8" y="196" font-size="30" class="b">GitHub</text><text x="130" y="196" font-size="16" class="g">Publish, read and learn</text><text x="872" y="196" font-size="14" class="g" text-anchor="end">{today}</text>')

    # totals
    card(4, 212, 872, 104)
    counter(32, 272, total, 52)
    a('<text x="33" y="298" font-size="15" class="g">repositories</text>')
    bx, bw = 220, 628; pw = bw * private / total if total else 0
    a(f'<clipPath id="split"><rect x="{bx}" y="236" width="{bw}" height="18" rx="9"/></clipPath><rect x="{bx}" y="236" width="{bw}" height="18" rx="9" fill="{th["muted"]}" fill-opacity="{th["track"]}"/>')
    a(f'<g clip-path="url(#split)"><g class="rise bar"><rect x="{bx}" y="236" width="{bw}" height="18" fill="#32ADE6"/><rect x="{bx}" y="236" width="{pw:.1f}" height="18" fill="{th["own"]}"/></g></g>')
    for x, dot, n, label in ((bx, th["own"], private, "private"), (bx + 215, "#32ADE6", public, "public"), (bx + 430, None, forks, "forked to learn")):
        if dot: a(f'<circle cx="{x+6}" cy="283" r="6" fill="{dot}"/>')
        end = x + (18 if dot else 0) + len(str(n)) * 12.4
        counter(end, 290, n, 20, "end")
        a(f'<text x="{end+7:.1f}" y="290" font-size="15" class="g">{label}</text>')

    # one chart for languages: concentric rings, longest = most projects
    a('<text x="8" y="356" font-size="22" class="b">Languages</text><text x="360" y="356" font-size="22" class="b">Topics</text>')
    card(4, 370, 340, 370)
    end = 24 + len(str(code)) * 8.6
    counter(end, 398, code, 14, "end", "s")
    a(f'<text x="{end+5:.1f}" y="398" font-size="14" class="g">code projects</text>')
    cx, cy, top = 188, 570, max((n for _, n in rings), default=1)
    for i, (name, n) in enumerate(rings):
        r = 136 - i * 15; C = 2 * math.pi * r; col = LANG_COLOR.get(name, "#8E8E93")
        turn = f'transform="rotate(-90 {cx} {cy})" stroke-width="10" stroke-linecap="round" fill="none"'
        a(f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="{col}" stroke-opacity="{th["track"]}" stroke-dasharray="{.75*C:.1f} {C:.1f}" {turn}/>')
        a(f'<circle class="rise ring" cx="{cx}" cy="{cy}" r="{r}" stroke="{col}" stroke-dasharray="{.75*C*n/top:.1f} {C:.1f}" {turn}/>')
        right = cx - 12
        counter(right, cy - r + 4.5, n, 13, "end", fill="#9A6700" if col == "#FFCC00" and theme == "light" else col)
        a(f'<text x="{right-len(str(n))*8.4-5:.1f}" y="{cy-r+4.5}" font-size="13" class="s" text-anchor="end">{name}</text>')

    # one chart for topics: columns, faded top part = forked
    card(356, 370, 520, 370)
    a(f'<rect x="376" y="387" width="12" height="12" rx="3.5" fill="{th["muted"]}"/><text x="394" y="398" font-size="13" class="g">mine</text>')
    a(f'<rect x="440" y="387" width="12" height="12" rx="3.5" fill="{th["muted"]}" fill-opacity=".35"/><text x="458" y="398" font-size="13" class="g">forked to learn</text>')
    base, step, most = 666, 500 / max(len(topics), 1), max((n for _, n, _ in topics), default=1)
    for i, (t, n, f) in enumerate(topics):
        mid = 366 + step * i + step / 2; col = color(t); wide = min(28, step - 14); h = max(wide, 210 * n / most); mine = h * (n - f) / n
        a(f'<linearGradient id="col{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{col}"/><stop offset="1" stop-color="{col}" stop-opacity=".6"/></linearGradient>')
        a(f'<clipPath id="p{i}"><rect x="{mid-wide/2:.1f}" y="{base-h:.1f}" width="{wide:.1f}" height="{h:.1f}" rx="{wide/2:.1f}"/></clipPath><g class="rise col"><g clip-path="url(#p{i})">')
        a(f'<rect x="{mid-wide/2:.1f}" y="{base-h:.1f}" width="{wide:.1f}" height="{h-mine:.1f}" fill="{col}" fill-opacity=".30"/><rect x="{mid-wide/2:.1f}" y="{base-mine:.1f}" width="{wide:.1f}" height="{mine:.1f}" fill="url(#col{i})"/>')
        a(f'<rect x="{mid-wide/2+5:.1f}" y="{base-h+7:.1f}" width="4" height="{max(h-20,6):.1f}" rx="2" fill="#fff" fill-opacity=".35"/></g></g>')
        css.append(f".l{i}{{animation-name:l{i}}}@keyframes l{i}{{from{{transform:translateY({h-8:.1f}px)}}}}")
        a(f'<g class="rise l{i}">'); counter(mid, base - h - 9, n, 17, "middle"); a('</g>')
        a(f'<g transform="translate({mid-15:.1f} {base+10}) scale(.682)"><rect width="44" height="44" rx="13" fill="{col}"/><g fill="#fff" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">{TOPIC_STYLE[t][1]}</g></g>')
        a(f'<text x="{mid:.1f}" y="{base+60}" font-size="11" class="s" text-anchor="middle">{SHORT[t]}</text>')

    # topic tiles, five per row
    tw = (872 - 4 * 12) / 5
    for i, (t, n, f) in enumerate(topics):
        x = 4 + (i % 5) * (tw + 12); y = 756 + (i // 5) * 120
        card(x, y, tw, 108, 22)
        a(f'<g transform="translate({x+14:.1f} {y+14}) scale(.82)"><rect width="44" height="44" rx="13" fill="{color(t)}"/><g fill="#fff" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">{TOPIC_STYLE[t][1]}</g></g>')
        counter(x + tw - 16, y + 43, n, 30, "end")
        fit = f' textLength="{tw-28:.0f}" lengthAdjust="spacingAndGlyphs"' if len(t) > 18 else ""
        a(f'<text x="{x+14:.1f}" y="{y+76}" font-size="14" class="s"{fit}>{t.replace("&", "&amp;")}</text>')
        a(f'<text x="{x+14:.1f}" y="{y+95}" font-size="12" class="g">{f"{f} forked to learn" if f else "all my own"}</text>')

    stops = lambda items: "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{v}"/>' for o, c, v in items)
    blobs = ((110, 270, 120, "#007AFF"), (720, 260, 130, "#5AC8FA"), (170, 600, 150, "#34C759"), (650, 540, 170, "#007AFF"),
             (80, 890, 120, "#FF9500"), (500, 880, 150, "#5AC8FA"), (830, 800, 110, "#AF52DE"))
    glow = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" fill-opacity="{th["blob"]}"/>' for x, y, r, c in blobs)
    (r1, r2, r3), (sc, s1, s2, s3), (g1, g2, g3) = th["rim"], th["shine"], th["glass"]
    defs = (f'<defs><g id="glow" filter="url(#wash)">{glow}</g><filter id="wash" filterUnits="userSpaceOnUse" x="-200" y="-200" width="1280" height="{H+400}"><feGaussianBlur stdDeviation="50"/></filter>'
            f'<filter id="sh" x="-20%" y="-30%" width="140%" height="170%"><feGaussianBlur stdDeviation="9"/></filter>'
            f'<linearGradient id="glass" x1="0" y1="0" x2="0" y2="1">{stops(((0, "#fff", g1), (.5, "#fff", g2), (1, "#fff", g3)))}</linearGradient>'
            f'<linearGradient id="rim" x1="0" y1="0" x2="1" y2="1">{stops(((0, r1[0], r1[1]), (.5, r2[0], r2[1]), (1, r3[0], r3[1])))}</linearGradient>'
            f'<linearGradient id="shine" x1="0" y1="0" x2="1" y2="1">{stops(((0, sc, s1), (.35, sc, s2), (.7, sc, s2), (1, sc, s3)))}</linearGradient></defs>')
    label = f"{NAME}: {total} repositories, {private} private, {public} public"
    head = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="whoami: {label}">'
    svg = "\n".join([head, "<style>" + "\n".join(css) + "</style>", defs] + s + ["</svg>"])

    md = ["## My GitHub\n\nGitHub is not just a place to publish code. It is a place to read and learn.\n",
          f'<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="{RAW}/stats-dark.svg"><img src="{RAW}/stats-light.svg" alt="{label}" width="100%"></picture></p>\n',
          "## Code Projects by Language\n\n| Language | Projects |\n|:--|--:|"] + [f"| {n} | {c} |" for n, c in langs] + [
          "\n## Repositories by Topic\n\n| Topic | Repositories | Forked to learn |\n|:--|--:|--:|"] + [f"| {t} | {n} | {f} |" for t, n, f in topics]
    return svg, "\n".join(md) + "\n"

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--from", dest="src", help="read a saved JSON list instead of calling gh")
    repos = load(p.parse_args().src)
    private, ci = sum(r["isPrivate"] for r in repos), bool(os.environ.get("GITHUB_ACTIONS"))
    if ci and not private: sys.exit("The token sees no private repository, so nothing was written. Check the STATS_TOKEN secret.")
    os.makedirs("assets", exist_ok=True)
    for theme in THEMES:
        svg, md = build(repos, theme)
        open(f"assets/stats-{theme}.svg", "w", encoding="utf-8").write(svg)
    open("README.md", "w", encoding="utf-8").write(md)
    if os.path.exists("assets/stats.svg"): os.remove("assets/stats.svg")   # the old single-theme image
    print(f"{len(repos)} repositories, {private} private.")
    if not ci:   # Actions logs of a public repo are public
        print("Check the topics of your private ones:")
        for r in sorted(repos, key=lambda r: r["name"].lower()):
            if r["isPrivate"]: print(f"  {topic_of(r):<22} {r['name']}")
