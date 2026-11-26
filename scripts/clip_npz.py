"""
긴 영상에서 쓸 구간만 잘라 새 관절 파일로 저장 (같은 형식이라 다른 스크립트는 그대로 사용)
사용: python clip_npz.py tornado_dJcLrZRc1Bc 128 148 --out tornado_clip
  → data/raw_keypoints/tornado_clip.npz  (프레임 번호는 0부터 다시 매김)
"""
import argparse

import numpy as np

from postprocess import RAW_DIR

ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("start_s", type=float)
ap.add_argument("end_s", type=float)
ap.add_argument("--out", required=True)
a = ap.parse_args()
z = np.load(RAW_DIR / f"{a.name}.npz", allow_pickle=True)
fps = float(z["fps"])
f0, f1 = int(a.start_s * fps), int(a.end_s * fps)
data = z["data"]
keep = (data[:, 0] >= f0) & (data[:, 0] < f1)
data = data[keep].copy()
data[:, 0] -= f0
meta = {k: z[k] for k in z.files if k not in ("data", "image")}
meta["total_frames"] = f1 - f0
np.savez(RAW_DIR / f"{a.out}.npz", data=data, image=z["image"][f0:f1], source=a.name, start_s=a.start_s, **meta)
print(f"{a.name} {a.start_s}~{a.end_s}s ({f1 - f0} frames @ {fps:g}fps) → {a.out}.npz")
