import matplotlib as mpl
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# ── Palette (light theme) ──────────────────────────────────────────────────────
BG = "#F7F8FA"
PANEL = "#FFFFFF"
BORDER = "#DDE1E7"
TEXT_PRI = "#1A1D23"
TEXT_SEC = "#6B7280"
ACCENT_CPU = "#2563EB"  # strong blue
ACCENT_MEM = "#D97706"  # amber
ACCENT_GPU = "#16A34A"  # strong green
ACCENT_WARN = "#DC2626"  # red  (total reference line)
WEEKEND_BG = "#E8EDF5"  # muted blue-grey for weekend columns
WEEKEND_LN = "#B0BDD6"  # weekend column border
GRID_COLOR = "#E5E7EB"

mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "text.color": TEXT_PRI,
        "axes.facecolor": PANEL,
        "axes.edgecolor": BORDER,
        "axes.labelcolor": TEXT_SEC,
        "axes.titlecolor": TEXT_PRI,
        "xtick.color": TEXT_SEC,
        "ytick.color": TEXT_SEC,
        "grid.color": GRID_COLOR,
        "grid.linewidth": 0.7,
        "figure.facecolor": BG,
        "savefig.facecolor": BG,
    }
)


def pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def add_card(
    fig,
    left: float,
    bottom: float,
    width: float,
    height: float,
    label: str,
    value: str,
    color: str,
):
    """Add a compact KPI card in figure coordinates."""
    ax = fig.add_axes([left, bottom, width, height])
    ax.set_facecolor(PANEL)
    ax.axis("off")
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_edgecolor(BORDER)
        spine.set_linewidth(0.8)
    ax.add_patch(
        mpl.patches.Rectangle(
            (0, 0), 0.018, 1, transform=ax.transAxes, color=color, clip_on=False
        )
    )
    ax.text(
        0.08,
        0.68,
        value,
        transform=ax.transAxes,
        fontsize=15,
        fontweight="bold",
        color=TEXT_PRI,
        va="center",
    )
    ax.text(
        0.08,
        0.25,
        label.upper(),
        transform=ax.transAxes,
        fontsize=7.5,
        fontweight="bold",
        color=TEXT_SEC,
        va="center",
    )


def draw_hbar(ax, names, values, total_val, color: str, title: str):
    """Horizontal bar chart."""
    n = len(names)
    y = np.arange(n)
    pct_vals = [v * 100 for v in values]

    # alternating row backgrounds
    for i in range(n):
        ax.axhspan(i - 0.45, i + 0.45, color=BG, zorder=0)

    bars = ax.barh(
        y, pct_vals, height=0.52, color=color, alpha=0.80, linewidth=0, zorder=2
    )

    # total reference line; keep the label above the plot so it cannot cover bars.
    total_pct = total_val * 100
    ax.axvline(
        total_pct, color=ACCENT_WARN, lw=2.0, linestyle="--", alpha=0.95, zorder=5
    )
    ax.text(
        total_pct,
        1.02,
        f"Overall {pct(total_val)}",
        transform=ax.get_xaxis_transform(),
        va="bottom",
        ha="center",
        fontsize=8,
        fontweight="bold",
        color=ACCENT_WARN,
        bbox={
            "boxstyle": "round,pad=0.22",
            "facecolor": PANEL,
            "edgecolor": ACCENT_WARN,
            "linewidth": 0.8,
        },
        clip_on=False,
        zorder=6,
    )

    # value labels
    for bar, val in zip(bars, values):
        ax.text(
            min(bar.get_width() + 0.9, 108),
            bar.get_y() + bar.get_height() / 2,
            pct(val),
            va="center",
            ha="left" if bar.get_width() < 104 else "right",
            fontsize=8,
            color=TEXT_PRI,
            fontweight="bold",
        )

    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=9)
    # The shared legend occupies the space below these panels; percentage ticks
    # already make the x-axis meaning clear.
    ax.set_xlabel("")
    ax.set_xlim(0, 112)
    ax.xaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda x, _: f"{x:.0f}%"))
    ax.set_title(
        title, fontsize=10, fontweight="bold", pad=18, loc="left", color=TEXT_PRI
    )
    ax.grid(axis="x", visible=True, zorder=1)
    ax.tick_params(axis="both", length=0)
    for spine in ax.spines.values():
        spine.set_edgecolor(BORDER)


def draw_partition_bar_ts(
    ax,
    ts: pd.DataFrame,
    partition: str,
    all_dates: list[pd.Timestamp],
    show_legend: bool,
):
    """
    Grouped bar chart: CPU, RAM, and GPU bars per day for one partition.
    Weekend days get a clearly shaded background column.
    """
    ts_partition = ts[ts["partition"] == partition]
    cpu = ts_partition[ts_partition["Ressource"] == "CPU"].set_index("date")["load"]
    mem = ts_partition[ts_partition["Ressource"] == "RAM"].set_index("date")["load"]
    gpu = ts_partition[ts_partition["Ressource"] == "GPU"].set_index("date")["load"]

    cpu = cpu.reindex(all_dates).fillna(0)
    mem = mem.reindex(all_dates).fillna(0)
    gpu = gpu.reindex(all_dates).fillna(0)
    xdates = pd.to_datetime(all_dates)
    x = np.arange(len(xdates))
    w = 0.26  # width of each bar

    # ── Weekend shading (behind bars) ─────────────────────────────────────────
    for i, d in enumerate(xdates):
        if d.weekday() >= 5:
            ax.axvspan(
                i - 0.5, i + 0.5, color=WEEKEND_BG, alpha=0.55, zorder=0, linewidth=0
            )

    ax.grid(axis="y", visible=True, zorder=2)

    # ── CPU bars ───────────────────────────────────────────────────────────────
    ax.bar(
        x - w,
        cpu * 100,
        width=w,
        color=ACCENT_CPU,
        alpha=0.80,
        linewidth=0,
        zorder=3,
        label="CPU",
    )

    # ── RAM bars ───────────────────────────────────────────────────────────────
    ax.bar(
        x,
        mem * 100,
        width=w,
        color=ACCENT_MEM,
        alpha=0.80,
        linewidth=0,
        zorder=3,
        label="RAM",
    )

    # ── GPU bars ───────────────────────────────────────────────────────────────
    ax.bar(
        x + w,
        gpu * 100,
        width=w,
        color=ACCENT_GPU,
        alpha=0.80,
        linewidth=0,
        zorder=3,
        label="GPU",
    )

    for values, color in (
        (cpu, ACCENT_CPU),
        (mem, ACCENT_MEM),
        (gpu, ACCENT_GPU),
    ):
        ax.axhline(
            values.mean() * 100,
            color=color,
            lw=1.2,
            linestyle="--",
            alpha=0.9,
            zorder=4,
        )

    # ── Axes formatting ────────────────────────────────────────────────────────
    ax.set_xlim(-0.7, len(x) - 0.3)
    ax.set_ylim(0, 108)
    tick_step = max(1, int(np.ceil(len(xdates) / 12)))
    tick_positions = x[::tick_step]
    ax.set_xticks(tick_positions)
    ax.set_xticklabels(
        [xdates[i].strftime("%b %d") for i in tick_positions],
        rotation=30,
        ha="right",
        fontsize=7.5,
    )
    ax.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.set_ylabel("Utilization", fontsize=8, labelpad=5)
    ax.set_title(
        f"{partition} — daily load",
        fontsize=10,
        fontweight="bold",
        pad=10,
        loc="left",
        color=TEXT_PRI,
    )
    ax.tick_params(axis="both", length=0)
    for spine in ax.spines.values():
        spine.set_edgecolor(BORDER)

    # The common legend is placed once below the KPI/findings area.


def build_report(
    cpu_df: pd.DataFrame,
    mem_df: pd.DataFrame,
    gpu_df: pd.DataFrame,
    ts_df: pd.DataFrame,
    output_path: str,
):
    title = "Cluster Usage Report"

    start_date = ts_df["date"].min()
    end_date = ts_df["date"].max()
    period = start_date.strftime("%B %d %Y") + " - " + end_date.strftime("%B %d %Y")

    cpu_total = float(cpu_df[cpu_df["partition"] == "total"]["load"].iloc[0])
    mem_total = float(mem_df[mem_df["partition"] == "total"]["load"].iloc[0])
    gpu_total = float(gpu_df[gpu_df["GPU"] == "total"]["load"].iloc[0])
    cpu_parts = cpu_df[cpu_df["partition"] != "total"]
    mem_parts = mem_df[mem_df["partition"] != "total"]
    gpu_types = gpu_df[gpu_df["GPU"] != "total"]

    fig = plt.figure(figsize=(13, 9.5))
    fig.patch.set_facecolor(BG)

    # ── Header ────────────────────────────────────────────────────────────────
    hax = fig.add_axes([0, 0.915, 1, 0.085])  # type: ignore
    hax.set_facecolor(PANEL)
    hax.axis("off")
    hax.add_patch(
        mpl.patches.Rectangle(
            (0, 0),
            0.004,
            1,
            transform=hax.transAxes,
            color=ACCENT_CPU,
            zorder=10,
            clip_on=False,
        )
    )
    hax.text(
        0.014,
        0.62,
        title,
        transform=hax.transAxes,
        fontsize=17,
        fontweight="bold",
        color=TEXT_PRI,
        va="center",
    )
    hax.text(
        0.014,
        0.20,
        period,
        transform=hax.transAxes,
        fontsize=9.5,
        color=TEXT_SEC,
        va="center",
    )
    hax.text(
        0.993,
        0.5,
        "Swift",
        transform=hax.transAxes,
        fontsize=8.5,
        color=TEXT_SEC,
        va="center",
        ha="right",
        alpha=0.55,
    )

    sep = fig.add_axes([0, 0.910, 1, 0.0045])  # type: ignore
    sep.set_facecolor(ACCENT_CPU)
    sep.axis("off")

    # Rank resources by utilization so the busiest areas stand out immediately.
    cpu_parts = cpu_parts.sort_values("load", ascending=False)
    mem_parts = (
        mem_parts.set_index("partition").reindex(cpu_parts["partition"]).reset_index()
    )
    partitions = cpu_parts["partition"].tolist()
    ts_dates = sorted(pd.to_datetime(ts_df["date"]).unique())

    # ── Outer grid: top row (resource splits) + partition timeseries ─────────
    outer = gridspec.GridSpec(
        1 + len(partitions),
        1,
        figure=fig,
        left=0.04,
        right=0.98,
        top=0.735,
        bottom=0.06,
        hspace=0.52,
        height_ratios=[0.95, *([0.72] * len(partitions))],
    )

    # KPI cards make the report useful at a glance.
    card_bottom = 0.815
    card_width = 0.285
    for i, (label, value, color) in enumerate(
        (
            ("CPU average", pct(cpu_total), ACCENT_CPU),
            ("RAM average", pct(mem_total), ACCENT_MEM),
            ("GPU average", pct(gpu_total), ACCENT_GPU),
        )
    ):
        add_card(
            fig,
            0.04 + i * (card_width + 0.022),
            card_bottom,
            card_width,
            0.065,
            label,
            value,
            color,
        )

    # Top row split evenly: CPU | RAM | GPU
    top_gs = gridspec.GridSpecFromSubplotSpec(1, 3, subplot_spec=outer[0], wspace=0.11)

    # ── Subplots ──────────────────────────────────────────────────────────────
    cpu_bar_ax = fig.add_subplot(top_gs[0])
    mem_bar_ax = fig.add_subplot(top_gs[1])
    gpu_bar_ax = fig.add_subplot(top_gs[2])
    ts_axes = [fig.add_subplot(outer[i + 1]) for i, _partition in enumerate(partitions)]

    draw_hbar(
        cpu_bar_ax,
        cpu_parts["partition"].tolist(),
        cpu_parts["load"].tolist(),
        cpu_total,
        ACCENT_CPU,
        "CPU — per partition",
    )

    draw_hbar(
        mem_bar_ax,
        mem_parts["partition"].tolist(),
        mem_parts["load"].tolist(),
        mem_total,
        ACCENT_MEM,
        "RAM — per partition",
    )

    draw_hbar(
        gpu_bar_ax,
        gpu_types["GPU"].tolist(),
        gpu_types["load"].tolist(),
        gpu_total,
        ACCENT_GPU,
        "GPU — per device type",
    )

    # Place the common legend in the gap between summary and daily charts.
    top_pos = outer[0].get_position(fig)
    daily_pos = outer[1].get_position(fig)
    fig.legend(
        handles=[
            mpatches.Patch(color=ACCENT_CPU, label="CPU"),
            mpatches.Patch(color=ACCENT_MEM, label="RAM"),
            mpatches.Patch(color=ACCENT_GPU, label="GPU"),
            mpl.lines.Line2D(
                [], [], color=TEXT_SEC, linestyle="--", label="Daily average"
            ),
            mpatches.Patch(
                facecolor=WEEKEND_BG, edgecolor="none", alpha=0.55, label="Weekend"
            ),
        ],
        loc="center",
        bbox_to_anchor=(0.5, (top_pos.y0 + daily_pos.y1) / 2),
        ncol=5,
        fontsize=7.5,
        frameon=False,
    )

    for i, (partition, ts_ax) in enumerate(zip(partitions, ts_axes)):
        draw_partition_bar_ts(
            ts_ax,
            ts_df,
            partition,
            ts_dates,
            show_legend=i == 0,
        )

    # ── Dividers between CPU, RAM, and GPU panels ─────────────────────────────
    top_pos = outer[0].get_position(fig)
    line_ybot = top_pos.y0 + 0.005
    line_ytop = top_pos.y1 - 0.005
    axes_positions = [
        cpu_bar_ax.get_position(),
        mem_bar_ax.get_position(),
        gpu_bar_ax.get_position(),
    ]
    divider_xs = [
        (axes_positions[0].x1 + axes_positions[1].x0) / 2,
        (axes_positions[1].x1 + axes_positions[2].x0) / 2,
    ]
    for line_x in divider_xs:
        fig.add_artist(
            mpl.lines.Line2D(
                [line_x, line_x],
                [line_ybot, line_ytop],
                transform=fig.transFigure,
                color=BORDER,
                lw=1.2,
                linestyle="--",
                alpha=0.9,
            )
        )

    # ── Footer ────────────────────────────────────────────────────────────────
    fig.text(
        0.04,
        0.018,
        "Average utilization = allocated resource-time / available capacity-time.",
        ha="left",
        fontsize=7,
        color=TEXT_SEC,
        alpha=0.8,
    )
    fig.text(
        0.98,
        0.018,
        f"Slurm accounting data  ·  {period}",
        ha="right",
        fontsize=7,
        color=TEXT_SEC,
        alpha=0.8,
    )

    plt.savefig(output_path, bbox_inches="tight", dpi=180)
    plt.close(fig)
    print(f"Report saved -> {output_path}")
