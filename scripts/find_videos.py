"""
[영상 찾기] 유튜브 검색 → 저화질로 내려받기 → MediaPipe로 '쓸 만한 구간' 자동 검사

영상 고르는 조건 (우선순위 순, 대화에서 정한 기준)
  1. 사람이 잡힘 (한 명)                  → det     : 사람이 검출된 비율
  2. 머리~발끝 전신이 화면 안             → full    : 코·발목·뒤꿈치·발끝이 모두 화면 안에 있는 비율
  3. 장면 전환 없음                       → 구간을 컷 지점에서 나눔
  4. 카메라 고정                          → cam_px  : 사람 바깥 배경의 움직임(광학 흐름, px/초). 작을수록 고정
  5. 사람이 충분히 큼                     → size    : 사람 키(px) ÷ 화면 높이
  + 점프가 있는지                         → jumps   : 2D 발 높이로 본 '공중' 구간 수 (detect_contact와 같은 규칙)
영상마다 위 조건을 1초 단위로 재서, 조건을 모두 만족하는 가장 긴 연속 구간을 찾는다.

출력: data/video_search/<클래스>/<id>.mp4 (360p), results/video_search/<클래스>.md (표)
사용: python find_videos.py --cls tornado_kick --query "taekwondo tornado kick tutorial" --n 8
⚠ 클라우드 서버에서는 유튜브가 '봇 확인'으로 영상 다운로드를 막음 (검색만 됨) → 맥북에서 실행할 것.
   맥북: cd scripts && ../../.venv/bin/pip install yt-dlp && ../../.venv/bin/python find_videos.py ...
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
# node가 있으면 유튜브 JS 처리에 씀 (없어도 대부분 동작). yt-dlp는 pip install yt-dlp
YTDLP = [sys.executable, "-m", "yt_dlp", "--no-warnings"] + (["--js-runtimes", "node"] if shutil.which("node") else [])
HEAD = [0, 27, 28, 29, 30, 31, 32]      # 코, 발목, 뒤꿈치, 발끝


def search(query, n):
    out = subprocess.run(YTDLP + ["--flat-playlist", "--print", "%(id)s\t%(duration)s\t%(channel)s\t%(title)s",
                                  f"ytsearch{n}:{query}"], capture_output=True, text=True, timeout=300)
    rows = []
    for line in out.stdout.strip().splitlines():
        vid, dur, ch, title = line.split("\t", 3)
        rows.append(dict(id=vid, duration=float(dur) if dur not in ("NA", "None") else 0, channel=ch, title=title))
    return rows


def download(vid, folder, max_sec):
    path = folder / f"{vid}.mp4"
    if not path.exists():
        subprocess.run(YTDLP + ["-f", "bv*[height<=360][ext=mp4]/b[height<=360]/worst", "--download-sections",
                                f"*0-{max_sec}", "-o", str(path), f"https://www.youtube.com/watch?v={vid}"],
                       capture_output=True, timeout=600)
    return path if path.exists() else None


def analyze(path, sample_fps=6.0):
    import mediapipe as mp
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step = max(1, int(round(fps / sample_fps)))
    pose = mp.solutions.pose.Pose(model_complexity=1, smooth_landmarks=True)
    rec, prev_gray, prev_hist, i = [], None, None, 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % step:
            i += 1
            continue
        H, W = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        hist = cv2.calcHist([cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)], [0, 1], None, [16, 16], [0, 180, 0, 256])
        cv2.normalize(hist, hist)
        cut = prev_hist is not None and cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA) > 0.5
        res = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        r = dict(t=i / fps, det=False, full=False, size=0.0, cam=np.nan, cut=bool(cut), foot_y=np.nan, leg=np.nan)
        mask = np.full(gray.shape, 255, np.uint8)
        if res.pose_landmarks:
            P = np.array([[l.x * W, l.y * H] for l in res.pose_landmarks.landmark])
            r["det"] = True
            r["full"] = bool(np.all((P[HEAD, 0] > 0) & (P[HEAD, 0] < W) & (P[HEAD, 1] > 0) & (P[HEAD, 1] < H)))
            r["size"] = float((P[29:33, 1].max() - P[0, 1]) / H)
            r["foot_y"] = float(P[29:33, 1].max())
            r["leg"] = float(np.linalg.norm(P[[23, 24]].mean(0) - P[[27, 28]].mean(0)))
            x0, y0 = np.maximum(P.min(0) - 0.1 * W, 0).astype(int)
            x1, y1 = np.minimum(P.max(0) + 0.1 * W, [W, H]).astype(int)
            mask[y0:y1, x0:x1] = 0                                     # 사람 영역은 빼고 배경만
        if prev_gray is not None and not cut:
            pts = cv2.goodFeaturesToTrack(prev_gray, 200, 0.01, 8, mask=mask)
            if pts is not None and len(pts) > 10:
                nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev_gray, gray, pts, None)
                d = np.linalg.norm((nxt - pts)[st[:, 0] == 1], axis=-1)
                if len(d):
                    r["cam"] = float(np.median(d) * sample_fps)            # px/초
        rec.append(r)
        prev_gray, prev_hist = gray, hist
        i += 1
    cap.release()
    pose.close()
    return rec, sample_fps


def storyboard_frames(vid, folder):
    """[클라우드용] 유튜브가 영상은 막아도 '미리보기 썸네일 묶음(storyboard)'은 줌 → 약 2초에 1장, 320x180.
    발차기 순간은 못 잡지만 '전신이 보이나·한 명인가·카메라가 고정인가'는 판단 가능."""
    import email
    path = folder / f"{vid}.mhtml"
    if not path.exists():
        subprocess.run(YTDLP + ["--extractor-args", "youtube:player_client=web_safari", "-f", "sb0",
                                "-o", str(path), f"https://www.youtube.com/watch?v={vid}"], capture_output=True, timeout=600)
    if not path.exists():
        return []
    msg = email.message_from_bytes(path.read_bytes())
    tiles = []
    for part in msg.walk():
        if part.get_content_type().startswith("image/"):
            sheet = cv2.imdecode(np.frombuffer(part.get_payload(decode=True), np.uint8), 1)
            h, w = sheet.shape[:2]
            for r in range(h // 180):
                for c in range(w // 320):
                    tile = sheet[r * 180:(r + 1) * 180, c * 320:(c + 1) * 320]
                    if tile.mean() > 5:                                   # 마지막 장의 빈 칸 제외
                        tiles.append(tile)
    return tiles


def analyze_frames(frames, sample_fps):
    """analyze()와 같은 검사를 이미 있는 프레임 목록에 대해"""
    import mediapipe as mp
    pose = mp.solutions.pose.Pose(static_image_mode=True, model_complexity=1)
    rec, prev_gray, prev_hist = [], None, None
    for k, frame in enumerate(frames):
        H, W = frame.shape[:2]
        big = cv2.resize(frame, (W * 2, H * 2))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        hist = cv2.calcHist([cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)], [0, 1], None, [16, 16], [0, 180, 0, 256])
        cv2.normalize(hist, hist)
        cut = prev_hist is not None and cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA) > 0.5
        res = pose.process(cv2.cvtColor(big, cv2.COLOR_BGR2RGB))
        r = dict(t=k / sample_fps, det=False, full=False, size=0.0, cam=np.nan, cut=bool(cut), foot_y=np.nan, leg=np.nan)
        if res.pose_landmarks:
            P = np.array([[l.x * W, l.y * H] for l in res.pose_landmarks.landmark])
            r.update(det=True, size=float((P[29:33, 1].max() - P[0, 1]) / H),
                     full=bool(np.all((P[HEAD] > 0).all(1) & (P[HEAD, 0] < W) & (P[HEAD, 1] < H))))
        if prev_gray is not None and not cut:                             # 2초 간격이라 배경 차이로 대략만 봄
            r["cam"] = float(np.abs(gray[:40].astype(float) - prev_gray[:40]).mean())
        rec.append(r)
        prev_gray, prev_hist = gray, hist
    pose.close()
    return rec


def best_segment(rec, sfps, min_size=0.45, max_cam=8.0):
    """조건을 모두 만족하는 샘플이 끊기지 않고 이어지는 가장 긴 구간 (컷에서 끊음)"""
    good = [r["det"] and r["full"] and r["size"] >= min_size and not r["cut"]
            and (np.isnan(r["cam"]) or r["cam"] <= max_cam) for r in rec]
    best, start = (0, 0), None
    for k, g in enumerate(good + [False]):
        if g and start is None:
            start = k
        if not g and start is not None:
            if k - start > best[1] - best[0]:
                best = (start, k)
            start = None
    s, e = best
    seg = rec[s:e]
    if not seg:
        return None
    fy = np.array([r["foot_y"] for r in seg])
    leg = np.nanmedian([r["leg"] for r in seg])
    ground = np.nanpercentile(fy, 90)
    air = fy < ground - 0.08 * leg                                     # 발이 다리 길이 8% 이상 떠 있음
    jumps = int(np.sum(np.diff(np.r_[0, air.astype(int)]) == 1))
    return dict(start_s=round(seg[0]["t"], 1), end_s=round(seg[-1]["t"], 1), length_s=round(len(seg) / sfps, 1),
                size=round(float(np.mean([r["size"] for r in seg])), 2),
                cam_px=round(float(np.nanmedian([r["cam"] for r in seg])), 1), jumps=jumps)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cls", required=True)
    ap.add_argument("--query", required=True)
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--max-sec", type=int, default=240, help="영상 앞부분 몇 초까지만 받을지")
    ap.add_argument("--max-dur", type=float, default=None, help="이보다 긴 영상은 건너뜀 (긴 영상은 미리보기가 성겨서 판단 불가)")
    ap.add_argument("--append", action="store_true", help="기존 결과에 이어 붙이기 (같은 영상은 건너뜀)")
    ap.add_argument("--storyboard", action="store_true",
                    help="영상 대신 미리보기 썸네일(약 2초에 1장)로 검사. 클라우드 서버처럼 다운로드가 막힌 곳용")
    a = ap.parse_args()
    folder = ROOT / "data" / "video_search" / a.cls
    folder.mkdir(parents=True, exist_ok=True)
    out_dir = ROOT / "results" / "video_search"
    out_dir.mkdir(parents=True, exist_ok=True)
    jpath = out_dir / f"{a.cls}.json"
    rows = json.load(open(jpath)) if a.append and jpath.exists() else []
    seen = {r["id"] for r in rows}
    for v in search(a.query, a.n):
        if v["id"] in seen or (a.max_dur and v["duration"] > a.max_dur):
            continue
        seen.add(v["id"])
        if a.storyboard:
            tiles = storyboard_frames(v["id"], folder)
            if not tiles:
                print(f"[fail] {v['id']} 미리보기 없음")
                continue
            sfps = len(tiles) / max(v["duration"], 1)
            v["sec_per_frame"] = round(1 / sfps, 1)            # 미리보기 간격. 3초보다 크면 구간 판단을 믿기 어려움
            rec = analyze_frames(tiles, sfps)
            seg = best_segment(rec, sfps, min_size=0.35, max_cam=25.0)
            if seg:
                seg["jumps"] = None                                           # 2초 간격이라 점프는 못 셈
                k0, k1 = int(seg["start_s"] * sfps), int(seg["end_s"] * sfps) + 1
                sheet = np.vstack([np.hstack(tiles[i:i + 4] + [np.zeros_like(tiles[0])] * (4 - len(tiles[i:i + 4])))
                                   for i in range(k0, min(k1, k0 + 16), 4)])
                cv2.imwrite(str(out_dir / f"{a.cls}_{v['id']}.jpg"), sheet)
            row = dict(v, det=round(np.mean([r["det"] for r in rec]), 2), full=round(np.mean([r["full"] for r in rec]), 2),
                       cuts=int(sum(r["cut"] for r in rec)), seg=seg)
            rows.append(row)
            print(f"[{a.cls}] {v['id']} det {row['det']:.0%} full {row['full']:.0%} best {seg} | {v['title'][:50]}")
            continue
        path = download(v["id"], folder, a.max_sec)
        if path is None:
            print(f"[fail] {v['id']} 다운로드 실패 (클라우드 서버라면 유튜브 봇 확인 때문. 맥북에서 실행)")
            continue
        rec, sfps = analyze(path)
        seg = best_segment(rec, sfps)
        row = dict(v, det=round(np.mean([r["det"] for r in rec]), 2), full=round(np.mean([r["full"] for r in rec]), 2),
                   cuts=int(sum(r["cut"] for r in rec)), seg=seg)
        rows.append(row)
        print(f"[{a.cls}] {v['id']} det {row['det']:.0%} full {row['full']:.0%} cuts {row['cuts']} best {seg} | {v['title'][:50]}")
    json.dump(rows, open(out_dir / f"{a.cls}.json", "w"), indent=1, ensure_ascii=False)
    md = ["| id | 채널 | 제목 | 미리보기 간격(s) | 사람 검출 | 전신 | 컷 수 | 가장 긴 좋은 구간 | 길이(s) | 사람 크기 | 카메라 움직임(px/s) | 점프 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: -(r["seg"] or {}).get("length_s", 0)):
        s = r["seg"] or {}
        md.append(f"| [{r['id']}](https://youtu.be/{r['id']}) | {r.get('channel', '')[:20]} | {r['title'][:40]} | {r.get('sec_per_frame', '-')} | {r['det']:.0%} | {r['full']:.0%} | {r['cuts']} | "
                  f"{s.get('start_s', '-')}~{s.get('end_s', '-')}s | {s.get('length_s', 0)} | {s.get('size', '-')} | "
                  f"{s.get('cam_px', '-')} | {s.get('jumps', '-')} |")
    open(out_dir / f"{a.cls}.md", "w").write("\n".join(md) + "\n")
    print(f"→ {out_dir / (a.cls + '.md')}")


if __name__ == "__main__":
    main()
