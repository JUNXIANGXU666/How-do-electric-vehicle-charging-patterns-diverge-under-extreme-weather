"""Draw the three study questions and their units of analysis."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
from matplotlib.patches import FancyArrowPatch, Rectangle

available = {f.name for f in fontManager.ttflist}
plt.rcParams["font.family"] = next(
    name for name in ("Arial", "Liberation Sans", "DejaVu Sans") if name in available
)
plt.rcParams["pdf.fonttype"] = 42

EDGE = "#5a5a5a"
TEXT = "#1a1a1a"
SUB = "#454545"
ARROW = "#3a3a3a"
RQ_FILL = "#efefef"
LW = 0.8

FIG_W, FIG_H = 7.0, 2.4
fig = plt.figure(figsize=(FIG_W, FIG_H))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, FIG_W)
ax.set_ylim(0, FIG_H)
ax.axis("off")

x_data, w_data = 0.10, 1.90
x_unit, w_unit = 2.55, 1.70
x_rq, w_rq = 4.80, 2.10
gap_pad = 0.06

box_h, row_gap, y_bottom = 0.50, 0.18, 0.10
rows = [y_bottom + (2 - i) * (box_h + row_gap) for i in range(3)]
centres = [y + box_h / 2 for y in rows]
top = rows[0] + box_h


def box(x, y, w, h, fill="white"):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fill, edgecolor=EDGE, linewidth=LW))


def label(xc, yc, title, sub, dy=0.085):
    ax.text(
        xc, yc + dy, title, ha="center", va="center", fontsize=8.5, fontweight="bold", color=TEXT
    )
    ax.text(xc, yc - dy, sub, ha="center", va="center", fontsize=7.5, color=SUB)


def arrow(x0, x1, y):
    ax.add_patch(
        FancyArrowPatch(
            (x0, y),
            (x1, y),
            arrowstyle="-|>",
            mutation_scale=9,
            linewidth=LW,
            color=ARROW,
            shrinkA=0,
            shrinkB=0,
        )
    )


for xc, text in [
    (x_data + w_data / 2, "Data"),
    (x_unit + w_unit / 2, "Unit of analysis"),
    (x_rq + w_rq / 2, "Research question"),
]:
    ax.text(xc, top + 0.2, text, ha="center", va="center", fontsize=8.5, color=SUB)

box(x_data, y_bottom, w_data, top - y_bottom)
data_items = [
    ("Session records", "626,305 effective sessions"),
    ("Weather and warnings", "Temperature, rainfall, warning times"),
    ("Calendar and tariffs", "Holidays, peak periods"),
]
mid = (y_bottom + top) / 2
for k, (t, s) in enumerate(data_items):
    label(x_data + w_data / 2, mid + (1 - k) * 0.43, t, s)

units = [
    ("Daily panel", "Eight stations"),
    ("Hourly panel", "Eight stations"),
    ("Feasible sessions", "Seven stations"),
]
questions = [
    ("RQ1  Extreme heat", "Decomposition of daily energy"),
    ("RQ2  Warnings", "Phase comparisons with rainstorms"),
    ("RQ3  Tariff periods", "Bounds within each connection"),
]

for y, yc, (ut, us), (qt, qs) in zip(rows, centres, units, questions):
    box(x_unit, y, w_unit, box_h)
    label(x_unit + w_unit / 2, yc, ut, us)
    box(x_rq, y, w_rq, box_h, fill=RQ_FILL)
    label(x_rq + w_rq / 2, yc, qt, qs)
    arrow(x_data + w_data + gap_pad, x_unit - gap_pad, yc)
    arrow(x_unit + w_unit + gap_pad, x_rq - gap_pad, yc)

fig.savefig("Figure_2.pdf", metadata={"Creator": None, "Producer": None, "CreationDate": None})
fig.savefig("Figure_2.png", dpi=220)
plt.close(fig)
