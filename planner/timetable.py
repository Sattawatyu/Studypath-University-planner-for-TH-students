"""Weekly timetable rendered as an HTML grid (one column per day, blocks positioned by time)."""
from html import escape

from .db import DAYS, to_min

PALETTE = ["#2563eb", "#059669", "#d97706", "#db2777", "#7c3aed", "#0891b2", "#dc2626", "#4d7c0f"]


def grid(rows, day_labels, clash_ids=(), dark=False):
    rows = [r for r in rows if r["day_of_week"] in DAYS and to_min(r["start_time"]) is not None
            and to_min(r["end_time"]) is not None]
    if not rows:
        return ""
    used = [d for d in DAYS if d in {r["day_of_week"] for r in rows} or d in DAYS[:5]]
    start = min(to_min(r["start_time"]) for r in rows) // 60 * 60
    end = -(-max(to_min(r["end_time"]) for r in rows) // 60) * 60
    px = 0.9                                                   # pixels per minute
    height = int((end - start) * px)
    colour = {}
    hours = "".join(f'<div class="h" style="top:{int((m - start) * px)}px">{m // 60:02d}:00</div>'
                    for m in range(start, end + 1, 60))
    lines = "".join(f'<div class="l" style="top:{int((m - start) * px)}px"></div>' for m in range(start, end + 1, 60))
    cols = []
    for d in used:
        blocks = []
        for r in rows:
            if r["day_of_week"] != d:
                continue
            c = colour.setdefault(r["course_code"], PALETTE[len(colour) % len(PALETTE)])
            top = int((to_min(r["start_time"]) - start) * px)
            h = int((to_min(r["end_time"]) - to_min(r["start_time"])) * px)
            warn = " clash" if r.get("plan_id") in clash_ids else ""
            room = f'<div class="r">{escape(r["building"])}</div>' if r.get("building") else ""
            blocks.append(f'<div class="b{warn}" style="top:{top}px;height:{h - 3}px;--c:{c}">'
                          f'<div class="c">{escape(r["course_code"])}</div><div class="n">{escape(r["course_name"])}</div>'
                          f'<div class="t">{escape(r["start_time"])}–{escape(r["end_time"])}</div>{room}</div>')
        cols.append(f'<div class="d"><div class="dh">{escape(day_labels[d])}</div>'
                    f'<div class="dc" style="height:{height}px">{lines}{"".join(blocks)}</div></div>')
    bg, line, head, sub, ink, mix = (("#12151c", "#232834", "#cbd5e1", "#94a3b8", "#e5e7eb", "#161a22") if dark else
                                     ("#f8f9fb", "#e5e7eb", "#334155", "#64748b", "#0f172a", "white"))
    return f"""<style>
.tt{{display:flex;gap:6px;font-family:inherit;font-size:12px;overflow-x:auto}}
.tt .ax{{position:relative;width:44px;flex:none;margin-top:30px;height:{height}px;color:{sub}}}
.tt .h{{position:absolute;transform:translateY(-50%)}}
.tt .d{{flex:1;min-width:110px}}
.tt .dh{{height:30px;line-height:30px;text-align:center;font-weight:600;color:{head}}}
.tt .dc{{position:relative;background:{bg};border-radius:10px}}
.tt .l{{position:absolute;left:0;right:0;border-top:1px dashed {line}}}
.tt .b{{position:absolute;left:3px;right:3px;border-radius:8px;padding:4px 7px;overflow:hidden;
        background:color-mix(in srgb,var(--c) 18%,{mix});border-left:3px solid var(--c);color:{ink}}}
.tt .b.clash{{outline:2px solid #dc2626}}
.tt .c{{font-weight:700;color:var(--c)}} .tt .n{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.tt .t,.tt .r{{color:{sub}}}
</style><div class="tt"><div class="ax">{hours}</div>{"".join(cols)}</div>"""
