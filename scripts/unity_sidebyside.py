"""
Unity에서 녹화한 영상 3개(원본 / 제공 코드 / 내 결과)를 가로로 붙여 비교 영상 하나로 만들기 (맥북에서 실행)

각 영상 위에 이름을 쓰고, 셋 중 가장 짧은 길이에 맞춘다. 보고서용 정지 화면도 한 장 저장한다.
사용: python unity_sidebyside.py raw.mp4 provided.mp4 ours.mp4 [--still 2.0]
결과: results/tornado_clip/unity_compare.mp4, results/tornado_clip/report/unity_frame.png
      (--still: 정지 화면을 뽑을 시각[초]. 점프 꼭대기 근처가 좋다. 4초 점프 구간 CSV면 약 2초)
"""
import argparse
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
LABELS = ["MediaPipe raw", "provided p1_2", "ours (post-processed)"]
COLORS = [(140, 140, 140), (47, 36, 209), (80, 160, 40)]   # BGR


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs=3)
    ap.add_argument("--still", type=float, default=2.0)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--name", default="tornado_clip")
    a = ap.parse_args()
    caps = [cv2.VideoCapture(v) for v in a.videos]
    fps = min(c.get(cv2.CAP_PROP_FPS) or 30 for c in caps)
    n = int(min(c.get(cv2.CAP_PROP_FRAME_COUNT) for c in caps))
    out_dir = ROOT / "results" / a.name
    (out_dir / "report").mkdir(parents=True, exist_ok=True)
    writer, still_i = None, int(a.still * fps)
    for i in range(n):
        frames = []
        for c, lab, col in zip(caps, LABELS, COLORS):
            ok, f = c.read()
            if not ok:
                break
            h, w = f.shape[:2]
            f = cv2.resize(f, (int(w * a.height / h), a.height))
            cv2.rectangle(f, (0, 0), (f.shape[1], 44), (255, 255, 255), -1)
            cv2.putText(f, lab, (14, 31), cv2.FONT_HERSHEY_SIMPLEX, 0.9, col, 2, cv2.LINE_AA)
            frames.append(f)
        if len(frames) < 3:
            break
        row = np.hstack(frames)
        if writer is None:
            writer = cv2.VideoWriter(str(out_dir / "unity_compare.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps,
                                     (row.shape[1], row.shape[0]))
        writer.write(row)
        if i == still_i:
            cv2.imwrite(str(out_dir / "report" / "unity_frame.png"), row)
    writer.release()
    print("→", out_dir / "unity_compare.mp4", "/", out_dir / "report" / "unity_frame.png")


if __name__ == "__main__":
    main()
