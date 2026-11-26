"""
정답을 아는 가짜 동작 데이터 만들기 (방법이 맞는지 검증용)

진짜 움직임: 서기 → 스쿼트 → 서기 → 점프 2번 (체공 0.40초, 0.45초) → 서기
  - 다리는 허벅지·정강이 길이가 고정된 2관절로 움직임 (무릎은 삼각형 공식으로 계산)
  - 공중에서는 몸이 중력 포물선을 따라감 → 정답 최고 높이 = g·T²/8
MediaPipe가 줄 법한 '관측' 데이터로 바꾸기:
  - world 좌표: 엉덩이 중심을 원점으로 옮김 (= 실제 높이 정보 사라짐) + 떨림 1cm
               + 가끔 튀는 값 (6% 프레임에서 팔다리 관절 하나가 ~15cm 튐: MediaPipe가 가끔 관절을 놓치는 현상)
               + 다리마다 느린 흔들림 (0.4~1.5Hz, ~2cm: 필터로 안 지워져서 디딘 발이 미끄러지는 원인)
               + 팔다리 길이가 프레임마다 ±3% 변함 + 카메라 기울기 4°
  - 2D 화면 좌표: 정면 고정 카메라 (1m = 400px) + 1.5px 떨림
  - 사람이 안 잡힌 프레임: 몇 군데 비움
출력: data/raw_keypoints/synthetic_jump.npz (extract.py 와 같은 형식)
      data/synthetic/synthetic_jump_truth.npy (정답, 바닥 y=0 기준)
"""
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FPS = 30
G = 9.81
THIGH = SHIN = 0.42
FOOT_H = 0.07                       # 발목이 바닥에서 떠 있는 높이


def body(d, crouch_forward=0.0):
    """엉덩이 중심 원점 기준 33관절. d = 엉덩이→발목 수직 거리 (다리 굽힘 정도)"""
    P = np.zeros((33, 3))
    for side, x in ((0, 0.1), (1, -0.1)):               # 0=왼쪽(+x), 1=오른쪽
        hip = np.array([x, 0, 0])
        ankle = np.array([x, -d, 0])
        half = d / 2
        fwd = np.sqrt(max(THIGH ** 2 - half ** 2, 0))     # 무릎이 앞으로 나온 거리
        knee = np.array([x, -half, fwd])
        P[23 + side], P[25 + side], P[27 + side] = hip, knee, ankle
        P[29 + side] = ankle + [0, -FOOT_H, -0.05]        # 뒤꿈치
        P[31 + side] = ankle + [0, -FOOT_H, 0.15]         # 발끝
        sh = np.array([x * 1.6, 0.5, -0.4 * crouch_forward])
        P[11 + side] = sh
        P[13 + side] = sh + [x * 0.3, -0.28, 0.05]
        P[15 + side] = sh + [x * 0.35, -0.53, 0.1]
        for k, dz in ((17, 0.02), (19, 0.03), (21, 0.0)):
            P[k + side] = P[15 + side] + [x * 0.1, -0.08, dz]
    head = np.array([0, 0.7, -0.3 * crouch_forward])
    for k in range(11):
        P[k] = head + [0.03 * np.sin(k), 0.02 * np.cos(k), 0.08]
    return P


def main(seed=0):
    rng = np.random.default_rng(seed)
    D_STAND, D_SQUAT, D_CROUCH = 0.83, 0.45, 0.62
    plan = []                                                    # (d, root_lift, forward) 프레임별
    def hold(n, d=D_STAND):
        plan.extend([(d, 0.0, 0.0)] * n)
    def bend(n, d0, d1):
        for i in range(n):
            a = 0.5 - 0.5 * np.cos(np.pi * (i + 1) / n)
            d = d0 + (d1 - d0) * a
            plan.append((d, 0.0, (D_STAND - d) / (D_STAND - D_SQUAT)))
    def flight(t_air):
        n = int(round(t_air * FPS))
        v0 = G * t_air / 2
        for i in range(1, n):
            tt = i / FPS
            plan.append((D_STAND, v0 * tt - G * tt ** 2 / 2, 0.0))
    hold(30); bend(25, D_STAND, D_SQUAT); bend(25, D_SQUAT, D_STAND); hold(20)
    for t_air in (0.40, 0.45):
        bend(10, D_STAND, D_CROUCH); bend(6, D_CROUCH, D_STAND); flight(t_air)
        bend(6, D_STAND, D_CROUCH); bend(10, D_CROUCH, D_STAND); hold(20)

    T = len(plan)
    tt = np.arange(T) / FPS
    drift = np.zeros((T, 2, 3))                          # 다리(왼/오른) × xyz 느린 흔들림
    for leg in range(2):
        for c in (0, 2):                                 # 수평 방향(x, z)만
            for _ in range(3):
                f, ph = rng.uniform(0.4, 1.5), rng.uniform(0, 2 * np.pi)
                drift[:, leg, c] += 0.012 * np.sin(2 * np.pi * f * tt + ph)
    truth, world_obs, image = [], [], []
    spikes = np.zeros((T, 33), bool)                     # 정답: 어느 프레임·관절이 튀었나
    tilt = np.radians(4.0)
    Rz = np.array([[np.cos(tilt), -np.sin(tilt), 0], [np.sin(tilt), np.cos(tilt), 0], [0, 0, 1]])
    for i, (d, lift, fwd) in enumerate(plan):
        rel = body(d, fwd)
        hip_h = d + FOOT_H + lift                       # 바닥(y=0) 기준 엉덩이 높이
        true = rel + [0, hip_h, 0]
        truth.append(true)
        obs = rel.copy()
        for c in range(11, 33):                         # 팔다리 길이 ±3% 흔들림
            if c >= 13:
                obs[c] *= 1 + rng.normal(0, 0.03)
        obs += rng.normal(0, 0.01, obs.shape)
        for leg in range(2):                            # 무릎 아래(무릎·발목·뒤꿈치·발끝)에 느린 흔들림
            obs[[25 + leg, 27 + leg, 29 + leg, 31 + leg]] += drift[i, leg] * np.array([[0.5], [1], [1], [1]])
        if rng.random() < 0.06:                         # 튀는 값
            j = rng.integers(13, 33)
            obs[j] += rng.normal(0, 0.15 / np.sqrt(3), 3)
            spikes[i, j] = True
        world_obs.append(obs @ Rz.T)
        px = np.column_stack([640 + 400 * true[:, 0], 650 - 400 * true[:, 1], 400 * true[:, 2], np.ones(33)])
        px[:, :2] += rng.normal(0, 1.5, (33, 2))
        image.append(px)
    truth, world_obs, image = map(np.asarray, (truth, world_obs, image))

    missing = set(rng.choice(np.arange(5, len(plan) - 5), 4, replace=False).tolist()) | {60, 61, 62}
    rows = []
    for f in range(len(plan)):
        if f in missing:
            image[f] = np.nan
            continue
        for j in range(33):
            rows.append([f, j, *world_obs[f, j], 0.99])
    (ROOT / "data" / "raw_keypoints").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "synthetic").mkdir(parents=True, exist_ok=True)
    np.savez(ROOT / "data" / "raw_keypoints" / "synthetic_jump.npz", data=np.array(rows),
             image=image.astype(np.float32), fps=FPS, width=1280, height=720, total_frames=len(plan))
    np.save(ROOT / "data" / "synthetic" / "synthetic_jump_truth.npy", truth)
    np.save(ROOT / "data" / "synthetic" / "synthetic_jump_spikes.npy", spikes)
    print(f"synthetic_jump: {len(plan)} frames, 빈 프레임 {sorted(missing)}, "
          f"정답 최고 높이 {G * 0.40 ** 2 / 8 * 100:.1f}cm / {G * 0.45 ** 2 / 8 * 100:.1f}cm")


if __name__ == "__main__":
    main()
