import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(12, 7.2))
ax.set_xlim(0, 12); ax.set_ylim(0, 7.3); ax.axis("off")

def box(x, y, w, h, title, sub, fc):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.12", fc=fc, ec="#333", lw=1.2))
    ax.text(x + w/2, y + h*0.66, title, ha="center", va="center", fontsize=10.5, fontweight="bold")
    ax.text(x + w/2, y + h*0.30, sub, ha="center", va="center", fontsize=8)

def arrow(p, q, label=None, color="#333", style="-|>"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=14, color=color, lw=1.4))
    if label:
        ax.text((p[0]+q[0])/2, (p[1]+q[1])/2 + 0.14, label, ha="center", fontsize=8, color=color)

ax.text(6, 7.0, "Hospital Patient Intake & Department Routing Assistant  (routing with RAG)", ha="center", fontsize=13, fontweight="bold")
box(0.2, 4.3, 1.9, 1.0, "Patient", "free-text message", "#f2f2f2")
box(2.7, 4.3, 2.0, 1.0, "Intake Agent", "record + returning-\npatient memory check", "#dbeafe")
box(5.3, 4.3, 2.0, 1.0, "Safety Gate", "urgent signs?\n(runs first)", "#fecaca")
box(8.0, 4.3, 2.0, 1.0, "Triage Router", "concern -> department\n(never a disease)", "#fde68a")
box(5.3, 5.9, 2.0, 0.85, "URGENT: STOP", "advise in-person care / 112", "#fca5a5")

box(8.0, 2.1, 2.0, 1.0, "Information Agent", "RAG: instructions +\nwhat to bring", "#bbf7d0")
box(5.3, 2.1, 2.0, 1.0, "Appointment Agent", "offer open slot for\nrouted department", "#e9d5ff")
box(2.7, 2.1, 2.0, 1.0, "Safety Gate (final)", "disclaimer + no disease\nnames", "#fecaca")
box(0.2, 2.1, 1.9, 1.0, "Output", "department, instructions,\nslot  OR  urgent advisory", "#f2f2f2")

box(8.0, 0.3, 2.0, 1.0, "Hospital docs", "7 markdown files (RAG)", "#ecfccb")
box(5.3, 0.3, 2.0, 1.0, "Slots + memory", "slot calendar +\nreturning-patient records", "#f3e8ff")
box(0.2, 0.3, 4.5, 1.0, "Shared CaseState + run log", "one shared object for all agents; every tool call\nis written to an append-only, hash-chained log", "#e5e7eb")

arrow((2.1, 4.8), (2.7, 4.8)); arrow((4.7, 4.8), (5.3, 4.8)); arrow((7.3, 4.8), (8.0, 4.8), "safe")
arrow((6.3, 5.3), (6.3, 5.9), None, color="#b91c1c"); ax.text(6.45, 5.55, "urgent", fontsize=8, color="#b91c1c")
arrow((9.0, 4.3), (9.0, 3.1)); ax.text(9.15, 3.65, "route", fontsize=8)
arrow((8.0, 2.6), (7.3, 2.6)); arrow((5.3, 2.6), (4.7, 2.6)); arrow((2.7, 2.6), (2.1, 2.6))
arrow((9.0, 1.3), (9.0, 2.1), style="<|-|>"); arrow((6.3, 1.3), (6.3, 2.1), style="<|-|>")
ax.text(11.1, 2.6, "Why this fits:\nthe Router picks ONE route;\nonly that route's documents\nand slots are then used.\nThe Safety Gate sits before\nand after the route.", fontsize=7.5, ha="center", va="center",
        bbox=dict(boxstyle="round", fc="#fffbe6", ec="#999"))
plt.savefig("docs/architecture.png", dpi=170, bbox_inches="tight", facecolor="white")
