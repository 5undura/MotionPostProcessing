"""
Viser로 raw / 제공 코드 / 내 후처리 결과를 나란히 3D 재생 (과제 1번: 문제 찾기, 결과 화면 캡처용)

사용: python viser_compare.py synthetic_jump      → 브라우저에서 http://localhost:8080
      (Ctrl+C로 종료)
"""
import sys
import time
from pathlib import Path

import numpy as np
import viser

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
CONN = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24),
        (23, 25), (25, 27), (27, 29), (29, 31), (27, 31), (24, 26), (26, 28), (28, 30), (30, 32), (28, 32)]
PANELS = [("raw", (0.6, 0.6, 0.6), -1.4), ("prof", (0.82, 0.14, 0.18), 0.0), ("ours", (0.04, 0.41, 0.85), 1.4)]


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "synthetic_jump"
    seqs = {k: np.load(PROC / f"{name}_{k}.npy") for k, _, _ in PANELS}
    T = min(len(s) for s in seqs.values())
    server = viser.ViserServer(port=8080)
    server.scene.set_up_direction("+y")              # 데이터는 y가 위쪽 (Viser 기본은 z가 위)

    @server.on_client_connect
    def _(client):                                   # 정면에서 보는 시점으로 시작
        client.camera.position = (0.0, 1.3, 5.0)
        client.camera.look_at = (0.0, 0.9, 0.0)

    print("브라우저에서 http://localhost:8080  (왼쪽: raw, 가운데: 제공 코드, 오른쪽: 내 결과)")
    grid = np.linspace(-2.4, 2.4, 13)
    lines = [[[x, 0, -1], [x, 0, 1]] for x in grid] + [[[-2.4, 0, z], [2.4, 0, z]] for z in np.linspace(-1, 1, 6)]
    server.scene.add_line_segments("/floor", points=np.array(lines), colors=(0.8, 0.8, 0.8), line_width=1.0)
    play = server.gui.add_checkbox("play", True)
    slider = server.gui.add_slider("frame", 0, T - 1, 1, 0)
    handles = {}
    for k, col, dx in PANELS:
        handles[k] = server.scene.add_line_segments(f"/{k}", points=np.zeros((len(CONN), 2, 3)), colors=col,
                                                    line_width=4.0)
        server.scene.add_label(f"/{k}_label", k, position=(dx, 2.1, 0))
    fps = 30
    while True:
        if play.value:
            slider.value = (slider.value + 1) % T
        i = int(slider.value)
        for k, _, dx in PANELS:
            P = seqs[k][i] + [dx, 0, 0]
            handles[k].points = np.array([[P[a], P[b]] for a, b in CONN])
        time.sleep(1 / fps)


if __name__ == "__main__":
    main()
