"""
[보너스 실험] 떨림 제거 필터 비교: Butterworth 6Hz (현재) ↔ 양방향 One Euro (Pose2Sim 방식)
나머지 단계(보간·튀는 값·뼈·기울기·발 고정·높이)는 모두 똑같이 켜고 '필터만' 바꾼다 → 한 가지만 바꾼 비교.

지표 (정답 있을 때)
  jitter_stand / jitter_air   서 있는 구간 / 공중 구간의 관절 가속도 평균 [m/s²] (작을수록 부드러움)
  joint_err_cm                관절 위치 오차
  peak_loss_cm                점프 구간 엉덩이 최고점이 정답보다 낮아진 정도 (빠른 동작을 뭉갠 정도)
  hip_rmse_flight_cm          공중 엉덩이 높이 오차
출력: results/<이름>/filter_compare.md, .json
사용: python filter_compare.py synthetic_jump
"""
import json
import sys

import numpy as np

import ablation as ab
import postprocess as pp

ALL = {"outlier", "smooth", "bones", "level", "footlock", "flight"}


def run(name):
    z = np.load(pp.RAW_DIR / f"{name}.npz", allow_pickle=True)
    fps = float(z["fps"])
    frames, world = pp.provided_load(pp.RAW_DIR / f"{name}.npz")
    t, raw, img, _ = pp.fill_gaps(frames, world, z["image"])
    truth = np.load(pp.ROOT / "data" / "synthetic" / f"{name}_truth.npy")[t]
    contact, _, leg_px = pp.detect_contact(pp.smooth(img, fps))
    px_per_m = leg_px / np.median(np.linalg.norm(raw[:, [23, 24]] - raw[:, [27, 28]], axis=2))
    air = ~contact
    stand = contact & (pp.leg_straightness(truth) > 0.97)
    configs = [("Butterworth 6Hz (현재)", None)]
    for mc in (1.0, 2.0, 3.0):
        for b in (1.0, 5.0, 20.0):
            configs.append((f"One Euro 3D+2D mc={mc:g} β={b:g}", (mc, b, True)))
    for mc in (1.0, 2.0, 3.0):           # 2차 시도: 2D(화면)는 Butterworth 그대로, 3D만 One Euro
        configs.append((f"One Euro 3D만 mc={mc:g} β=5 (2D는 Butterworth)", (mc, 5.0, False)))
    rows = []
    orig = pp.smooth
    try:
        for label, prm in configs:
            if prm is None:
                pp.smooth = orig
            else:
                mc, b, also_2d = prm
                # 화면 좌표(px)는 값이 커서 구분됨(|값| > 10). 발 고정의 2Hz 판정용 smooth 호출은 그대로 둠
                def f(arr, fps_, cutoff=6.0, mc=mc, b=b, also_2d=also_2d):
                    is_2d = np.nanmax(np.abs(arr)) > 10
                    if cutoff != 6.0 or (is_2d and not also_2d):
                        return orig(arr, fps_, cutoff)
                    return pp.one_euro(arr, fps_, mc, b, scale=(px_per_m if is_2d else 1.0))
                pp.smooth = f
            out = ab.pipeline(raw, img, fps, ALL)
            acc = np.linalg.norm(np.diff(out, 2, axis=0) * fps ** 2, axis=2)
            h, ht = ab.hip_y(out), ab.hip_y(truth)
            loss = [float((ht[s:e + 1].max() - h[s:e + 1].max()) * 100) for s, e in pp.runs_of(air)]
            rows.append(dict(filter=label,
                             jitter_stand=round(float(acc[stand[1:-1]].mean()), 2),
                             jitter_air=round(float(acc[air[1:-1]].mean()), 2),
                             joint_err_cm=round(float(np.linalg.norm(out - truth, axis=2).mean() * 100), 2),
                             peak_loss_cm=[round(v, 1) for v in loss],
                             hip_rmse_flight_cm=round(float(np.sqrt(np.mean((h - ht)[air] ** 2)) * 100), 2)))
    finally:
        pp.smooth = orig
    out_dir = pp.ROOT / "results" / name
    json.dump(rows, open(out_dir / "filter_compare.json", "w"), indent=1, ensure_ascii=False)
    keys = list(rows[0].keys())
    md = ["| " + " | ".join(keys) + " |", "|---" * len(keys) + "|"]
    for r in rows:
        md.append("| " + " | ".join(" / ".join(map(str, r[k])) if isinstance(r[k], list) else str(r[k]) for k in keys) + " |")
    open(out_dir / "filter_compare.md", "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "synthetic_jump")
