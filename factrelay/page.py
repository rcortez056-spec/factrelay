"""One static HTML file that shows every saved handoff with its grades. No scripts."""

from __future__ import annotations

from html import escape

from .analysis import Report
from .cases import Suite
from .grade import passed
from .runner import Reply

_STYLE = """
:root{color-scheme:light dark;--line:#d0d7de;--ok:#1a7f37;--bad:#cf222e;--soft:#f6f8fa}
@media (prefers-color-scheme:dark){:root{--line:#30363d;--ok:#3fb950;--bad:#f85149;--soft:#161b22}}
body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:0 auto;padding:1rem}
table{border-collapse:collapse;width:100%}td,th{border:1px solid var(--line);padding:.3rem .5rem;text-align:left}
.scroll{overflow-x:auto}.ok{color:var(--ok);font-weight:600}.bad{color:var(--bad);font-weight:600}
pre{background:var(--soft);padding:.6rem;white-space:pre-wrap;overflow-wrap:anywhere}
details{border:1px solid var(--line);border-radius:6px;padding:.4rem .7rem;margin:.4rem 0}
"""


def _mark(ok: bool, text: str) -> str:
    return '<span class="%s">%s</span>' % ("ok" if ok else "bad", escape(text))


def render(suite: Suite, replies: dict[str, list[Reply]], report: Report,
           allow_unlinked: bool = False, note: str = "") -> str:
    out = ["<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1">',
           "<title>factrelay: %s</title><style>%s</style></head><body>" % (escape(suite.name), _STYLE),
           "<h1>factrelay: %s</h1>" % escape(suite.name)]
    if note:
        out.append("<p><strong>%s</strong></p>" % escape(note))
    out.append("<p>Result: %s</p>" % _mark(report.exit_code == 0, report.verdict))
    out.append('<div class="scroll"><table><tr><th>Case</th><th>Fact</th><th>Expected</th>'
               "<th>Kept</th><th>Range</th><th>Verdict</th></tr>")
    for r in report.facts:
        out.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%d/%d</td><td>%.1f-%.1f%%</td><td>%s</td></tr>"
                   % (escape(r.case), escape(r.fact), escape(r.value), r.kept, r.runs,
                      r.low * 100, r.high * 100, _mark(r.verdict == "SOLID", r.verdict)))
    out.append("</table></div>")
    for case in suite.cases:
        out.append("<h2>%s</h2><p>Source handed to the agent:</p><pre>%s</pre>"
                   % (escape(case.id), escape(case.source)))
        for number, (reply, row) in enumerate(zip(replies[case.id], report.grades[case.id]), 1):
            bad = sum(not passed(g.verdict, allow_unlinked) for g in row.values())
            out.append("<details><summary>Run %d: %s</summary><pre>%s</pre><ul>"
                       % (number, _mark(not bad, "all kept" if not bad else "%d not kept" % bad),
                          escape(reply.error or reply.output)))
            for fid, g in row.items():
                extra = " ".join(x for x in (g.found if g.verdict != "KEPT" else "",
                                             "(%s)" % g.note if g.note else "") if x)
                out.append("<li>%s: %s %s</li>"
                           % (escape(fid), _mark(passed(g.verdict, allow_unlinked), g.verdict), escape(extra)))
            out.append("</ul></details>")
    out.append("</body></html>")
    page = "\n".join(out) + "\n"
    return page.encode("utf-8", "replace").decode("utf-8")
