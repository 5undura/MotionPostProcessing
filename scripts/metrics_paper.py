"""
논문에서 쓰는 평가 지표 (numpy로 다시 씀. 정의 출처는 함수마다 표기, 코드를 복사하지 않고 식만 옮김)

  jerk           WHAM (MIT) lib/eval/eval_utils.py compute_jitter 와 같은 정의:
                 위치의 3차 차분 × fps³ 크기의 평균을 10으로 나눔 → 단위 [10 m/s³]. 떨림(jitter) 지표
  skate_pct      GMD (MIT) data_loaders/humanml/utils/metrics.py calculate_skating_ratio 의 정의:
                 발이 바닥 근처(5cm 미만)인데 수평 속도(5프레임 평균)가 임계값을 넘는 프레임 비율 [%]
                 임계값: 원본 코드 값(0.5m/s)과 주석(20cm/s)이 달라서 우리는 0.2m/s로 정하고 명시함
  accel_err      VIBE/WHAM의 compute_error_accel 과 같은 정의 (식 3줄):
                 예측과 정답의 가속도(2차 차분 × fps²) 차이의 크기 평균 [m/s²]
  pa_mpjpe_cm    WHAM의 compute_similarity_transform 과 같은 정의 (Procrustes 정렬):
                 프레임마다 회전·크기·이동을 최적으로 맞춘 뒤 남는 관절 평균 오차 [cm]
                 → 기울기처럼 '몸 전체가 돌아간 오차'를 빼고 자세 자체의 오차만 봄
  slide_gt_mm    WHAM compute_foot_sliding 과 같은 정의:
                 정답에서 발이 프레임당 1cm 미만 움직인 프레임(= 진짜 디딘 프레임)에서
                 예측 발이 프레임당 움직인 거리 평균 [mm/프레임]
                 → 우리 접촉 판정이 맞아서 좋아 보이는 게 아님을 확인하는 용도
발 관절 번호는 우리 것(MediaPipe 29~32: 뒤꿈치·발끝)을 쓰므로 논문 숫자와 직접 비교는 못 하고 '정의만 같다'.
"""
import numpy as np

FEET = [29, 30, 31, 32]


def jerk(seq, fps):
    d3 = np.diff(seq, n=3, axis=0) * fps ** 3
    return float(np.linalg.norm(d3, axis=2).mean() / 10)


def skate_pct(seq, fps, height=0.05, speed=0.2, win=5):
    """seq는 바닥이 y=0인 좌표여야 함"""
    out = []
    for j in FEET:
        v = np.linalg.norm(np.diff(seq[:, j][:, [0, 2]], axis=0), axis=1) * fps
        v = np.convolve(v, np.ones(win) / win, mode="same")             # 5프레임 평균
        low = seq[1:, j, 1] < height
        out.append(low & (v > speed))
    return float(np.mean(out) * 100)


def accel_err(pred, gt, fps):
    a = np.diff(pred, 2, axis=0) * fps ** 2
    b = np.diff(gt, 2, axis=0) * fps ** 2
    return float(np.linalg.norm(a - b, axis=2).mean())


def procrustes(X, Y):
    """X를 Y에 맞추는 회전 R, 크기 s, 이동 t (Umeyama). X, Y: (N, 3)"""
    mx, my = X.mean(0), Y.mean(0)
    X0, Y0 = X - mx, Y - my
    U, S, Vt = np.linalg.svd(X0.T @ Y0)
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(U @ Vt))                            # 거울 뒤집기 방지
    R = (U @ D @ Vt).T
    s = (S * np.diag(D)).sum() / (X0 ** 2).sum()
    return s * X0 @ R.T + my


def pa_mpjpe_cm(pred, gt):
    return float(np.mean([np.linalg.norm(procrustes(p, g) - g, axis=1).mean() for p, g in zip(pred, gt)]) * 100)


def slide_gt_mm(pred, gt, thr=0.01):
    d_gt = np.linalg.norm(np.diff(gt[:, FEET], axis=0), axis=2)          # (T-1, 4)
    d_pr = np.linalg.norm(np.diff(pred[:, FEET][:, :, [0, 2]], axis=0), axis=2)
    still = d_gt < thr
    return float(d_pr[still].mean() * 1000)
