"""
[1단계] 내가 찍은 영상 → MediaPipe 관절 좌표

제공 코드 p1_create_raw_keypoints.py 와 같은 점
  - MediaPipe 설정 (model_complexity=2, smooth_landmarks=True, 신뢰도 0.5), world 좌표, y축 뒤집기
  - 저장 형식: npz의 "data" = [frame, landmark, x, y, z, visibility] 행
    → 제공된 p1_2_post_processing.py 로도 그대로 읽힘
달라진 점
  - 유튜브 URL 대신 data/videos/ 의 로컬 영상 처리
  - **2D 화면 좌표(pose_landmarks)도 함께 저장** ("image" 키, 픽셀 단위)
      world 좌표는 엉덩이가 항상 원점이라 '몸이 실제로 얼마나 떴는지'가 없음.
      카메라가 고정돼 있으면 화면 속 엉덩이·발 위치로 점프 높이와 발 접촉을 알 수 있다.
  - 사람이 안 잡힌 프레임은 "image"에 NaN으로 남겨, 몇 번째 프레임이 비었는지 알 수 있게 함
  - fps, 영상 크기도 저장

사용: python extract.py            (data/videos/*.mp4|mov → data/raw_keypoints/<이름>.npz)
"""
import argparse
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
VIDEO_DIR = ROOT / "data" / "videos"
OUT_DIR = ROOT / "data" / "raw_keypoints"
EXTS = (".mp4", ".mov", ".m4v", ".avi")


def extract(video_path, mp_smooth=True):
    """mp_smooth: MediaPipe 내부 스무딩(한 방향 One Euro). 제공 코드와 같게 기본 True.
    False로 뽑으면 '진짜 raw'와 비교할 수 있음 (보너스 실험)."""
    pose = mp.solutions.pose.Pose(static_image_mode=False, model_complexity=2, smooth_landmarks=mp_smooth,
                                  enable_segmentation=False, min_detection_confidence=0.5,
                                  min_tracking_confidence=0.5)
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    rows, image, w, h, idx = [], [], 0, 0, 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        res = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        if res.pose_world_landmarks:
            for i, lm in enumerate(res.pose_world_landmarks.landmark):
                rows.append([idx, i, lm.x, -lm.y, lm.z, lm.visibility])
            image.append([[l.x * w, l.y * h, l.z * w, l.visibility] for l in res.pose_landmarks.landmark])
        else:
            image.append(np.full((33, 4), np.nan).tolist())
        idx += 1
    cap.release()
    pose.close()
    return (np.asarray(rows, np.float64).reshape(-1, 6), np.asarray(image, np.float32),
            dict(fps=fps, width=w, height=h, total_frames=idx))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--no-mp-smooth", action="store_true",
                    help="MediaPipe 내부 스무딩 끄기 → 파일 이름 뒤에 _nosmooth (제공 코드 비교용 기본 추출은 그대로)")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    videos = sorted(p for p in VIDEO_DIR.glob("*") if p.suffix.lower() in EXTS)
    if not videos:
        raise SystemExit(f"영상이 없습니다: {VIDEO_DIR}")
    for v in videos:
        out = OUT_DIR / f"{v.stem}{'_nosmooth' if args.no_mp_smooth else ''}.npz"
        if out.exists() and not args.overwrite:
            print(f"[skip] {v.name}")
            continue
        rows, image, meta = extract(v, mp_smooth=not args.no_mp_smooth)
        meta["mp_smooth"] = not args.no_mp_smooth
        np.savez(out, data=rows, image=image, **meta)
        det = int(np.isfinite(image[:, 0, 0]).sum())
        print(f"[ok] {v.name}: {meta['total_frames']} frames @ {meta['fps']:.1f}fps, "
              f"{meta['width']}x{meta['height']}, 검출 {det / max(meta['total_frames'], 1) * 100:.0f}% → {out.name}")


if __name__ == "__main__":
    main()
