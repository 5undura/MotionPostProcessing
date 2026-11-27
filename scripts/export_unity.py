"""
Unity 비교용 CSV 만들기 (보너스: Unity로 시각화)

교수님 Unity 프로젝트(BlazePose 씬)는 제공 코드가 만든 `_target.csv`를 읽어 캐릭터를 움직인다.
같은 형식(frame, landmark, x, y, z, visibility)으로 세 가지를 만들어, 같은 장면을 캐릭터로 나란히 비교한다.
  raw      : MediaPipe 원본 (엉덩이가 항상 원점 → 캐릭터가 바닥에 반쯤 묻힘)
  provided : 제공 코드 p1_2 결과 (발이 바닥에 붙음, 점프가 사라짐)
  ours     : 내 후처리 결과 (떨림 제거, 뼈 길이 고정, 기울기 보정, 발 고정, 점프 높이 복원)

결과: unity/<이름>_{raw,provided,ours}.csv (전체)
      unity/<이름>_jump_{raw,provided,ours}.csv (가장 큰 점프 앞뒤 2초씩, 4초, 원본 60fps)
      unity/<이름>_jump30_{raw,provided,ours}.csv (같은 구간을 30fps로 솎아 냄)
입력: data/processed/<이름>_{raw,prof,ours}.npy, <이름>_info.json (postprocess.py 결과)
사용: python export_unity.py tornado_clip
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def write_csv(motion, path):
    T = len(motion)
    rows = np.column_stack([np.repeat(np.arange(T), 33), np.tile(np.arange(33), T), motion.reshape(-1, 3), np.ones(T * 33)])
    with open(path, "w", encoding="utf-8") as f:
        f.write("frame,landmark,x,y,z,visibility\n")
        for r in rows:
            f.write(f"{int(r[0])},{int(r[1])},{r[2]:.6f},{r[3]:.6f},{r[4]:.6f},{r[5]:.1f}\n")


def main(name):
    proc = ROOT / "data" / "processed"
    info = json.load(open(proc / f"{name}_info.json"))
    fps = info["fps"]
    seqs = {k: np.load(proc / f"{name}_{f}.npy") for k, f in (("raw", "raw"), ("provided", "prof"), ("ours", "ours"))}
    out = ROOT / "unity"
    out.mkdir(exist_ok=True)
    fl = max(info["flights"], key=lambda f: f["peak_lift_m"] if f["frames"] > 20 else f["frames"] / 100)
    mid = (fl["start"] + fl["end"]) // 2
    s, e = max(0, mid - int(2 * fps)), mid + int(2 * fps)
    for k, m in seqs.items():
        write_csv(m, out / f"{name}_{k}.csv")
        write_csv(m[s:e], out / f"{name}_jump_{k}.csv")
        write_csv(m[s:e:2], out / f"{name}_jump30_{k}.csv")   # 60fps → 30fps (Unity 재생이 느려 보이면 이걸 씀)
    meta = dict(source=name, fps=fps, frames=len(seqs["raw"]), jump_segment_frames=[s, e],
                jump_segment_seconds=[round(s / fps, 2), round(e / fps, 2)], flight=fl)
    json.dump(meta, open(out / f"{name}_meta.json", "w"), indent=1)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tornado_clip")
