"""
[보고서용] 단계별 before → after 실험 (한 번에 한 단계만 추가)

교수님이 강조한 것: '특정 실험을 했을 때 before / after를 보여주고 변화가 있었는지'.
이 과제는 모델 학습이 없으므로, 후처리 단계를 하나씩 '켜 가면서' 같은 입력에 대한 지표 변화를 본다.

  A0  raw            MediaPipe 원본 (빈 프레임만 보간, 바닥 개념 없음 → 발 높이 지표 없음)
  A1  provided       제공 코드 p1_2 (프레임마다 발끝을 y=0, 0 아래 clamp)      ← 과제 필수: raw vs provided
  A2  + gap/heel     빈 프레임 보간 + 뒤꿈치까지 기준 + clamp 제거             (나머지 단계는 끔)
  A3  + smooth       떨림 제거 (Butterworth 6Hz, 앞뒤 2번)
  A4  + bones        뼈 길이 고정
  A5  + level        기울기 보정
  A6  + flight       발 접촉 기반 체공 높이 복원 (= 최종)
→ 각 줄은 바로 윗줄과 '한 단계만' 다르다.

지표 (정답 truth가 있으면 오차까지)
  jitter_ms2        관절 가속도 평균 (떨림)                      ↓
  bone_cv_pct       팔다리 뼈 길이 변동계수                       ↓
  clamp_pct         0 아래로 내려가 잘린(또는 잘려야 할) 발 관절 값 비율 ↓
  tilt_deg          서 있을 때 '발→엉덩이' 방향이 +y에서 기운 각도 ↓
  jump_cm           점프마다 엉덩이가 올라간 최고 높이 (정답/물리식과 비교)
  hip_rmse_cm / hip_rmse_flight_cm / joint_err_cm   (정답 있을 때)

출력: results/<이름>/ablation.json, ablation.md (표), ablation.png (막대그래프), ablation_hip.png
사용: python ablation.py synthetic_jump
"""
import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import postprocess as pp

ROOT = pp.ROOT
STEPS = [  # (이름, smooth, bones, level, flight)
    ("A2 +gap/heel", False, False, False, False),
    ("A3 +smooth", True, False, False, False),
    ("A4 +bones", True, True, False, False),
    ("A5 +level", True, True, True, False),
    ("A6 +flight", True, True, True, True),
]


def hip_y(seq):
    return seq[:, [23, 24], 1].mean(1)


def tilt_deg(seq, standing):
    if standing.sum() < 3:
        return float("nan")
    up = (seq[standing][:, [23, 24]].mean(1) - seq[standing][:, [27, 28]].mean(1)).mean(0)
    return float(np.degrees(np.arccos(up[1] / np.linalg.norm(up))))


def metrics(seq, fps, standing, flights, truth, flight_mask, floor=True):
    bl = pp.bone_lengths(seq)
    m = dict(jitter_ms2=float(np.linalg.norm(np.diff(seq, 2, axis=0) * fps ** 2, axis=2).mean()),
             bone_cv_pct=float((bl.std(0) / bl.mean(0)).mean() * 100),
             tilt_deg=tilt_deg(seq, standing))
    if floor:
        m["clamp_pct"] = float((seq[:, pp.FOOT, 1] < -0.005).mean() * 100)
        h = hip_y(seq)
        m["jump_cm"] = [float((h[s:e + 1].max() - np.mean([h[i] for i in (s - 1, e + 1) if 0 <= i < len(h)])) * 100)
                        for s, e in flights]
    if truth is not None:
        err = hip_y(seq) - hip_y(truth)
        m["hip_rmse_cm"] = float(np.sqrt(np.mean(err ** 2)) * 100)
        m["hip_rmse_flight_cm"] = float(np.sqrt(np.mean(err[flight_mask] ** 2)) * 100)
        m["joint_err_cm"] = float(np.linalg.norm(seq - truth, axis=2).mean() * 100)
    return {k: (round(v, 2) if isinstance(v, float) else [round(x, 1) for x in v]) for k, v in m.items()}


def run(name):
    npz = pp.RAW_DIR / f"{name}.npz"
    z = np.load(npz, allow_pickle=True)
    fps = float(z["fps"])
    frames, world = pp.provided_load(npz)
    t, raw, img, _ = pp.fill_gaps(frames, world, z["image"])
    truth_p = ROOT / "data" / "synthetic" / f"{name}_truth.npy"
    truth = np.load(truth_p)[t] if truth_p.exists() else None

    # 비교 기준이 되는 접촉/체공 구간은 최종 설정(A6)에서 한 번 정해 모든 단계에 똑같이 적용 (공정 비교)
    contact, ground_px, _ = pp.detect_contact(pp.smooth(img, fps))
    flights = pp.runs_of(~contact)
    standing = contact & (pp.leg_straightness(raw) > 0.95)

    # provided: 빈 프레임을 건너뛴 시퀀스 → 보간된 시간축으로 옮겨서 비교 (빈 프레임 자리는 앞 프레임 값)
    prof = pp.provided_height_correction(world)
    idx = np.searchsorted(frames, t, side="right") - 1
    prof_t = prof[np.clip(idx, 0, len(prof) - 1)]

    rows = {"A0 raw": metrics(raw, fps, standing, flights, None, ~contact, floor=False),
            "A1 provided": metrics(prof_t, fps, standing, flights, truth, ~contact)}
    # provided의 clamp_pct는 '잘리기 전' 기준으로 다시 계산 (자른 뒤엔 0 아래가 없으므로)
    before_clamp = world[:, :, 1] - np.minimum(world[:, 31, 1], world[:, 32, 1])[:, None]
    rows["A1 provided"]["clamp_pct"] = round(float((before_clamp[:, pp.FOOT] < -0.005).mean() * 100), 2)
    seqs = {"A1 provided": prof_t}
    for label, sm, bo, lv, fl in STEPS:
        seq, img_s = raw.copy(), img.copy()
        if sm:
            seq, img_s = pp.smooth(seq, fps), pp.smooth(img_s, fps)
        if bo:
            seq = pp.fix_bones(seq)
        c, gpx, _ = pp.detect_contact(img_s)
        if lv:
            seq, _ = pp.level(seq, c)
        if fl:
            out, _, _ = pp.height(seq, img_s, c, fps, gpx)
        else:
            out = seq.copy()
            out[:, :, 1] -= out[:, pp.FOOT, 1].min(1)[:, None]
        rows[label] = metrics(out, fps, standing, flights, truth, ~contact)
        seqs[label] = out

    res = dict(fps=fps, flights_s=[round((e - s + 2) / fps, 3) for s, e in flights],
               physics_cm=[round(pp.G * ((e - s + 2) / fps) ** 2 / 8 * 100, 1) for s, e in flights], rows=rows)
    if truth is not None:
        h = hip_y(truth)
        res["truth_jump_cm"] = [round(float((h[s:e + 1].max() - np.mean([h[s - 1], h[e + 1]])) * 100), 1)
                                for s, e in flights]
    out_dir = ROOT / "results" / name
    out_dir.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(out_dir / "ablation.json", "w"), indent=1, ensure_ascii=False)
    write_md(res, out_dir / "ablation.md")
    plot(res, out_dir / "ablation.png")
    plot_hip(t / fps, seqs, truth, flights, out_dir / "ablation_hip.png")
    print(open(out_dir / "ablation.md").read())


def write_md(res, path):
    keys = [k for k in ("jitter_ms2", "bone_cv_pct", "clamp_pct", "tilt_deg", "hip_rmse_cm",
                        "hip_rmse_flight_cm", "joint_err_cm", "jump_cm") if any(k in r for r in res["rows"].values())]
    lines = ["| step | " + " | ".join(keys) + " |", "|---" * (len(keys) + 1) + "|"]
    for name, r in res["rows"].items():
        lines.append(f"| {name} | " + " | ".join(
            "/".join(map(str, r[k])) if isinstance(r.get(k), list) else str(r.get(k, "-")) for k in keys) + " |")
    ref = f"physics g·T²/8 = {res['physics_cm']} cm"
    if "truth_jump_cm" in res:
        ref += f", ground truth = {res['truth_jump_cm']} cm"
    lines.append(f"\njump reference: {ref}")
    open(path, "w").write("\n".join(lines) + "\n")


def plot(res, path):
    rows = res["rows"]
    panels = [("jitter_ms2", "Jitter [m/s²]"), ("bone_cv_pct", "Bone length CV [%]"),
              ("tilt_deg", "Standing tilt [°]")]
    if "hip_rmse_flight_cm" in rows["A1 provided"]:
        panels.append(("hip_rmse_flight_cm", "Hip error in air [cm]"))
    else:
        panels.append(("clamp_pct", "Foot below floor [%]"))
    fig, axs = plt.subplots(1, len(panels), figsize=(3.3 * len(panels), 3.4))
    for ax, (k, title) in zip(axs, panels):
        names = [n for n in rows if k in rows[n]]
        vals = [rows[n][k] for n in names]
        cols = ["#999999" if n.startswith("A0") else "#d1242f" if n.startswith("A1") else "#0969da" for n in names]
        bars = ax.bar(range(len(names)), vals, color=cols)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:g}", ha="center", va="bottom", fontsize=7)
        ax.set_xticks(range(len(names)))
        ax.set_xticklabels([n.split()[0] for n in names], fontsize=8)
        ax.set_title(title, fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
    fig.text(0.5, 0.01, "A0 raw · A1 provided · A2 +gap/heel/no-clamp · A3 +smooth · A4 +bones · A5 +level · A6 +flight",
             ha="center", fontsize=8, color="#555")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_hip(t, seqs, truth, flights, path):
    fig, ax = plt.subplots(figsize=(10, 3.4))
    for s, e in flights:
        ax.axvspan(t[s], t[e], color="#fbae40", alpha=0.25, lw=0)
    if truth is not None:
        ax.plot(t, hip_y(truth), color="#1a7f37", lw=3, alpha=0.5, label="ground truth")
    ax.plot(t, hip_y(seqs["A1 provided"]), color="#d1242f", lw=1.3, label="A1 provided")
    ax.plot(t, hip_y(seqs["A5 +level"]), color="#8250df", lw=1.3, ls="--", label="A5 (before flight step)")
    ax.plot(t, hip_y(seqs["A6 +flight"]), color="#0969da", lw=1.8, label="A6 final")
    ax.set_xlabel("time [s]"); ax.set_ylabel("hip height [m]")
    ax.set_title("Hip height above floor (orange = feet off the ground)")
    ax.legend(fontsize=8, loc="lower right", ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name", nargs="?", default="synthetic_jump")
    run(ap.parse_args().name)
