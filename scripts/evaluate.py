"""
[3단계] 전·후 비교 (과제 3번: Evaluate the Results)

비교 대상 (같은 입력)
  raw  : MediaPipe 원본 (빈 프레임만 보간)
  prof : 제공 코드 p1_2_post_processing.py 결과
  ours : scripts/postprocess.py 결과
  truth: 정답 (synthetic 데이터일 때만)

지표 → results/<이름>/metrics.json
  jitter_ms2        관절 가속도 크기 평균 [m/s²]       작을수록 부드러움 (떨림)
  bone_cv_pct       팔다리 뼈 길이 변동계수 평균 [%]   작을수록 뼈 길이가 일정
  clamped_pct       제공 코드가 0으로 잘라낸 관절 값 비율 [%] (잘린 만큼 자세가 찌그러짐)
  flight_peak_cm    점프 체공 중 엉덩이가 올라간 최고 높이 [cm]
  hip_rmse_cm       (정답 있을 때) 엉덩이 높이 오차
그림 → results/<이름>/*.png,  전·후 비교 영상 → results/<이름>/compare.mp4

사용: python evaluate.py               (data/processed/*_info.json 전부)
"""
import json
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from postprocess import FOOT, LIMB_BONES, bone_lengths, runs_of

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
RES = ROOT / "results"
CONN = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24),
        (23, 25), (25, 27), (27, 29), (29, 31), (27, 31), (24, 26), (26, 28), (28, 30), (30, 32), (28, 32)]
COL = {"raw": "#999999", "prof": "#d1242f", "ours": "#0969da", "truth": "#1a7f37"}
LABEL = {"raw": "MediaPipe raw", "prof": "provided p1_2", "ours": "ours", "truth": "ground truth"}


def hip_y(seq):
    return seq[:, [23, 24], 1].mean(1)


def jitter(seq, fps):
    acc = np.diff(seq, n=2, axis=0) * fps ** 2
    return float(np.linalg.norm(acc, axis=2).mean())


def evaluate(info_path):
    info = json.load(open(info_path))
    name = info_path.name.replace("_info.json", "")
    fps = info["fps"]
    frames, pframes = np.array(info["frames"]), np.array(info["prof_frames"])
    contact = np.array(info["contact"], bool)
    S = {k: np.load(PROC / f"{name}_{k}.npy") for k in ("raw", "prof", "ours")}
    truth_path = ROOT / "data" / "synthetic" / f"{name}_truth.npy"
    truth = np.load(truth_path) if truth_path.exists() else None
    out = RES / name
    out.mkdir(parents=True, exist_ok=True)

    # prof는 빈 프레임을 건너뛴 시퀀스 → 같은 프레임 번호끼리 비교하기 위해 위치 매핑
    pos_in_prof = {f: i for i, f in enumerate(pframes)}
    common = np.array([i for i, f in enumerate(frames) if f in pos_in_prof])
    prof_on_t = np.full_like(S["ours"], np.nan)
    prof_on_t[common] = S["prof"][[pos_in_prof[frames[i]] for i in common]]

    raw_minfoot = S["raw"][:, [31, 32], 1].min(1, keepdims=True)
    prof_unclamped = S["raw"][:, :, 1] - raw_minfoot
    m = {}
    for k in ("raw", "prof", "ours"):
        seq = S[k]
        m[k] = dict(jitter_ms2=round(jitter(seq, fps), 2),
                    bone_cv_pct=round(float((bone_lengths(seq).std(0) / bone_lengths(seq).mean(0)).mean() * 100), 2))
    m["prof"]["clamped_pct"] = round(float((prof_unclamped < 0).mean() * 100), 2)
    m["ours"]["below_ground_frames_pct"] = round(float((S["ours"][:, FOOT, 1].min(1) < -0.02).mean() * 100), 2)

    flights = []
    for f in info["flights"]:
        s, e = f["start"], f["end"]
        win = slice(max(s - 1, 0), min(e + 2, len(frames)))
        row = dict(seconds=f["seconds"], physics_cm=round(f["physics_peak_m"] * 100, 1))
        for k, seq in (("prof", prof_on_t), ("ours", S["ours"])):
            h = hip_y(seq)
            base = np.nanmean([h[i] for i in (s - 1, e + 1) if 0 <= i < len(h)])
            row[f"{k}_cm"] = round(float((np.nanmax(h[s:e + 1]) - base) * 100), 1)
        if truth is not None:
            ht = hip_y(truth[frames])
            base = np.mean([ht[i] for i in (s - 1, e + 1) if 0 <= i < len(ht)])
            row["truth_cm"] = round(float((ht[win].max() - base) * 100), 1)
        flights.append(row)
    m["flights"] = flights
    if truth is not None:
        ht = hip_y(truth[frames])
        for k, seq in (("prof", prof_on_t), ("ours", S["ours"])):
            err = hip_y(seq) - ht
            m[k]["hip_rmse_cm"] = round(float(np.sqrt(np.nanmean(err ** 2)) * 100), 2)
            m[k]["hip_rmse_flight_cm"] = round(float(np.sqrt(np.nanmean(err[~contact] ** 2)) * 100), 2)
            m[k]["joint_err_cm"] = round(float(np.nanmean(np.linalg.norm(seq - truth[frames], axis=2)) * 100), 2)
    json.dump(m, open(out / "metrics.json", "w"), indent=2)

    t = frames / fps
    flight_runs = runs_of(~contact)

    def shade(ax):
        for s, e in flight_runs:
            ax.axvspan(t[s], t[e], color="#fbae40", alpha=0.25, lw=0)

    # 1) 엉덩이 높이
    fig, ax = plt.subplots(figsize=(10, 3.6))
    shade(ax)
    if truth is not None:
        ax.plot(t, hip_y(truth[frames]), color=COL["truth"], lw=3, alpha=0.5, label=LABEL["truth"])
    ax.plot(t, hip_y(prof_on_t), color=COL["prof"], lw=1.6, label=LABEL["prof"])
    ax.plot(t, hip_y(S["ours"]), color=COL["ours"], lw=1.6, label=LABEL["ours"])
    ax.set_xlabel("time [s]"); ax.set_ylabel("hip height above floor [m]")
    ax.set_title("Hip height (orange = in the air)"); ax.legend(loc="lower right", fontsize=9)
    fig.tight_layout(); fig.savefig(out / "hip_height.png", dpi=130); plt.close(fig)

    # 2) 발 높이 (제공 코드는 0 아래를 잘라냄)
    fig, ax = plt.subplots(figsize=(10, 3.2))
    shade(ax)
    ax.plot(t, prof_unclamped[:, FOOT].min(1), color=COL["prof"], lw=1, ls="--", label="provided, before clamp (heel/toe min)")
    ax.plot(t, S["ours"][:, FOOT, 1].min(1), color=COL["ours"], lw=1.6, label="ours (lowest of heel/toe)")
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xlabel("time [s]"); ax.set_ylabel("lowest foot joint y [m]"); ax.legend(fontsize=9)
    ax.set_title("Lowest foot joint: below 0 = under the floor")
    fig.tight_layout(); fig.savefig(out / "foot_height.png", dpi=130); plt.close(fig)

    # 3) 떨림 + 4) 뼈 길이
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.2))
    ax[0].plot(t, S["raw"][:, 15, 0], color=COL["raw"], lw=1, label=LABEL["raw"])
    ax[0].plot(t, S["ours"][:, 15, 0], color=COL["ours"], lw=1.6, label=LABEL["ours"])
    ax[0].set_title("Left wrist x (jitter)"); ax[0].set_xlabel("time [s]"); ax[0].legend(fontsize=8)
    k = LIMB_BONES.index((25, 27))
    ax[1].plot(t, bone_lengths(S["raw"])[:, k], color=COL["raw"], lw=1, label=LABEL["raw"])
    ax[1].plot(t, bone_lengths(S["ours"])[:, k], color=COL["ours"], lw=1.6, label=LABEL["ours"])
    ax[1].set_title("Left shin length [m]"); ax[1].set_xlabel("time [s]"); ax[1].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(out / "jitter_bones.png", dpi=130); plt.close(fig)

    # 5) 점프 최고점 자세 (정면, x-y)
    if flight_runs:
        s, e = max(flight_runs, key=lambda r: r[1] - r[0])
        pk = s + int(np.argmax(hip_y(S["ours"])[s:e + 1]))
        items = [("prof", prof_on_t[pk]), ("ours", S["ours"][pk])]
        if truth is not None:
            items.append(("truth", truth[frames[pk]]))
        fig, axs = plt.subplots(1, len(items), figsize=(3.2 * len(items), 4.2), sharey=True)
        for a, (k, P) in zip(np.atleast_1d(axs), items):
            for i, j in CONN:
                a.plot([P[i, 0], P[j, 0]], [P[i, 1], P[j, 1]], color=COL[k], lw=2.5)
            a.axhline(0, color="k", lw=1)
            a.set_title(LABEL[k]); a.set_aspect("equal"); a.set_xlim(-0.6, 0.6); a.set_ylim(-0.1, 2.1)
        fig.suptitle(f"Peak of jump (t = {t[pk]:.2f}s)"); fig.tight_layout()
        fig.savefig(out / "jump_peak_pose.png", dpi=130); plt.close(fig)

    write_video(out / "compare.mp4", fps, frames, contact, [("provided p1_2", prof_on_t, (47, 36, 209)),
                                                              ("ours", S["ours"], (218, 105, 9))])
    return name, m


def write_video(path, fps, frames, contact, panels, W=480, H=560, scale=240):
    """정면(x-y) 뼈대를 나란히 그린 비교 영상"""
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W * len(panels), H))
    floor = H - 50
    for i in range(len(frames)):
        img = np.full((H, W * len(panels), 3), 255, np.uint8)
        for p, (title, seq, col) in enumerate(panels):
            ox = p * W + W // 2
            cv2.line(img, (p * W + 20, floor), (p * W + W - 20, floor), (60, 60, 60), 2)
            cv2.putText(img, title, (p * W + 20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.9, col, 2, cv2.LINE_AA)
            P = seq[i]
            if np.isnan(P).any():
                cv2.putText(img, "(frame missing)", (p * W + 20, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (120, 120, 120), 1)
                continue
            pts = [(int(ox + x * scale), int(floor - y * scale)) for x, y, _ in P]
            for a, b in CONN:
                cv2.line(img, pts[a], pts[b], col, 4, cv2.LINE_AA)
            hy = (P[23, 1] + P[24, 1]) / 2
            cv2.putText(img, f"hip {hy:.2f} m", (p * W + 20, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (60, 60, 60), 1)
        if not contact[i]:
            cv2.putText(img, "IN THE AIR", (W - 80, H - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (40, 150, 250), 2)
        cv2.putText(img, f"frame {frames[i]}", (10, H - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (120, 120, 120), 1)
        vw.write(img)
    vw.release()


def main():
    infos = sorted(p for p in PROC.glob("*_info.json"))
    if not infos:
        raise SystemExit("먼저 postprocess.py 를 실행하세요.")
    for p in infos:
        name, m = evaluate(p)
        print(f"\n[{name}]")
        keys = ["jitter_ms2", "bone_cv_pct", "clamped_pct", "below_ground_frames_pct", "hip_rmse_cm",
                "hip_rmse_flight_cm", "joint_err_cm"]
        print(f"{'':26s}" + "".join(f"{k:>10s}" for k in ("raw", "prof", "ours")))
        for k in keys:
            vals = [m[v].get(k) for v in ("raw", "prof", "ours")]
            if any(v is not None for v in vals):
                print(f"{k:26s}" + "".join(f"{'-' if v is None else v:>10}" for v in vals))
        for i, f in enumerate(m["flights"], 1):
            print(f"jump {i}: " + ", ".join(f"{k}={v}" for k, v in f.items()))
        print(f"→ results/{name}/")


if __name__ == "__main__":
    main()
