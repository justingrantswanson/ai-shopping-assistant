# Generates docs/architecture.svg (wide) and architecture-mobile.svg (stacked).
import html, textwrap
C = {"prep": ("#e3f2ef", "#2c7a6f"), "live": ("#e6eef9", "#2f5d9e"), "off": ("#efe9f7", "#6a4c9c"), "dev": ("#efede8", "#6b675e"), "note": ("#faf9f6", "#8a857a")}
S = [
 ("1  Preparation", "Built once per data/config version; a data/config hash versions the cached indexes. Pretrained inference only, no model training.", "prep", [
   [[("Guides (20)", "Original AI-assisted style and care guides"),
     ("LlamaIndex chunking", "Basic: 128-token chunks, 16 overlap — OR — sentence nodes with ±2 sentence window"),
     ("Pretrained BGE embeddings", "BAAI/bge-small-en-v1.5, 384 dimensions"),
     ("Persisted content indexes", "content_basic and content_window")],
    [("Product descriptions (60)", "Fictional catalog descriptions"),
     ("Pretrained BGE embeddings", "Same model, separate pass"),
     ("Product index", "Separate from guide content")],
    [("Variant records (300)", "Size, price and stock per product"),
     ("SQLite", "Structured price, size and stock facts")]],
   ]),
 ("2  Live request", "Live stages: OpenAI Responses API, gpt-6-luna, reasoning none (configuration, not a hard requirement).", "live", [
   ("h", [[("① Shopper", "Asks a question, sets filters")],
    [("Pocket / Lovable frontend", "This portfolio page")],
    [("Streamlit + Python app", "Session conversation and filters")]]),
   ["note:Hosting: Streamlit Community Cloud (public), embedded live in the Pocket page. Codespaces: development."],
   [[("② Intent", "Python exact starter / checklist routing — OR — OpenAI structured intent for general requests. Applies the explicit category action and the shopper's Explore choice.")]],
   ["note:Clarify or out-of-scope: reply directly and skip retrieval."],
   [[("③ Product branch · SQLite coverage", "Requested category absent: allowed companion categories only if permitted; budget, size and stock stay enforced."),
     ("SQLite variant eligibility", "Runs BEFORE product vector candidates"),
     ("BGE / LlamaIndex product candidates", "At request time BGE embeds the resolved product query (384-dim); LlamaIndex compares it against the persisted product index. Broad: Python ranks a bounded pool up to 60, picks category coverage up to 5. Specific category: top 5.")],
    [("③ Content branch", "At request time BGE embeds the resolved content query (384-dim); LlamaIndex compares it against the persisted content index. Max 5 candidates."),
     ("One retrieval method per request", "Basic or sentence-window")]],
   [[("④ Relevance join", "One batched OpenAI keep/reject call (max 10 candidates); Python verifies full candidate-ID coverage. Only approved evidence continues.")]],
   ["note:Intent or relevance failure: offer a retry, never a no-match."],
   [[("⑤ Approved evidence", "One OpenAI call: concise grounded answer + allowed follow-up selection"),
     ("Python reference validation", "Every cited product and guide must be approved"),
     ("Streamlit response", "Answer, product tray, cited guide links. Read-guide action is local: zero calls.")],
    [("⑤ None approved", "Explicit no-match message, no generation")]],
   [[("Shared session record", "Each answer writes one session record: resolved request, filters, candidate relevance decisions, selected evidence, timing and tokens. Same Streamlit session as the chat.")]],
   [[("01 Understand view", "Live notebook-style panel: request_summary, candidate_rows, response_summary read the session record")],
    [("02 Evaluate view", "Automatic deterministic checks: catalog facts, filters, source references (check_response)"),
     ("Optional: Evaluate this response", "Explicit button only: TruLens / OpenAI judgments (evaluate_once), outside the normal answer path. Scores show Not run until clicked.")]],
   ["note:Call budget: general requests up to 3 logical calls; exact starters up to 2; retries can add attempts."]]),
 ("3  Saved benchmark evaluation", "Runs on saved benchmark records, separate from live requests. TruLens is never the live relevance gate; in a live session it evaluates a completed response only when requested.", "off", [
   [[("Saved runs", "Recorded requests, evidence and answers")]],
   [[("Python deterministic checks", "Plus human review of saved requests")],
    [("TruLens / OpenAI judge", "gpt-6.1-terra, reasoning low (configuration)")]],
   [[("Saved JSON exports", "Scores, checks and review decisions")],],
   [[("pandas + Jupyter", "Evaluation notebook outputs")]],
   [[("Static Pocket evidence", "This page: read-only, no calls")]]]),
]
DEV = ("Development & hosting", ["GitHub — source control", "Codespaces — development preview", "Streamlit Community Cloud — public hosting", "pytest — automated checks", "Jupyter — reproducible notebooks (not a live chat server)"])
F = 13

def wrap(t, w, f): return textwrap.wrap(t, max(10, int(w / (f * 0.54))))

def render(W, wide, out):
    pad = 20; parts = []; y = 70; xr, xr2 = pad + 20, W - pad - 10
    def box(x, w, y, title, body, kind, note=None, min_height=0):
        fill, stroke = C[kind]
        tl = wrap(title, w - 20, F + 1); bl = wrap(body, w - 20, F)
        nl = wrap(note, w - 20, F) if note else []
        h = max(min_height, 14 + 18 * len(tl) + 17 * len(bl) + 10 + (17 * len(nl) + 10 if nl else 0))
        s = [f'<g class="card"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>']
        ty = y + 22
        for l in tl: s.append(f'<text x="{x+10}" y="{ty}" class="t">{html.escape(l)}</text>'); ty += 18
        for l in bl: s.append(f'<text x="{x+10}" y="{ty}" class="b">{html.escape(l)}</text>'); ty += 17
        if nl:
            s.append(f'<line x1="{x+10}" x2="{x+w-10}" y1="{ty-8}" y2="{ty-8}" stroke="{stroke}" stroke-opacity="0.35"/>'); ty += 6
            for l in nl: s.append(f'<text x="{x+10}" y="{ty}" class="b n">{html.escape(l)}</text>'); ty += 17
        s.append('</g>'); parts.extend(s); return h
    def arrow(x1, y1, x2, y2, kind):
        st = C[kind][1]; m = (y1 + y2) / 2
        m = y2 - 13
        d = f"M{x1} {y1} V{m} H{x2} V{y2-2}" if x1 != x2 else f"M{x1} {y1} V{y2-2}"
        parts.append(f'<path d="{d}" fill="none" stroke="{st}" stroke-width="1.6" marker-end="url(#a-{kind})"/>')
    for title, sub, kind, rows in S:
        pass
        top = y; y += 12
        parts.append(f'<text x="{pad+12}" y="{y+22}" class="h" fill="{C[kind][1]}">{html.escape(title)}</text>')
        y += 34
        for l in wrap(sub, W - 2*pad - 24, F): parts.append(f'<text x="{pad+12}" y="{y+8}" class="b">{html.escape(l)}</text>'); y += 17
        y += 16; prev = None
        for row in rows:
            if isinstance(row[0], str) and row[0].startswith("note:") and row is not rows[-1]:
                continue
            if isinstance(row[0], str) and row[0].startswith("note:"):
                note = row[0][5:]; nw = W - 2*pad - 24
                parts.append(f'<g class="note">'); h = box(pad+12, nw, y, "Note", note, "note"); parts.append('</g>')
                y += h + 16; continue
            horiz = row[0] == "h"
            if horiz:
                row = row[1] if wide else [[b for col in row[1] for b in col]]
            cols = row
            avail = W - 2*pad - 24; gap = 20
            n = len(cols) if wide else 1
            cw = (avail - gap*(n-1)) / n
            starts = []; ends = []; rowbottom = y
            if wide:
                for i, col in enumerate(cols):
                    x = pad + 12 + i*(cw+gap); cy = y; starts.append((x+cw/2, cy))
                    for j, bx in enumerate(col):
                        h = box(x, cw, cy, *bx[:2], kind, *bx[2:])
                        if j < len(col)-1: arrow(x+cw/2, cy+h, x+cw/2, cy+h+26, kind)
                        cy += h + 26
                    ends.append((x+cw/2, cy-26)); rowbottom = max(rowbottom, cy-26)
                    if horiz and i < len(cols)-1:
                        parts.append(f'<path d="M{x+cw} {y+30} H{x+cw+gap-2}" stroke="{C[kind][1]}" stroke-width="1.6" marker-end="url(#a-{kind})"/>')
                if horiz: starts = starts[:1]; ends = ends[-1:]
            else:
                x = pad + 12; cy = y; par = len(cols) > 1
                if par: x = pad + 34; cw = W - 2*pad - 24 - 42
                xr, xr2 = pad + 20, W - pad - 10
                for i, col in enumerate(cols):
                    if par:
                        labels = None
                        if kind == "live" and cols[0][0][0].startswith("③"):
                            labels = ("Retrieval branch: products", "Retrieval branch: content")
                        elif kind == "live" and cols[0][0][0].startswith("⑤"):
                            labels = ("Decision: if evidence approved", "Otherwise")
                        if labels:
                            parts.append(f'<text x="{x}" y="{cy+14}" class="b n">{labels[i]}</text>'); cy += 22
                        starts.append(("L", x, cy + 22))
                    else: starts.append((x+cw/2, cy))
                    for j, bx in enumerate(col):
                        h = box(x, cw, cy, *bx[:2], kind, *bx[2:])
                        if j < len(col)-1: arrow(x+cw/2, cy+h, x+cw/2, cy+h+26, kind)
                        last_h = h; cy += h + 26
                    ends.append(("R", x+cw, cy-26-last_h/2) if par else (x+cw/2, cy-26)); cy += 4
                rowbottom = cy - 30
            if prev:
                st = C[kind][1]
                for e in prev:
                    for st_ in starts:
                        if e[0] == "R":
                            _, ex, ey = e; sx, sy = st_
                            parts.append(f'<path d="M{ex} {ey} H{xr2} V{sy-13} H{sx} V{sy-2}" fill="none" stroke="{st}" stroke-width="1.6" marker-end="url(#a-{kind})"/>')
                        elif st_[0] == "L":
                            ex, ey = e; _, sx, sy = st_
                            parts.append(f'<path d="M{ex} {ey} V{ey+12} H{xr} V{sy} H{sx-2}" fill="none" stroke="{st}" stroke-width="1.6" marker-end="url(#a-{kind})"/>')
                        elif wide or len(starts) == 1 or len(prev) == 1: arrow(e[0], e[1], st_[0], st_[1], kind)
            prev = ends
            y = rowbottom + 34
        parts.insert(len(parts) - sum(1 for _ in []) , "")
        parts.append(f'<rect x="{pad}" y="{top}" width="{W-2*pad}" height="{y-top-10}" rx="6" fill="none" stroke="{C[kind][1]}" stroke-dasharray="5 4" stroke-width="1"/>')
        y += 14
    # dev strip
    top = y; parts.append(f'<text x="{pad+12}" y="{y+22}" class="h" fill="{C["dev"][1]}">{html.escape(DEV[0])}</text>'); y += 36
    if wide:
        gap = 16; columns = 3; avail = W - 2*pad - 24
        cw = (avail - (columns-1)*gap) / columns
        entries = [t.split(" — ") for t in DEV[1]]
        row_height = max(24 + 18*len(wrap(t, cw-20, F+1)) + 17*len(wrap(b, cw-20, F)) for t, b in entries)
        for start in range(0, len(entries), columns):
            row = entries[start:start+columns]
            x0 = pad + 12 + (avail - (len(row)*cw + (len(row)-1)*gap)) / 2
            for i, (t, b) in enumerate(row):
                box(x0+i*(cw+gap), cw, y, t, b, "dev", min_height=row_height)
            y += row_height + gap
        y += 14 - gap
    else:
        for t in DEV[1]: y += box(pad+12, W-2*pad-24, y, t.split(" — ")[0], t.split(" — ")[1], "dev") + 10
        y += 4
    legend = "Blue: live request · Teal: preparation · Purple: saved benchmark evaluation · Gray: development"
    for l in wrap(legend, W - 2*pad - 24, F): parts.append(f'<text x="{pad+12}" y="{y+12}" class="b">{html.escape(l)}</text>'); y += 17
    parts.append(f'<rect x="{pad}" y="{top}" width="{W-2*pad}" height="{y-top+10}" rx="6" fill="none" stroke="{C["dev"][1]}" stroke-dasharray="5 4"/>')
    H = y + 30
    defs = "".join(f'<marker id="a-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10z" fill="{v[1]}"/></marker>' for k, v in C.items())
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">
<title id="t">AI Shopping Assistant architecture (Personal Shopper app)</title>
<desc id="d">Three areas plus a development strip. Preparation: 20 guides are chunked by LlamaIndex (basic 128-token chunks with 16 overlap, or sentence nodes with a two-sentence window), embedded with pretrained BGE bge-small-en-v1.5 at 384 dimensions and stored as content indexes; 60 product descriptions get a separate BGE product index; 300 variant records go to SQLite. Live request: shopper, Pocket frontend, Streamlit and Python app, intent routing by Python or OpenAI structured intent, then two retrieval branches, run sequentially (content then product): at request time BGE embeds the resolved content or product query at 384 dimensions and LlamaIndex compares it against the matching persisted index; SQLite eligibility runs before product vector candidates; content returns max five candidates, joined by one batched OpenAI relevance call with Python ID verification; approved evidence goes to one grounded answer call with Python reference validation, otherwise an explicit no-match. Each answer writes one shared session record that feeds two live notebook-style views in the same Streamlit session: 01 Understand (resolved request, candidates, evidence, timing, tokens) and 02 Evaluate (automatic deterministic catalog, filter and source-reference checks, plus an optional explicit TruLens/OpenAI evaluation button outside the normal answer path). Saved benchmark evaluation: saved runs scored by Python checks, human review and a TruLens OpenAI judge, exported to JSON and Jupyter, published as static evidence. TruLens is not the live gate; outside the benchmark it evaluates a completed live response only when the shopper requests it. Development uses GitHub, Codespaces, pytest and Jupyter notebooks as reproducible artifacts, not a live chat server; the public assistant is hosted on Streamlit Community Cloud and embedded live in the Pocket page.</desc>
<defs>{defs}<style>text{{font-family:"Instrument Sans",system-ui,-apple-system,"Segoe UI",Arial,sans-serif;fill:#252522}}.t{{font-size:{F+1}px;font-weight:600}}.b{{font-size:{F}px;fill:#4a4740}}.h{{font-size:17px;font-weight:600}}.n{{font-style:italic;fill:#6b675e}}.note text.t{{font-size:12px;fill:#8a857a}}</style></defs>
<rect width="{W}" height="{H}" fill="#faf9f6"/>
{"".join(parts)}
</svg>'''
    open(out, "w").write(svg); print(out, W, H)
for _, _, _, rows in S:
    for i, r in list(enumerate(rows)):
        if isinstance(r[0], str) and r[0].startswith("note:") and r is not rows[-1]:
            pr = rows[i-1]; cols = pr[1] if pr[0] == "h" else pr
            cols[-1][-1] = cols[-1][-1][:2] + (r[0][5:],)
render(1000, True, "docs/architecture.svg")
render(400, False, "docs/architecture-mobile.svg")

