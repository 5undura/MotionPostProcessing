"""
보고서(PPT)용 그림: results/<이름>/report/
  fig_problems.png   [2쪽] raw 데이터의 문제 (떨림, 뼈 길이 변화, 제공 코드 정렬 후 바닥 아래로 내려간 뒤꿈치)
  fig_provided.png   [4쪽] 과제 필수 비교: 제공 코드 적용 전·후 (엉덩이 높이 + 점프 최고점 자세)
먼저 postprocess.py 를 돌려 data/processed/<이름>_*.npy 가 있어야 함.
사용: python report_figs.py synthetic_jump
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from evaluate import CONN
from postprocess import FOOT, LIMB_BONES, bone_lengths, runs_of

ROOT = Path(__file__).resolve().parent.parent
RED, GRAY, GREEN, BLUE = "#d1242f", "#888888", "#1a7f37", "#0969da"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})


def main(name):
    P = ROOT / "data" / "processed"
    info = json.load(open(P / f"{name}_info.json"))
    fps, frames, pframes = info["fps"], np.array(info["frames"]), np.array(info["prof_frames"])
    contact = np.array(info["contact"], bool)
    raw, prof = np.load(P / f"{name}_raw.npy"), np.load(P / f"{name}_prof.npy")
    idx = np.clip(np.searchsorted(pframes, frames, side="right") - 1, 0, len(prof) - 1)
    prof_t = prof[idx]
    tp = ROOT / "data" / "synthetic" / f"{name}_truth.npy"
    truth = np.load(tp)[frames] if tp.exists() else None
    t = frames / fps
    out = ROOT / "results" / name / "report"
    out.mkdir(parents=True, exist_ok=True)
    air = runs_of(~contact)

    def shade(ax):
        for s, e in air:
            ax.axvspan(t[s], t[e], color="#fbae40", alpha=0.3, lw=0)

    # ---------------- 2쪽: 문제 찾기 (raw만)
    fig, ax = plt.subplots(1, 3, figsize=(12, 2.9))
    ax[0].plot(t, raw[:, 15, 0] * 100, color=GRAY, lw=1, label="MediaPipe raw")
    if truth is not None:
        ax[0].plot(t, (truth[:, 15, 0] - truth[:, [23, 24], 0].mean(1)) * 100, color=GREEN, lw=2, alpha=.7, label="truth")
    ax[0].set_title("Jitter: left wrist x [cm]"); ax[0].legend(fontsize=8, frameon=False)
    k = LIMB_BONES.index((25, 27))
    ax[1].plot(t, bone_lengths(raw)[:, k] * 100, color=GRAY, lw=1, label="raw")
    if truth is not None:
        ax[1].plot(t, bone_lengths(truth)[:, k] * 100, color=GREEN, lw=2, alpha=.7, label="truth")
    ax[1].set_title("Bone length changes: left shin [cm]"); ax[1].legend(fontsize=8, frameon=False)
    low = (raw[:, FOOT, 1] - raw[:, [31, 32], 1].min(1, keepdims=True)).min(1) * 100
    shade(ax[2])
    ax[2].fill_between(t, low, 0, where=low < 0, color=RED, alpha=.35, lw=0)
    ax[2].plot(t, low, color=RED, lw=1)
    ax[2].axhline(0, color="k", lw=.8)
    ax[2].set_title("Heel below floor after toe→0 [cm]")
    for a in ax:
        a.set_xlabel("time [s]")
    fig.tight_layout(); fig.savefig(out / "fig_problems.png", dpi=200); plt.close(fig)

    # ---------------- 4쪽: 제공 코드 전·후
    fig = plt.figure(figsize=(12, 3.4))
    gs = fig.add_gridspec(1, 4, width_ratios=[3.2, 3.2, 1, 1], wspace=.35)
    a0 = fig.add_subplot(gs[0, :2])
    shade(a0)
    a0.plot(t, raw[:, [23, 24], 1].mean(1), color=GRAY, lw=1.5, label="before: raw (hip is always 0)")
    if truth is not None:
        a0.plot(t, truth[:, [23, 24], 1].mean(1), color=GREEN, lw=3, alpha=.5, label="ground truth")
    a0.plot(t, prof_t[:, [23, 24], 1].mean(1), color=RED, lw=1.3, label="after: provided p1_2")
    a0.set_xlabel("time [s]"); a0.set_ylabel("hip height [m]")
    a0.set_title("Hip height above floor (orange = feet off the ground)")
    a0.legend(fontsize=8, frameon=False, loc="center left", bbox_to_anchor=(0.0, 0.33))
    s, e = max(air, key=lambda r: r[1] - r[0])
    ref = truth if truth is not None else prof_t
    pk = s + int(np.argmax(ref[s:e + 1, [23, 24], 1].mean(1)))
    poses = [("provided", prof_t[pk], RED)] + ([("truth", truth[pk], GREEN)] if truth is not None else [])
    for i, (lab, Pz, c) in enumerate(poses):
        a = fig.add_subplot(gs[0, 2 + i])
        for u, v in CONN:
            a.plot([Pz[u, 0], Pz[v, 0]], [Pz[u, 1], Pz[v, 1]], color=c, lw=2.2)
        a.axhline(0, color="k", lw=1)
        a.set_aspect("equal"); a.set_xlim(-.5, .5); a.set_ylim(-.05, 1.8)
        a.set_xticks([]); a.spines["bottom"].set_visible(False); a.set_title(f"{lab}\n(jump peak)", fontsize=9)
        if i:
            a.set_yticks([])
    fig.savefig(out / "fig_provided.png", dpi=200, bbox_inches="tight"); plt.close(fig)
    print(f"→ {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "synthetic_jump")
