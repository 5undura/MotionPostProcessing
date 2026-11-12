"""
[2단계] 후처리 — 제공 코드 p1_2_post_processing.py 를 고친 버전

제공 코드: 프레임마다 가장 낮은 발끝(31,32)을 y=0으로 내리고, 0 아래는 0으로 자름.
  → 발이 땅에 닿아 있을 때는 맞지만, 점프해서 공중에 떠 있을 때도 발을 바닥에 붙여 버린다.
    (MediaPipe world 좌표는 엉덩이가 항상 원점이라 '몸 전체의 실제 높이'가 데이터에 없기 때문)

이 파일의 후처리 순서 (각 단계는 --no-xxx 로 끌 수 있음 → 단계별 효과 비교)
  1. fill_gaps     사람이 안 잡힌 프레임을 앞뒤 좌표로 선형 보간 (제공 코드는 그냥 건너뜀 → 시간이 점프)
  2. smooth        떨림 제거: 저역통과 필터(Butterworth 6Hz, 앞뒤로 한 번씩 = 위상 지연 없음)
  3. fix_bones     팔다리 뼈 길이를 영상 전체의 중앙값으로 고정 (방향은 유지, 길이만 맞춤)
  4. level         카메라가 기울어 '위쪽'이 비뚤어진 걸 보정 (다리를 편 채 서 있는 프레임의 엉덩이→발 방향 = 수직)
  5. height        발 접촉 기반 높이 복원  ← 핵심
       - 2D 화면 좌표로 발이 땅에 닿았는지 판정 (카메라 고정 가정)
       - 닿은 프레임: 제공 코드처럼 가장 낮은 발 관절(뒤꿈치 29,30 + 발끝 31,32)을 y=0에
       - 공중 프레임: 화면에서 엉덩이가 올라간 픽셀 × (m/px 비율)로 실제 높이 추정
       - 0 아래 자르기(clamp)는 하지 않음 (문제를 숨기지 않기 위해)

출력 (data/processed/):
  <이름>_raw.npy    보간만 한 원본 (T,33,3)
  <이름>_prof.npy   제공 코드 방식 결과 (비교 기준)
  <이름>_ours.npy   이 파일의 결과,  <이름>_ours.csv  Unity용 (제공 코드와 같은 형식)
  <이름>_info.json  발 접촉, 체공 구간, 기울기 각도 등

사용: python postprocess.py                 (data/raw_keypoints/*.npz 전부)
      python postprocess.py --no-smooth     (떨림 제거만 빼고 → 단계별 효과 비교용)
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw_keypoints"
OUT_DIR = ROOT / "data" / "processed"

G = 9.81
FOOT = [29, 30, 31, 32]            # 뒤꿈치 L/R, 발끝 L/R
L_HIP, R_HIP, L_KNEE, R_KNEE, L_ANKLE, R_ANKLE = 23, 24, 25, 26, 27, 28
# (부모, 자식) — 몸통에서 바깥쪽 순서. 부모를 먼저 고쳐야 자식 위치가 맞음
LIMB_BONES = [(11, 13), (13, 15), (15, 17), (15, 19), (15, 21),
              (12, 14), (14, 16), (16, 18), (16, 20), (16, 22),
              (23, 25), (25, 27), (27, 29), (27, 31),
              (24, 26), (26, 28), (28, 30), (28, 32)]


# ------------------------------------------------------------------ 제공 코드 (비교 기준, 그대로 옮김)
def provided_load(npz_path):
    """제공 코드 load_raw_keypoints 와 같음: 사람이 잡힌 프레임만 순서대로 (빈 프레임은 그냥 건너뜀)"""
    data = np.load(npz_path, allow_pickle=True)["data"]
    df = pd.DataFrame(data, columns=["frame", "landmark", "x", "y", "z", "visibility"])
    frames, seq = [], []
    for f, group in df.groupby("frame"):
        frames.append(int(f))
        seq.append(group.sort_values("landmark")[["x", "y", "z"]].values)
    return np.asarray(frames), np.asarray(seq, dtype=np.float64)


def provided_height_correction(raw_seq):
    """제공 코드 create_height_corrected_target 과 같음"""
    seq = raw_seq.copy()
    foot_y = np.minimum(seq[:, 31, 1], seq[:, 32, 1])
    seq[:, :, 1] -= foot_y[:, None]
    seq[:, :, 1] = np.maximum(seq[:, :, 1], 0)
    return seq


# ------------------------------------------------------------------ 1. 빈 프레임 보간
def fill_gaps(frames, world, image):
    """world: 검출된 프레임만 (N,33,3) / image: 모든 프레임 (T,33,4, 빈 프레임은 NaN)
    → 처음~마지막 검출 프레임 구간을 잘라, 그 사이 빈 프레임을 선형 보간"""
    first, last = frames.min(), frames.max()
    t_all = np.arange(first, last + 1)
    w = np.empty((len(t_all), 33, 3))
    for j in range(33):
        for c in range(3):
            w[:, j, c] = np.interp(t_all, frames, world[:, j, c])
    img = image[first:last + 1, :, :2].astype(np.float64)
    ok = np.isfinite(img[:, 0, 0])
    for j in range(33):
        for c in range(2):
            img[:, j, c] = np.interp(t_all, t_all[ok], img[ok, j, c])
    gaps = np.diff(frames) - 1
    return t_all, w, img, dict(filled_frames=int(gaps[gaps > 0].sum()), longest_gap=int(gaps.max(initial=0)))


# ------------------------------------------------------------------ 2. 떨림 제거
def butter2_lowpass(fps, cutoff):
    """2차 Butterworth 저역통과 필터 계수 (쌍선형 변환). scipy.signal.butter(2, ...) 와 같은 값"""
    k = np.tan(np.pi * cutoff / fps)
    norm = 1 / (1 + np.sqrt(2) * k + k * k)
    b0 = k * k * norm
    return (b0, 2 * b0, b0), (2 * (k * k - 1) * norm, (1 - np.sqrt(2) * k + k * k) * norm)


def lfilter_once(x, b, a):
    """y[n] = b0·x[n] + b1·x[n-1] + b2·x[n-2] − a1·y[n-1] − a2·y[n-2]  (시작값은 첫 샘플로 채워 튀지 않게)"""
    y = np.empty_like(x)
    x1 = x2 = y1 = y2 = x[0]
    for n in range(len(x)):
        y[n] = b[0] * x[n] + b[1] * x1 + b[2] * x2 - a[0] * y1 - a[1] * y2
        x2, x1, y2, y1 = x1, x[n], y1, y[n]
    return y


def smooth(arr, fps, cutoff=6.0):
    """떨림 제거: 2차 Butterworth 저역통과 필터를 앞→뒤로 한 번, 뒤→앞으로 한 번 (= filtfilt, 위상 지연 없음)
    6Hz: 사람 몸 움직임은 대부분 6Hz 이하라 동작은 남기고 그보다 빠른 떨림만 제거 (보행 분석에서 흔히 쓰는 값)
    (scipy가 이 macOS에서 로드되지 않아 직접 구현)"""
    if len(arr) < 10:
        return arr
    b, a = butter2_lowpass(fps, cutoff)
    pad = min(len(arr) - 1, int(fps))                      # 양 끝을 거울처럼 늘려서 가장자리 왜곡 방지
    x = np.concatenate([2 * arr[0] - arr[pad:0:-1], arr, 2 * arr[-1] - arr[-2:-pad - 2:-1]])
    y = lfilter_once(x, b, a)
    y = lfilter_once(y[::-1], b, a)[::-1]
    return y[pad:pad + len(arr)]


# ------------------------------------------------------------------ 3. 뼈 길이 고정
def bone_lengths(seq):
    return np.stack([np.linalg.norm(seq[:, c] - seq[:, p], axis=1) for p, c in LIMB_BONES], 1)


def fix_bones(seq):
    """뼈마다 영상 전체의 길이 중앙값을 '진짜 길이'로 보고, 매 프레임 그 길이로 맞춘다.
    새 자식 위치 = (이미 고친) 부모 위치 + 진짜 길이 × (원래 뼈 방향)"""
    target = np.median(bone_lengths(seq), axis=0)
    out = seq.copy()
    for k, (p, c) in enumerate(LIMB_BONES):
        d = seq[:, c] - seq[:, p]
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        out[:, c] = out[:, p] + target[k] * d
    return out


# ------------------------------------------------------------------ 4. 기울기 보정
def leg_straightness(seq):
    """1에 가까우면 다리를 쭉 편 상태 (엉덩이→발목 직선거리 / 허벅지+정강이 길이)"""
    s = []
    for h, k, a in ((L_HIP, L_KNEE, L_ANKLE), (R_HIP, R_KNEE, R_ANKLE)):
        s.append(np.linalg.norm(seq[:, a] - seq[:, h], axis=1) /
                 (np.linalg.norm(seq[:, k] - seq[:, h], axis=1) + np.linalg.norm(seq[:, a] - seq[:, k], axis=1)))
    return np.minimum(*s)


def level(seq, contact):
    """다리를 편 채 서 있는 프레임에서 '발 중심 → 엉덩이 중심' 방향을 진짜 위쪽(+y)으로 보고 몸 전체를 회전"""
    standing = contact & (leg_straightness(seq) > 0.97)
    if standing.sum() < 5:
        return seq, 0.0
    hip = seq[standing][:, [L_HIP, R_HIP]].mean(1)
    feet = seq[standing][:, [L_ANKLE, R_ANKLE]].mean(1)
    up = (hip - feet).mean(0)
    up /= np.linalg.norm(up)
    target = np.array([0.0, 1.0, 0.0])
    angle = float(np.degrees(np.arccos(np.clip(up @ target, -1, 1))))
    axis = np.cross(up, target)
    if np.linalg.norm(axis) < 1e-8:
        return seq, angle
    axis /= np.linalg.norm(axis)
    th = np.radians(angle)
    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    R = np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K        # 로드리게스 회전 공식
    return seq @ R.T, angle


# ------------------------------------------------------------------ 5. 발 접촉 기반 높이
def detect_contact(img, min_flight=3, tol_ratio=0.04):
    """화면(픽셀)에서 발이 땅 높이에 있으면 '닿음'.  (화면 y는 아래로 갈수록 커짐)
    땅 높이 = 영상 전체에서 발이 가장 낮게 내려온 위치 근처(90 백분위수)
    허용 오차 = 다리 길이의 4% (약 3~4cm)"""
    foot_y = img[:, FOOT, 1].max(1)
    ground = np.percentile(foot_y, 90)
    leg_px = np.median(np.linalg.norm(img[:, [L_HIP, R_HIP]] - img[:, [L_ANKLE, R_ANKLE]], axis=2))
    contact = foot_y > ground - tol_ratio * leg_px
    # 너무 짧은 '공중'(min_flight 프레임 미만)은 잡음으로 보고 닿음으로 처리
    runs = runs_of(~contact)
    for s, e in runs:
        if e - s + 1 < min_flight:
            contact[s:e + 1] = True
    return contact, float(ground), float(leg_px)


def runs_of(mask):
    """True가 연속된 구간 [(시작, 끝), ...]"""
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        if not v and start is not None:
            out.append((start, i - 1)); start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def height(seq, img, contact, fps, ground_px):
    """프레임마다 몸 전체를 위로 올릴 양(offset = 엉덩이 높이)을 정한다. 결과 = seq + offset (y축)

    닿은 프레임: 가장 낮은 발 관절을 y=0에 (제공 코드와 같은 생각, 3D라서 정확)
    공중 프레임: 화면에서 직접 잰 '바닥선 → 엉덩이' 높이(px) × m/px 비율
                 단, 2D 측정과 3D 값은 기준점이 조금 달라서, 닿은 프레임들에서 둘의 차이(bias)를 구해 빼 준다
    """
    off = -seq[:, FOOT, 1].min(1)
    # m/px: world 다리 길이(x,y 평면) ÷ 화면 다리 길이, 닿은 프레임들의 중앙값
    leg_w = np.linalg.norm(seq[:, [L_HIP, R_HIP], :2] - seq[:, [L_ANKLE, R_ANKLE], :2], axis=2).mean(1)
    leg_p = np.linalg.norm(img[:, [L_HIP, R_HIP]] - img[:, [L_ANKLE, R_ANKLE]], axis=2).mean(1)
    mpp = float(np.median(leg_w[contact] / leg_p[contact]))
    hip_px = img[:, [L_HIP, R_HIP], 1].mean(1)
    h2d = (ground_px - hip_px) * mpp                      # 화면으로 잰 엉덩이 높이 (모든 프레임)
    bias = float(np.median(h2d[contact] - off[contact]))  # 2D와 3D 기준 차이 보정값
    off[~contact] = h2d[~contact] - bias
    flights = []
    for s, e in runs_of(~contact):
        n = e - s + 1
        base = np.mean([off[i] for i in (s - 1, e + 1) if 0 <= i < len(off)])
        t_air = (n + 1) / fps
        flights.append(dict(start=int(s), end=int(e), frames=int(n), seconds=round(t_air, 3),
                            peak_lift_m=round(float(off[s:e + 1].max() - base), 3),
                            physics_peak_m=round(G * t_air ** 2 / 8, 3)))   # 체공시간 T → 최고 높이 g·T²/8
    out = seq.copy()
    out[:, :, 1] += off[:, None]
    return out, flights, mpp


# ------------------------------------------------------------------ 저장
def export_unity_csv(motion, path):
    """제공 코드 export_unity_csv 와 같은 형식"""
    T = len(motion)
    rows = np.column_stack([np.repeat(np.arange(T), 33), np.tile(np.arange(33), T),
                            motion.reshape(-1, 3), np.ones(T * 33)])
    pd.DataFrame(rows, columns=["frame", "landmark", "x", "y", "z", "visibility"]).astype(
        {"frame": int, "landmark": int}).to_csv(path, index=False, encoding="utf-8")


def process(npz_path, opts):
    z = np.load(npz_path, allow_pickle=True)
    if "image" not in z:
        raise SystemExit(f"{npz_path.name}: 2D 좌표가 없습니다. scripts/extract.py 로 다시 추출하세요.")
    fps = float(z["fps"])
    frames, world = provided_load(npz_path)
    prof = provided_height_correction(world)

    t, raw, img, gap_info = fill_gaps(frames, world, z["image"])
    seq, img_s = raw.copy(), img.copy()
    if opts.smooth:
        seq, img_s = smooth(seq, fps), smooth(img_s, fps)
    if opts.bones:
        seq = fix_bones(seq)
    contact, ground_px, leg_px = detect_contact(img_s)
    tilt = 0.0
    if opts.level:
        seq, tilt = level(seq, contact)
    if opts.flight:
        ours, flights, mpp = height(seq, img_s, contact, fps, ground_px)
    else:                                   # 체공 복원 없이: 매 프레임 발 4개 중 최저점을 0에 (clamp 없음)
        ours, flights, mpp = seq.copy(), [], None
        ours[:, :, 1] -= ours[:, FOOT, 1].min(1)[:, None]

    name = npz_path.stem + opts.suffix
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    np.save(OUT_DIR / f"{name}_raw.npy", raw)
    np.save(OUT_DIR / f"{name}_prof.npy", prof)
    np.save(OUT_DIR / f"{name}_ours.npy", ours)
    export_unity_csv(ours, OUT_DIR / f"{name}_ours.csv")
    info = dict(source=npz_path.name, fps=fps, frames=t.tolist(), prof_frames=frames.tolist(),
                contact=contact.astype(int).tolist(), flights=flights, tilt_deg=round(tilt, 2),
                m_per_px=mpp, ground_px=ground_px, leg_px=leg_px, steps=vars(opts), **gap_info)
    json.dump(info, open(OUT_DIR / f"{name}_info.json", "w"), indent=1)
    fl = ", ".join(f"{f['seconds']}s 체공→{f['peak_lift_m']*100:.0f}cm (물리식 {f['physics_peak_m']*100:.0f}cm)"
                   for f in flights) or "없음"
    print(f"[{name}] {len(t)} frames, 보간 {gap_info['filled_frames']}f, 기울기 {tilt:.1f}°, "
          f"닿음 {contact.mean()*100:.0f}% | 점프: {fl}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-smooth", dest="smooth", action="store_false")
    ap.add_argument("--no-bones", dest="bones", action="store_false")
    ap.add_argument("--no-level", dest="level", action="store_false")
    ap.add_argument("--no-flight", dest="flight", action="store_false")
    ap.add_argument("--suffix", default="", help="출력 이름 뒤에 붙일 말 (단계별 비교용)")
    ap.add_argument("--only", help="이 이름의 npz만 처리")
    opts = ap.parse_args()
    paths = sorted(RAW_DIR.glob(f"{opts.only or '*'}.npz"))
    if not paths:
        raise SystemExit(f"관절 파일이 없습니다: {RAW_DIR}  (먼저 extract.py)")
    for p in paths:
        process(p, opts)


if __name__ == "__main__":
    main()
