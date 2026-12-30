"""
05 - Render the two CMS report pages from the warehouse.
Output: report/cms_report.pdf, report/page1_spend.png, report/page2_billing.png
"""
import pathlib
import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch

ROOT = pathlib.Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "medicare.duckdb"
OUT = ROOT / "report"
OUT.mkdir(exist_ok=True)
NAVY, TEAL, AMBER, RED, GREY, LIGHT = "#12263A", "#1F7A8C", "#D98324", "#B3392B", "#6B7280", "#EEF2F5"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#CBD5DC",
                     "axes.labelcolor": NAVY, "text.color": NAVY, "xtick.color": GREY,
                     "ytick.color": GREY, "axes.titlesize": 11, "axes.titleweight": "bold",
                     "figure.facecolor": "white"})


def q(con, sql):
    return con.execute(sql).df()


def kpi(ax, value, label, sub=""):
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.02, 0.06), 0.96, 0.88, boxstyle="round,pad=0.02,rounding_size=0.06",
                                linewidth=0, facecolor=LIGHT, transform=ax.transAxes))
    ax.text(0.5, 0.58, value, ha="center", va="center", fontsize=21, fontweight="bold", transform=ax.transAxes)
    ax.text(0.5, 0.27, label, ha="center", va="center", fontsize=9.5, color=GREY, transform=ax.transAxes)
    if sub:
        ax.text(0.5, 0.12, sub, ha="center", va="center", fontsize=8, color=TEAL, transform=ax.transAxes)


def header(fig, title, subtitle, right):
    fig.text(0.035, 0.955, title, fontsize=19, fontweight="bold")
    fig.text(0.035, 0.925, subtitle, fontsize=10, color=GREY)
    fig.text(0.965, 0.955, right, fontsize=9, color=GREY, ha="right")
    fig.lines.append(plt.Line2D([0.035, 0.965], [0.912, 0.912], color="#CBD5DC", lw=0.8,
                                transform=fig.transFigure))


def page1(con):
    fig = plt.figure(figsize=(16.5, 11.7))
    header(fig, "Medicare inpatient spend",
           "2.1 million hospital-DRG records from 3,507 hospitals, discharge years 2013-2024",
           "CMS Medicare Inpatient Hospitals by Provider and Service | data.cms.gov")
    k = q(con, """SELECT sum(discharges) FILTER (WHERE year=2024) AS d24,
                         sum(total_medicare_payment) FILTER (WHERE year=2024)/1e9 AS pay24,
                         sum(total_charge) FILTER (WHERE year=2024)/1e9 AS chg24,
                         sum(total_charge) FILTER (WHERE year=2024)/sum(total_medicare_payment) FILTER (WHERE year=2024) AS markup,
                         count(DISTINCT provider_ccn) FILTER (WHERE year=2024) AS hospitals
                  FROM warehouse.v_drg""").iloc[0]
    cards = [(f"{k.d24/1e6:.1f}m", "discharges in 2024", "fee-for-service Medicare"),
             (f"${k.pay24:.0f}bn", "Medicare payment", "2024, inpatient"),
             (f"${k.chg24:.0f}bn", "billed charges", "what hospitals asked for"),
             (f"{k.markup:.2f}x", "charge to payment", "billed per $1 paid"),
             (f"{k.hospitals:,}", "hospitals", "reporting in 2024")]
    for i, (v, l, s) in enumerate(cards):
        kpi(fig.add_axes([0.035 + i * 0.188, 0.80, 0.172, 0.09]), v, l, s)

    t = q(con, """SELECT year, sum(discharges) AS discharges,
                         sum(total_medicare_payment)/1e9 AS pay,
                         sum(total_charge)/sum(total_medicare_payment) AS markup
                  FROM warehouse.v_drg GROUP BY 1 ORDER BY 1""")
    ax = fig.add_axes([0.06, 0.52, 0.40, 0.22])
    ax.bar(t.year, t.discharges / 1e6, color=TEAL, width=0.7)
    ax.set_title("Inpatient discharges per year (millions)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#E5EAEE", lw=0.7); ax.set_axisbelow(True)

    ax = fig.add_axes([0.55, 0.52, 0.40, 0.22])
    ax.plot(t.year, t.markup, color=RED, marker="o", lw=2)
    ax.set_title("Billed charges per $1 of Medicare payment")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#E5EAEE", lw=0.7); ax.set_axisbelow(True)
    for x, y in zip(t.year, t.markup):
        ax.annotate(f"{y:.2f}", (x, y), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7.5, color=RED)

    top = q(con, """SELECT drg_code, drg_desc, sum(total_medicare_payment)/1e9 AS pay
                    FROM warehouse.v_drg WHERE year=2024 GROUP BY 1,2 ORDER BY pay DESC LIMIT 10""")
    ax = fig.add_axes([0.06, 0.20, 0.52, 0.22])
    labels = [f"{r.drg_code} {r.drg_desc[:38].title()}" for _, r in top.iterrows()]
    ax.barh(labels[::-1], top.pay[::-1], color=TEAL)
    ax.set_title("Top 10 DRGs by Medicare payment, 2024 ($bn)")
    ax.tick_params(labelsize=7.5)
    ax.spines[["top", "right"]].set_visible(False)

    st = q(con, """SELECT state, sum(total_charge)/sum(total_medicare_payment) AS markup,
                          sum(total_medicare_payment)/1e9 AS pay
                   FROM warehouse.v_drg WHERE year=2024 GROUP BY 1
                   HAVING sum(total_medicare_payment) > 1e9 ORDER BY markup DESC LIMIT 10""")
    ax = fig.add_axes([0.65, 0.20, 0.30, 0.22])
    ax.barh(st.state[::-1], st.markup[::-1], color=AMBER)
    ax.set_title("Charge-to-payment by state, 2024")
    ax.tick_params(labelsize=8)
    ax.spines[["top", "right"]].set_visible(False)

    fig.text(0.035, 0.035,
             "Fee-for-service Medicare only: as Medicare Advantage enrolment grew, FFS discharges fell, "
             "so the volume decline is not the same as total inpatient activity falling.",
             fontsize=8, color=GREY)
    return fig


def short_name(name: str, limit: int = 26) -> str:
    """Trim a hospital name at a word boundary, dropping generic suffixes first."""
    for suffix in (" Medical Center", " Regional Medical Center", " Hospital Medical Center",
                   " Medical Center -", " Hospital", " Healthcare", " Health System",
                   " Regional Hospital", " Center"):
        name = name.replace(suffix, "")
    if len(name) <= limit:
        return name
    cut = name[:limit].rsplit(" ", 1)[0]
    return cut if len(cut) > 8 else name[:limit]


def page2(con):
    fig = plt.figure(figsize=(16.5, 11.7))
    header(fig, "Who bills what",
           "Billing markup, concentration and case severity in the 2024 discharge year",
           "CMS Medicare Inpatient Hospitals by Provider and Service | data.cms.gov")

    # --- top-left: hospitals with the highest markup (labels outside, room to breathe)
    m = q(con, """SELECT provider_name, state,
                         sum(total_charge)/sum(total_medicare_payment) AS markup
                  FROM warehouse.v_drg WHERE year=2024 GROUP BY 1,2
                  HAVING sum(discharges) >= 1000 ORDER BY markup DESC LIMIT 10""")
    ax = fig.add_axes([0.31, 0.50, 0.35, 0.33])
    labels = [f"{short_name(r.provider_name)} ({r.state})" for _, r in m.iterrows()]
    ax.barh(labels[::-1], m.markup[::-1], color=RED, height=0.65)
    ax.set_xlim(0, m.markup.max() * 1.22)
    ax.set_title("Highest charge-to-payment ratios, 2024", pad=12, loc="left")
    ax.tick_params(axis="y", labelsize=8)
    ax.tick_params(axis="x", labelsize=8)
    for i, v in enumerate(m.markup[::-1]):
        ax.text(v + m.markup.max() * 0.02, i, f"{v:.1f}x", va="center", fontsize=8.5)
    ax.spines[["top", "right"]].set_visible(False)
    fig.text(0.31, 0.845, "hospitals with 1,000+ discharges", fontsize=8, color=GREY)

    # --- top-right: payment per discharge by severity (title clear of the labels)
    sev = q(con, """SELECT severity, sum(discharges) AS d,
                           sum(total_medicare_payment)/sum(discharges) AS pay,
                           sum(total_charge)/sum(total_medicare_payment) AS markup
                    FROM warehouse.v_drg WHERE year=2024 GROUP BY 1 ORDER BY pay DESC""")
    ax = fig.add_axes([0.735, 0.50, 0.235, 0.33])
    ax.bar(sev.severity, sev.pay, color=TEAL, width=0.55)
    ax.set_ylim(0, sev.pay.max() * 1.30)
    ax.set_title("Payment per discharge by severity", pad=14, loc="left")
    ax.set_ylabel("$ per discharge", fontsize=8.5)
    ax.tick_params(axis="x", labelsize=8)
    ax.tick_params(axis="y", labelsize=8)
    for i, r in sev.iterrows():
        ax.text(i, r.pay + sev.pay.max() * 0.04, f"${r.pay:,.0f}", ha="center", fontsize=8.5, fontweight="bold")
        ax.text(i, r.pay * 0.5, f"{r.markup:.2f}x", ha="center", fontsize=8, color="white", fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)

    # --- bottom-left: urban vs rural
    ur = q(con, """SELECT urban_rural, sum(total_medicare_payment)/sum(discharges) AS pay,
                          sum(total_charge)/sum(total_medicare_payment) AS markup
                   FROM warehouse.v_drg WHERE year=2024 GROUP BY 1 ORDER BY pay DESC""")
    ax = fig.add_axes([0.08, 0.08, 0.17, 0.33])
    ax.bar(ur.urban_rural, ur.pay, color=[TEAL, AMBER], width=0.5)
    ax.set_ylim(0, ur.pay.max() * 1.30)
    ax.set_title("Payment per discharge:\nurban vs rural", pad=12, loc="left", fontsize=10)
    ax.tick_params(labelsize=8.5)
    for i, r in ur.iterrows():
        ax.text(i, r.pay + ur.pay.max() * 0.04, f"${r.pay:,.0f}", ha="center", fontsize=9, fontweight="bold")
        ax.text(i, r.pay * 0.5, f"{r.markup:.2f}x", ha="center", fontsize=8.5, color="white", fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)

    # --- bottom-middle: concentration
    conc = q(con, """WITH p AS (SELECT provider_ccn, sum(total_medicare_payment) AS pay
                                FROM warehouse.v_drg WHERE year=2024 GROUP BY 1),
                          r AS (SELECT pay, ntile(100) OVER (ORDER BY pay DESC) AS b FROM p)
                     SELECT 'top 1%' AS seg, sum(CASE WHEN b=1 THEN pay END)/sum(pay)*100 AS share FROM r
                     UNION ALL SELECT 'top 5%', sum(CASE WHEN b<=5 THEN pay END)/sum(pay)*100 FROM r
                     UNION ALL SELECT 'top 10%', sum(CASE WHEN b<=10 THEN pay END)/sum(pay)*100 FROM r""")
    ax = fig.add_axes([0.315, 0.08, 0.185, 0.33])
    ax.bar(conc.seg, conc.share, color=TEAL, width=0.5)
    ax.set_ylim(0, 65)
    ax.set_title("Share of Medicare spend\nby hospital size", pad=12, loc="left", fontsize=10)
    for i, v in enumerate(conc.share):
        ax.text(i, v + 1.5, f"{v:.1f}%", ha="center", fontsize=9, fontweight="bold")
    ax.tick_params(labelsize=8.5)
    ax.spines[["top", "right"]].set_visible(False)

    # --- bottom-right: highest-markup DRGs, labels outside with a wide left margin
    dg = q(con, """SELECT drg_code, drg_desc, sum(discharges) AS d,
                          sum(total_charge)/sum(total_medicare_payment) AS markup
                   FROM warehouse.v_drg WHERE year=2024 GROUP BY 1,2
                   HAVING sum(discharges) >= 10000 ORDER BY markup DESC LIMIT 8""")
    ax = fig.add_axes([0.725, 0.08, 0.245, 0.33])
    short = {"TRANSIENT ISCHEMIA WITHOUT THROMBOLYTIC": "Transient ischemia",
             "PERCUTANEOUS CARDIOVASCULAR PROCEDURES WITH INTRALUMINAL DEVICE WITHOUT MCC": "PCI with device, no MCC",
             "CARDIAC ARRHYTHMIA AND CONDUCTION DISORDERS WITHOUT CC/MCC": "Arrhythmia, no CC/MCC",
             "CIRCULATORY DISORDERS EXCEPT AMI, WITH CARDIAC CATHETERIZATION WITHOUT MCC": "Circulatory, with cath",
             "CHEST PAIN": "Chest pain", "HYPERTENSION WITHOUT MCC": "Hypertension",
             "LAPAROSCOPIC CHOLECYSTECTOMY WITHOUT C.D.E. WITH CC": "Lap. cholecystectomy",
             "ACUTE MYOCARDIAL INFARCTION, DISCHARGED ALIVE WITH CC": "AMI, with CC",
             "INTRACRANIAL HEMORRHAGE OR CEREBRAL INFARCTION WITH CC OR TPA IN 24 HOURS": "Stroke / ICH, with CC",
             "PERCUTANEOUS CARDIOVASCULAR PROCEDURES WITH INTRALUMINAL DEVICE WITH MCC OR 4+ ARTERIES/": "PCI with MCC",
             "ESOPHAGITIS, GASTROENTERITIS AND MISCELLANEOUS DIGESTIVE DISORDERS WITHOUT MCC": "GI disorders",
             "FRACTURES OF HIP AND PELVIS WITHOUT MCC": "Hip/pelvis fracture"}
    labels = [short.get(r.drg_desc, r.drg_desc.title()[:24]) for _, r in dg.iterrows()]
    ax.barh(labels[::-1], dg.markup[::-1], color=AMBER, height=0.62)
    ax.set_xlim(0, dg.markup.max() * 1.20)
    ax.set_title("Highest-markup DRGs (10k+ discharges)", pad=12, loc="left", fontsize=10)
    ax.tick_params(axis="y", labelsize=8)
    ax.tick_params(axis="x", labelsize=8)
    for i, v in enumerate(dg.markup[::-1]):
        ax.text(v + dg.markup.max() * 0.02, i, f"{v:.1f}x", va="center", fontsize=8.5)
    ax.spines[["top", "right"]].set_visible(False)

    fig.text(0.035, 0.035,
             "Markup = average submitted covered charge / average Medicare payment. It measures what hospitals ask for, "
             "not what they collect: Medicare pays a fixed DRG rate, so a high markup is a pricing posture, not revenue.",
             fontsize=8, color=GREY)
    return fig


def main() -> None:
    con = duckdb.connect(str(DB), read_only=True)
    f1, f2 = page1(con), page2(con)
    f1.savefig(OUT / "page1_spend.png", dpi=150, bbox_inches="tight")
    f2.savefig(OUT / "page2_billing.png", dpi=150, bbox_inches="tight")
    with PdfPages(OUT / "cms_report.pdf") as pdf:
        for f in (f1, f2):
            pdf.savefig(f, bbox_inches="tight")
    print("wrote report/cms_report.pdf and the two page PNGs")


if __name__ == "__main__":
    main()
