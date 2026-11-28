"""
보고서(PPT)용 그림: results/<이름>/report/
  fig_problems.png   [2쪽] raw 데이터의 문제 (떨림, 뼈 길이 변화, 제공 코드 정렬 후 바닥 아래로 내려간 뒤꿈치)
  fig_problems_real.png [2쪽, 실제 영상] 떨림(P2), 뼈 길이 변화(P3), 회전 중 화면 속 다리 길이(P6)
  fig_provided.png   [4쪽] 과제 필수 비교: 제공 코드 적용 전·후 엉덩이 높이 (가짜 데이터는 점프 최고점 자세도)
  fig_hip_ours.png   [5쪽] 제공 코드 vs 내 결과 엉덩이 높이 (가짜 데이터는 정답도)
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
# PPT에 1:1 크기로 넣는 그림용 글자 크기 (슬라이드에서 10~11pt로 보이게)
BIG = {"font.size": 10.5, "axes.titlesize": 11.5, "axes.titleweight": "bold", "axes.labelsize": 10.5,
       "xtick.labelsize": 10, "ytick.labelsize": 10, "legend.fontsize": 10}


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

    if truth is None:
        real_problems(name, info, raw, prof_t, t, air, fps, out)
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

    # ---------------- 4쪽: 제공 코드 전·후 (엉덩이 높이). 실제 영상은 가로축을 영상 시간으로 맞춤
    z = np.load(ROOT / "data" / "raw_keypoints" / f"{name}.npz", allow_pickle=True)
    T = t + (float(z["start_s"]) if "start_s" in z.files else 0.0)
    xlab = "video time [s]" if truth is None else "time [s]"
    ours = np.load(P / f"{name}_ours.npy")

    def shade_T(ax):
        for s, e in air:
            ax.axvspan(T[s], T[e], color="#fbae40", alpha=0.3, lw=0)

    def hip(seq):
        return seq[:, [23, 24], 1].mean(1)

    with plt.rc_context(BIG):
        with_pose = truth is not None            # 실제 영상의 자세 비교는 PPT에서 Unity 화면이 대신함
        fig = plt.figure(figsize=(7.4, 2.5), layout=None if with_pose else "constrained")
        gs = fig.add_gridspec(1, 4, width_ratios=[3.2, 3.2, 1, 1], wspace=.35)
        a0 = fig.add_subplot(gs[0, :2]) if with_pose else fig.add_subplot(111)
        shade_T(a0)
        a0.plot(T, hip(raw), color=GRAY, lw=1.8, label="before: raw (hip is always 0)")
        if truth is not None:
            a0.plot(T, hip(truth), color=GREEN, lw=3, alpha=.5, label="ground truth")
        a0.plot(T, hip(prof_t), color=RED, lw=1.3, label="after: provided code")
        a0.set_xlabel(xlab); a0.set_ylabel("hip height [m]")
        a0.set_title("Hip height above the floor (orange = jump)", loc="left")
        a0.legend(frameon=False, loc="center left", bbox_to_anchor=(0.0, 0.33))
        if with_pose:
            s, e = max(air, key=lambda r: r[1] - r[0])
            pk = s + int(np.argmax(truth[s:e + 1, [23, 24], 1].mean(1)))
            poses = [("provided", prof_t[pk], RED), ("truth", truth[pk], GREEN)]
            for i, (lab, Pz, c) in enumerate(poses):
                a = fig.add_subplot(gs[0, 2 + i])
                for u, v in CONN:
                    a.plot([Pz[u, 0], Pz[v, 0]], [Pz[u, 1], Pz[v, 1]], color=c, lw=2.2)
                a.axhline(0, color="k", lw=1)
                a.set_aspect("equal")
                allp = np.concatenate([p_[1] for p_ in poses])
                cx = np.median(allp[:, 0])
                a.set_xlim(cx - .8, cx + .8); a.set_ylim(-.05, max(1.8, allp[:, 1].max() + .1))
                a.set_xticks([]); a.spines["bottom"].set_visible(False); a.set_title(f"{lab}\n(jump peak)", fontsize=9)
                if i:
                    a.set_yticks([])
        fig.savefig(out / "fig_provided.png", dpi=200, transparent=True, **({"bbox_inches": "tight"} if with_pose else {})); plt.close(fig)

        # ---------------- 5쪽: 제공 코드 vs 내 결과 (엉덩이 높이, 정답이 있으면 같이)
        fig, a0 = plt.subplots(figsize=(3.1, 2.2), layout="constrained")
        shade_T(a0)
        if truth is not None:
            a0.plot(T, hip(truth), color=GREEN, lw=4, alpha=.45, label="truth")
        a0.plot(T, hip(prof_t), color=RED, lw=1.0, label="provided")
        a0.plot(T, hip(ours), color=BLUE, lw=1.4, label="mine")
        a0.set_xlabel(xlab, labelpad=1)
        a0.set_title(("Real video" if truth is None else "Synthetic, truth known") + ": hip height [m]", loc="left", fontsize=10.5)
        a0.set_ylim(0, max(hip(ours).max(), hip(prof_t).max()) * 1.3)
        a0.legend(frameon=False, loc="lower left", ncol=3, borderaxespad=0.1, columnspacing=0.8, handlelength=1.0, handletextpad=0.4)
        fig.savefig(out / "fig_hip_ours.png", dpi=200, transparent=True); plt.close(fig)
    print(f"→ {out}")


def real_problems(name, info, raw, prof_t, t, air, fps, out):
    """[2쪽, 실제 영상] 원본에서 찾은 문제 3가지를 그림으로: 떨림(P2) / 3D 뼈 길이 변화(P3) / 회전 중 다리 붕괴(P6, 2D)"""
    z = np.load(ROOT / "data" / "raw_keypoints" / f"{name}.npz", allow_pickle=True)
    img = z["image"][:len(t), :, :2].astype(float)
    t0 = float(z["start_s"]) if "start_s" in z.files else 0.0
    T = t + t0

    def shade(ax):
        for s, e in air:
            ax.axvspan(T[s], T[e], color="#fbae40", alpha=0.35, lw=0)

    from postprocess import smooth
    with plt.rc_context(BIG):
        fig, ax = plt.subplots(1, 3, figsize=(12.33, 2.15))
        jit = np.linalg.norm(raw[:, 15] - smooth(raw[:, 15], fps), axis=1) * 100   # 원본 − 6Hz로 부드럽게 한 것 = 떨림
        shade(ax[0]); ax[0].plot(T, jit, color=GRAY, lw=0.7)
        ax[0].set_title("P2  Jitter of left wrist: raw − smoothed [cm]", loc="left")
        sh = bone_lengths(raw)[:, LIMB_BONES.index((25, 27))] * 100
        shade(ax[1]); ax[1].plot(T, sh, color=GRAY, lw=0.8)
        ax[1].set_title("P3  Left shin length in 3D [cm]", loc="left")
        leg2d = np.linalg.norm(img[:, [23, 24]].mean(1) - img[:, [27, 28]].mean(1), axis=1)
        shade(ax[2]); ax[2].plot(T, leg2d, color=RED, lw=0.9)
        ax[2].set_title("P6  Leg length on screen [px]", loc="left")
        for a in ax:
            a.set_xlabel("video time [s]", labelpad=1)
        fig.tight_layout(pad=0.4, w_pad=1.5); fig.savefig(out / "fig_problems_real.png", dpi=200, transparent=True); plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "synthetic_jump")
