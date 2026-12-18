"""Convert one chapter of the MATH 141 LaTeX notes to an accessible HTML page.
Usage: python3 convert.py SRC_DIR CHAPTER_NUMBER PDF OUT_HTML
"""
import re, sys, glob, html
import pypdf

src, chap, pdf, out = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
tex = open(f"{src}/ch{chap}.tex").read()

# ---------- labels: number and kind from the .aux files ----------
labels = {}
for f in glob.glob(f"{src}/*.aux"):
    for m in re.finditer(r"\\newlabel\{([^}]*)@cref\}\{\{\[([a-z]+)\]\[\d+\]\[[\d,]*\]([\d.]+)\}", open(f).read()):
        labels[m.group(1)] = (m.group(2), m.group(3))
r = pypdf.PdfReader(pdf)
nd = r.named_destinations
def pdfpage(kind, num):
    k = f"{kind}.{num}"
    return r.get_destination_page_number(nd[k]) + 1 if k in nd else None

KINDS = {  # env -> (label, css class)
    "definition": ("Definition", "def"), "theorem": ("Theorem", "thm"),
    "proposition": ("Proposition", "thm"), "lemma": ("Lemma", "thm"),
    "corollary": ("Corollary", "thm"), "axiom": ("Axiom", "ax"),
    "algorithm": ("Algorithm", "alg"), "strategy": ("Strategy", "alg"),
    "example": ("Example", "ex"), "remark": ("Remark", "rem"),
    "modelremark": ("Model & Pedagogy Remark", "model"),
}
CREF = {"definition": "Definition", "theorem": "Theorem", "proposition": "Proposition",
        "lemma": "Lemma", "corollary": "Corollary", "axiom": "Axiom", "algorithm": "Algorithm",
        "strategy": "Strategy", "example": "Example", "remark": "Remark", "modelremark": "Remark"}

def anchor(num): return "n" + num.replace(".", "-")

def cref(keys, cap=False):
    keys = [k.strip() for k in keys.split(",")]
    items = sorted((labels[k] for k in keys), key=lambda kn: tuple(int(x) for x in kn[1].split(".")))
    kinds = {k for k, _ in items}
    name = CREF[items[0][0]]
    if len(items) > 1:
        name += "s"
    links = []
    for kind, num in items:
        if num.startswith(f"{chap}."):
            links.append(f'<a href="#{anchor(num)}">{num}</a>')
        elif 1 <= int(num.split(".")[0]) <= 6:
            links.append(f'<a href="chapter-{num.split(".")[0]}.html#{anchor(num)}">{num}</a>')
        else:
            pg = pdfpage(kind, num)
            href = f"MATH141-Lecture-Notes.pdf#page={pg}" if pg else "MATH141-Lecture-Notes.pdf"
            links.append(f'<a href="{href}" title="Opens the PDF notes">{num}</a>')
    if len(links) == 1: joined = links[0]
    elif len(links) == 2: joined = f"{links[0]} and {links[1]}"
    else: joined = ", ".join(links[:-1]) + " and " + links[-1]
    assert len(kinds) == 1, keys
    return f"{name} {joined}"

# ---------- inline text conversion (outside math) ----------
def inline(s):
    # protect math
    maths = []
    def keep(m):
        maths.append(m.group(0)); return f"\x00{len(maths)-1}\x00"
    s = s.replace(r"\qedhere", "")
    s = s.replace(r"\$", "\x02")
    s = re.sub(r"\\begin\{(align\*?|gather\*?|equation\*?)\}.*?\\end\{\1\}|\\\[.*?\\\]|\$[^$]*\$", keep, s, flags=re.S)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    s = re.sub(r"\\[cC]ref\{([^}]*)\}", lambda m: cref(m.group(1)), s)
    for _ in range(3):
        s = re.sub(r"\\emph\{([^{}]*)\}", r"<em>\1</em>", s)
        s = re.sub(r"\\textbf\{([^{}]*)\}", r"<strong>\1</strong>", s)
    s = s.replace(r"\supp\ ", r"\supp ")
    s = s.replace(r"\supp", '<span class="supp" title="Supplementary: not in the textbook">&#9733;<span class="sr"> (supplementary)</span></span>')
    s = re.sub(r"\\gd\{(\d+)\}", r'<span class="gd" title="Added for MATH 141 Guiding Document standard \1">GD&nbsp;\1</span>', s)
    s = s.replace("``", "&ldquo;").replace("''", "&rdquo;").replace("`", "&lsquo;").replace("'", "&rsquo;")
    s = s.replace("---", "&mdash;").replace("--", "&ndash;")
    s = s.replace(r"\'o", "ó").replace(r"P\&rsquo;olya", "Pólya").replace("e.g.\\ ", "e.g. ")
    s = re.sub(r"\\textsc\{([^{}]*)\}", r'<span class="sc">\1</span>', s)
    s = re.sub(r"\\strike\{([^{}]*)\}", r'<s>\1</s><span class="sr"> (crossed out)</span>', s)
    s = re.sub(r"\\(small|noindent|medskip|smallskip|bigskip)\b\s*", "", s)
    s = re.sub(r"\\(dots|ldots)\b", "&hellip;", s)
    s = s.replace(r"\qquad", "&emsp;&emsp;").replace(r"\quad", "&emsp;").replace(r"\,", "&thinsp;")
    s = s.replace("~", "&nbsp;").replace(r"\ ", " ")
    s = re.sub(r"\x00(\d+)\x00", lambda m: html.escape(maths[int(m.group(1))].replace("\x02", r"\dollar{}"), quote=False), s)
    s = s.replace("\x02", '<span class="tex2jax_ignore">$</span>')
    s = re.sub(r"(\$[^$]{1,30}\$)((?:&rdquo;|&rsquo;|[.,;:)])+)", r'<span class="nw">\1\2</span>', s)
    assert "\\" not in re.sub(r"\\begin\{(align\*?|gather\*?|equation\*?)\}.*?\\end\{\1\}|\\\[.*?\\\]|\$[^$]*\$", "", s, flags=re.S), s[:300]
    return s.strip()

def paras(body):
    """Body of an environment or the text between environments -> HTML blocks."""
    outp = []
    pos = 0
    for m in re.finditer(r"\\begin\{(enumerate|itemize|center)\}(\[[^\]]*\])?(.*?)\\end\{\1\}", body, re.S):
        outp.append(textblock(body[pos:m.start()]))
        env, opt, inner = m.group(1), m.group(2) or "", m.group(3)
        if env == "center":
            outp.append(center(inner))
        else:
            items = [i.strip() for i in re.split(r"\\item\b", inner)[1:]]
            if env == "itemize":
                outp.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
            else:
                style = "alpha" if "alph" in opt else "num"
                outp.append(f'<ol class="{style}">' + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ol>")
        pos = m.end()
    outp.append(textblock(body[pos:]))
    return "\n".join(x for x in outp if x)

def textblock(t):
    t = t.strip()
    if not t: return ""
    return "\n".join(f"<p>{inline(p)}</p>" for p in re.split(r"\n\s*\n", t) if p.strip())

FIGS = {}
exec(open(sys.argv[0].replace("convert.py", "figures.py")).read())
fig_count = [0]
def center(inner):
    if r"\begin{tikzpicture}" in inner:
        fig_count[0] += 1
        name = f"ch{chap}-fig{fig_count[0]}"
        rest = re.sub(r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", "", inner, flags=re.S).strip()
        cap = f"<figcaption>{inline(rest)}</figcaption>" if rest else ""
        return (f'<figure><img src="fig/{name}.svg" alt="{html.escape(FIGS[name][0])}" style="max-width:{FIGS[name][1]}">'
                f'{cap}</figure>')
    return table(inner)

def table(inner):
    i = inner.index(r"\begin{tabular}") + len(r"\begin{tabular}")
    depth = 0
    for j in range(i, len(inner)):
        depth += {"{": 1, "}": -1}.get(inner[j], 0)
        if depth == 0: break
    rows = inner[j + 1:inner.index(r"\end{tabular}")]
    rows = rows.replace(r"\toprule", "").replace(r"\bottomrule", "")
    head_split = r"\midrule" if r"\midrule" in rows else r"\hline"
    head, rest = rows.split(head_split, 1)
    def cells(line): return [c.strip() for c in line.split("&")]
    hrow = cells(head.strip().rstrip("\\").strip())
    brows = [cells(x) for x in re.split(r"\\\\", rest) if x.strip()]
    rowhead = hrow[0] == ""
    def td(c, first):
        span = ""
        m = re.fullmatch(r"\\multicolumn\{(\d+)\}\{[^}]*\}\{(.*)\}", c, re.S)
        if m: span, c = f' colspan="{m.group(1)}"', m.group(2)
        if first and rowhead: return f'<th scope="row"{span}>{inline(c)}</th>'
        return f"<td{span}>{inline(c)}</td>"
    h = '<div class="tablewrap"><table><thead><tr>' + "".join(f'<th scope="col">{inline(c)}</th>' if c else '<td></td>' for c in hrow) + "</tr></thead><tbody>"
    for row in brows:
        h += "<tr>" + "".join(td(c, i == 0) for i, c in enumerate(row)) + "</tr>"
    return h + "</tbody></table></div>"

# ---------- walk the chapter ----------
title = re.search(r"\\chapter\{([^}]*)\}", tex).group(1)
tex = tex.split(r"\chapter{" + title + "}", 1)[1]
blocks, toc = [], []
sec = 0; sub = 0; counter = 0
token = re.compile(r"\\section\{([^}]*)\}|\\subsection\{([^}]*)\}|\\begin\{(\w+)\}(\[([^\]]*)\])?((?:\\supp|\\gd\{\d+\}|\\label\{[^}]*\})*)(.*?)\\end\{\3\}", re.S)
pos = 0
for m in token.finditer(tex):
    between = tex[pos:m.start()]
    if between.strip(): blocks.append(paras(between))
    pos = m.end()
    if m.group(1):
        sec += 1; sub = 0; counter = 0
        sid = f"s{chap}-{sec}"
        toc.append((1, sid, f"{chap}.{sec}", m.group(1)))
        blocks.append(f'<h2 id="{sid}"><span class="num">{chap}.{sec}</span> {inline(m.group(1))}</h2>')
    elif m.group(2):
        sub += 1
        sid = f"s{chap}-{sec}-{sub}"
        toc.append((2, sid, f"{chap}.{sec}.{sub}", m.group(2)))
        blocks.append(f'<h3 id="{sid}"><span class="num">{chap}.{sec}.{sub}</span> {inline(m.group(2))} <a class="up" href="#contents" aria-label="Back to contents">&uarr;</a></h3>')
    else:
        env, name, marks, body = m.group(3), m.group(5), m.group(6), m.group(7)
        if env == "proof":
            ph = paras(body)
            assert ph.startswith("<p>") and ph.endswith("</p>")
            ph = f"<p><em>{inline(name) if name else 'Proof'}.</em> " + ph[3:-4] + ' <span class="qed" role="img" aria-label="End of proof">&#8718;</span></p>'
            blocks.append(f'<div class="proof">{ph}</div>')
            continue
        if env not in KINDS:
            blocks.append(paras(m.group(0)))
            continue
        label, cls = KINDS[env]
        counter += 1
        num = f"{chap}.{sec}.{counter}"
        lab = re.search(r"\\label\{([^}]*)\}", marks)
        if lab: assert labels[lab.group(1)][1] == num, (lab.group(1), num, labels[lab.group(1)])
        extras = inline(re.sub(r"\\label\{[^}]*\}", "", marks)) if marks else ""
        head = f'{label} {num}' + (f' ({inline(name)})' if name else "")
        blocks.append(
            f'<section class="box {cls}" id="{anchor(num)}" aria-labelledby="h{anchor(num)}">'
            f'<h4 id="h{anchor(num)}">{head}.{(" " + extras) if extras else ""}</h4>\n{paras(body)}\n</section>')
if tex[pos:].strip(): blocks.append(paras(tex[pos:]))

# ---------- page ----------
toc_html = "<ol>"
for lvl, sid, num, name in toc:
    if lvl == 1:
        if toc_html != "<ol>": toc_html += "</ol></li>"
        toc_html += f'<li><a href="#{sid}">{num} {inline(name)}</a><ol>'
    else:
        toc_html += f'<li><a href="#{sid}">{num} {inline(name)}</a></li>'
toc_html += "</ol></li></ol>"
first_page = None
for o in r.outline:
    if not isinstance(o, list) and o.title.startswith(f"{chap} "):
        first_page = r.get_destination_page_number(o) + 1

page = open(sys.argv[0].replace("convert.py", "template.html")).read()
page = (page.replace("{{CHAP}}", str(chap)).replace("{{TITLE}}", inline(title))
            .replace("{{TOC}}", toc_html).replace("{{BODY}}", "\n\n".join(blocks))
            .replace("{{PDFPAGE}}", str(first_page))
            .replace("{{PREV}}", f'<a href="chapter-{chap-1}.html">&larr; Chapter {chap-1}</a>' if chap > 1 else '<a href="./">&larr; All chapters</a>')
            .replace("{{NEXT}}", f'<a href="chapter-{chap+1}.html">Chapter {chap+1} &rarr;</a>' if chap < 6 else '<a href="./">All chapters &rarr;</a>'))
open(out, "w").write(page)
print("sections", sec, "items ok; labels checked")
