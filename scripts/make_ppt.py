"""
교수님 PPT 템플릿(report/template.pptx)의 2~5쪽을 결과로 채워 report/Assignment_3D_motiondata.pptx 로 저장한다.
숫자는 모두 results/<이름>/ablation.json 에서 읽는다.
보충 설명은 발표자 노트에 짧게 넣는다. 도형은 3쪽 좌우 상자만 쓰고 나머지는 여백과 줄 맞춤으로 배치한다.
(순서: postprocess.py → evaluate.py → ablation.py → report_figs.py → make_ppt.py)
사용: python make_ppt.py tornado_clip synthetic_jump
  첫 번째 = 실제 영상(본문), 두 번째 = 정답이 있는 가짜 데이터(검증용)
"""
import json

import numpy as np
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
BLUE, RED, GREEN = RGBColor(0x00, 0x6C, 0xB8), RGBColor(0xD1, 0x24, 0x2F), RGBColor(0x1A, 0x7F, 0x37)
INK, MUTED, TINT, WHITE = RGBColor(0x1F, 0x29, 0x37), RGBColor(0x5B, 0x64, 0x70), RGBColor(0xEE, 0xF5, 0xFB), RGBColor(255, 255, 255)


# ------------------------------------------------------------------ 도우미
def clear_body(slide):
    """템플릿의 안내 문구 3줄(TextBox 33/2/3)만 지우고 머리글·쪽번호는 남김"""
    for sh in list(slide.shapes):
        if sh.name in ("TextBox 33", "TextBox 2", "TextBox 3"):
            sh._element.getparent().remove(sh._element)


def text(slide, x, y, w, h, paras, size=12, color=INK, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT, font=None, space=4):
    """paras: 문자열 또는 [(글자, {bold, color, size})...] 리스트의 리스트"""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, 0)
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space)
        for run_text, o in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run()
            r.text = run_text
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", False)
            r.font.color.rgb = o.get("color", color)
            if font or o.get("font"):
                r.font.name = o.get("font", font)
    return tb


def notes(slide, lines):
    """발표자 노트: 슬라이드에 다 못 쓴 설명"""
    slide.notes_slide.notes_text_frame.text = "\n".join(lines)


def table(slide, x, y, w, rows, col_w, size=11, row_h=0.32, left_cols=2, bold_cells=(), red_cells=()):
    """bold_cells: 파란 굵은 글씨, red_cells: 빨간 굵은 글씨 (칸 바탕색은 쓰지 않음)"""
    t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows))).table
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, v in enumerate(row):
            c = t.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.08)
            c.margin_top = c.margin_bottom = Inches(0.02)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.fill.solid()
            c.fill.fore_color.rgb = BLUE if i == 0 else (TINT if i % 2 == 0 else WHITE)
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j < left_cols else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(v)
            r.font.size = Pt(size)
            r.font.bold = i == 0 or (i, j) in bold_cells or (i, j) in red_cells
            r.font.color.rgb = WHITE if i == 0 else RED if (i, j) in red_cells else BLUE if (i, j) in bold_cells else INK
    return t


def panel(slide, x, y, w, h):
    """연한 바탕의 큰 상자 (3쪽 좌우 구분용, 테두리 없음)"""
    from pptx.enum.shapes import MSO_SHAPE
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = TINT
    sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def picture(slide, path, x, y, w=None, h=None):
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y),
                                    Inches(w) if w else None, Inches(h) if h else None)


# ------------------------------------------------------------------ 슬라이드
AUTHOR = "하지운 20225184"


def num(v):
    """표에 넣을 숫자: 없으면 '-', 0은 '0', 1 미만은 소수 둘째, 100 미만은 소수 첫째, 그 이상은 정수"""
    if v is None:
        return "-"
    if v == 0:
        return "0"
    return f"{v:.2f}" if abs(v) < 1 else f"{v:.1f}" if abs(v) < 100 else f"{v:.0f}"


def jumps(r):
    return " / ".join(f"{v:.0f}" for v in r.get("jump_cm", []))


def main(name, synth):
    res, sres = ROOT / "results" / name, ROOT / "results" / synth
    A, SA = json.load(open(res / "ablation.json")), json.load(open(sres / "ablation.json"))
    R, SR = A["rows"], SA["rows"]
    info = json.load(open(ROOT / "data" / "processed" / f"{name}_info.json"))
    z = np.load(ROOT / "data" / "raw_keypoints" / f"{name}.npz", allow_pickle=True)
    src = str(z["source"]) if "source" in z.files else name
    t0 = float(z["start_s"]) if "start_s" in z.files else 0.0
    vid = src.split("_")[-1]
    dur, fps = len(info["frames"]) / info["fps"], info["fps"]
    det = float(np.isfinite(z["image"][:, 0, 0]).mean() * 100)
    a0, p1, a8 = R["A0 raw"], R["A1 provided"], R["A8 +flight"]
    sp, s8 = SR["A1 provided"], SR["A8 +flight"]
    n_jump = len(a8["jump_cm"])
    jit_up = (p1["jitter_ms2"] / a0["jitter_ms2"] - 1) * 100
    # P6: 화면 속 다리 길이(엉덩이 중심~발목 중심, px). 평소 값(중앙값)과 점프마다 ±0.5초 안의 최솟값
    img = z["image"][:, :, :2].astype(float)
    leg2d = np.linalg.norm(img[:, [23, 24]].mean(1) - img[:, [27, 28]].mean(1), axis=1)
    leg_med = float(np.nanmedian(leg2d))
    h = int(0.5 * fps)
    leg_min = [float(np.nanmin(leg2d[max(0, f["start"] - h):f["end"] + h])) for f in info["flights"]]
    broke = [m for m in leg_min if m < 0.3 * leg_med]          # 평소의 30% 아래로 무너진 점프
    L, W = 0.5, 12.33                       # 본문 왼쪽 여백과 폭 (모든 쪽 공통)

    prs = Presentation(ROOT / "report" / "template.pptx")
    # 1쪽 표지: 이름·학번 (제목 아래)
    text(prs.slides[0], 0.74, 4.45, 6.0, 0.5, [[(AUTHOR, {"bold": True, "size": 20, "color": WHITE})]])
    s2, s3, s4, s5 = (prs.slides[i] for i in (1, 2, 3, 4))
    for s in (s2, s3, s4, s5):
        clear_body(s)

    # 배치 기준: 왼쪽 여백 L, 본문 폭 W, 본문 시작 TOP, 덩어리 사이 간격 GAP (모든 쪽 공통)
    TOP, GAP = 1.5, 0.25

    # ---------- 2쪽: 데이터 + 문제 찾기 (실제 영상)
    text(s2, L, TOP, W, 0.75, [
        [("데이터  ", {"bold": True, "color": BLUE}),
         (f"파이널 프로젝트 클래스 '회오리(점프) 발차기' 튜토리얼 영상 (youtu.be/{vid}), 고정 카메라 구간 "
          f"{t0:.0f}~{t0 + dur:.0f}초 ({dur:.0f}초, {fps:.0f}fps, {len(info['frames'])}프레임), 사람 검출 {det:.1f}%", {})],
        [("추출  ", {"bold": True, "color": BLUE}),
         ("scripts/extract.py (MediaPipe Pose 0.10.21): 관절 33개 3D world 좌표[m, 원점 = 엉덩이] + 2D 화면 좌표[px]. "
          "주황 = 점프로 판정된 4번", {})]], size=12)
    picture(s2, res / "report" / "fig_problems_real.png", L, 2.45, w=W)          # 12.33 x 2.15
    rows = [["#", "찾은 문제", "원인", "이 영상에서 잰 값"],
            ["P1", "바닥이 없어 점프 높이 정보가 없음", "world 좌표는 엉덩이가 항상 원점", "모든 프레임 엉덩이 y ≈ 0"],
            ["P2", "떨림, 가끔 튀는 값", "프레임마다 따로 추정", f"관절 가속도 {a0['jitter_ms2']:.1f} m/s², 상위 0.1% {a0['spike_ms2']:.0f}"],
            ["P3", "뼈 길이가 계속 변함", "3D 깊이 추정 오차", f"뼈 길이 변동계수 평균 {a0['bone_cv_pct']:.1f}%"],
            ["P4", "몸이 기울어짐", "카메라가 위에서 내려다봄", f"서 있을 때 {a0['tilt_deg']:.1f}°"],
            ["P5", "디딘 발이 미끄러짐", "발 위치가 프레임마다 흔들림", f"닿은 발 수평 속도 {a0['slide_cms']:.0f} cm/s"],
            ["P6", "회전할 때 다리를 놓침", "몸이 돌며 두 다리가 겹침", f"화면 속 다리 {leg_med:.0f} → {min(broke):.0f}~{max(broke):.0f}px (점프 {len(leg_min)}번 중 {len(broke)}번)"]]
    table(s2, L, 2.45 + 2.15 + GAP, W, rows, [0.6, 3.9, 3.7, 4.13], size=12, row_h=0.32, left_cols=4)
    notes(s2, [
        "2쪽 메모",
        f"영상 전체 중 카메라 고정 구간 {t0:.0f}~{t0 + dur:.0f}초만 잘라 씀. 이 구간에 점프 {n_jump}번",
        "world 좌표는 엉덩이가 항상 원점이라 뛰어도 엉덩이 높이가 안 변함 (P1)",
        "그래프 P2: 왼쪽 손목 원본에서 6Hz로 부드럽게 한 값을 뺀 것. 실제 팔 동작은 빠지고 떨림만 남음",
        f"그래프 P3: 왼쪽 정강이 길이. 표의 {a0['bone_cv_pct']:.1f}%는 팔다리 뼈 전체의 변동계수 평균",
        f"그래프 P6: 2D 화면의 엉덩이~발목 길이. 평소 {leg_med:.0f}px, 점프 때 최솟값 " + " / ".join(f"{m:.0f}" for m in leg_min) + "px. 입력이 틀린 것이라 후처리로 못 고침",
        "주황 띠 = 발이 땅에서 떨어진 구간. 문제는 점프하며 도는 순간에 커짐"])

    # ---------- 3쪽: 후처리 방법 (왼쪽 상자 = 제공 코드, 오른쪽 상자 = 내 방법, 절반씩)
    BG, BH = 0.2, 5.15                       # 두 상자 사이 간격, 상자 높이
    bw = (W - BG) / 2
    lx, rx = L, L + bw + BG
    for x in (lx, rx):
        panel(s3, x, TOP, bw, BH)
    P = 0.3                                  # 상자 안쪽 여백
    iw = bw - 2 * P
    text(s3, lx + P, TOP + 0.2, iw, 0.4, [[("필수: 제공된 후처리 방법", {"bold": True, "color": BLUE, "size": 17})]])
    text(s3, lx + P, TOP + 0.62, iw, 0.3, ["p1_2_post_processing.py (수정 없이 그대로 불러와 실행)"], size=11, color=MUTED)
    text(s3, lx + P, TOP + 1.1, iw, 1.0, [
        "foot_y = min(y[31], y[32])  # 발끝", "y = y - foot_y  # 매 프레임", "y = max(y, 0)   # 0 아래 자르기"],
        size=12, font="Courier New")
    text(s3, lx + P, TOP + 2.3, iw, 2.7, [
        [("+ ", {"bold": True, "color": GREEN}), ("바닥이 생김: 발이 y = 0 위에 섬", {})],
        [("+ ", {"bold": True, "color": GREEN}), ("발이 땅에 닿아 있을 땐 정확", {})],
        [("− ", {"bold": True, "color": RED}), ("공중에서도 몸을 바닥으로 끌어내려 점프가 사라짐 (P1)", {})],
        [("− ", {"bold": True, "color": RED}), ("발끝만 기준이라 뒤꿈치가 0 아래로 내려가면 잘려서 발 모양이 찌그러짐", {})],
        [("− ", {"bold": True, "color": RED}), ("떨림·뼈 길이·기울기·발 미끄러짐은 그대로 (P2–P5)", {})]],
        size=13, space=12)
    text(s3, rx + P, TOP + 0.2, iw, 0.4, [[("보너스: 직접 만든 후처리  ", {"bold": True, "color": BLUE, "size": 17}),
                                           ("scripts/postprocess.py", {"color": MUTED, "size": 11})]])
    steps = [("빈 프레임 보간", "건너뛰지 않고 앞뒤 프레임으로 선형 보간 (이 영상은 빈 프레임 없음)", ""),
             ("튀는 값 제거", "앞뒤 7프레임 중앙값에서 너무 먼 값은 중앙값으로 (Hampel)", "P2"),
             ("떨림 제거", "Butterworth 6Hz 필터를 앞→뒤, 뒤→앞 (시간 지연 없음)", "P2"),
             ("뼈 길이 고정", "뼈마다 영상 전체 중앙값 길이로, 방향은 유지", "P3"),
             ("기울기 보정", "서 있을 때 '발 → 엉덩이'가 정확히 위(+y)가 되게 회전", "P4"),
             ("디딘 발 고정", "닿아서 멈춘 발은 제자리에 고정, 무릎은 IK로 다시 계산", "P5"),
             ("발 접촉 기반 높이", "닿은 프레임은 최저 발 = 0, 공중은 화면에서 잰 높이", "P1")]
    pitch = 0.63
    for i, (title, desc, fix) in enumerate(steps):
        y = TOP + 0.75 + i * pitch
        text(s3, rx + P, y, 0.35, 0.4, [[(str(i + 1), {"bold": True, "color": BLUE, "size": 16})]])
        head = [(title, {"bold": True, "size": 13})]
        if fix:
            head.append((f"   {fix}", {"bold": True, "color": RED, "size": 12}))
        text(s3, rx + P + 0.38, y, iw - 0.38, 0.55, [head, desc], size=11, space=1)
    text(s3, L, TOP + BH + 0.12, W, 0.5, [
        "근거: 보간, Butterworth 6Hz, 뼈 길이 고정은 FreeMoCap과 Pose2Sim, 튀는 값 제거는 Pose2Sim, 발 접촉은 WHAM과 PhysCap 방식을 따름",
        "모든 단계는 --no-outlier, --no-footlock 등으로 끌 수 있어서 한 단계씩 켜며 비교함 (5쪽)"], size=11, color=MUTED)
    notes(s3, [
        "3쪽 메모",
        "제공 코드: 매 프레임 '가장 낮은 발끝 = 바닥'으로 가정. 서 있을 땐 맞고 공중에선 틀림",
        "기준이 발끝(31, 32)뿐이라 뒤꿈치가 더 낮으면 0 아래로 내려갔다가 잘림",
        "내 방법은 제공 코드의 '닿은 발 = 바닥'은 그대로 두고 앞뒤에 단계를 붙임",
        "튀는 값 제거를 필터 앞에 둠: 튄 값이 주변으로 번지지 않게",
        "필터를 앞뒤로 두 번: 한 방향만 걸면 동작이 늦어짐",
        "발 고정: 닿아서 멈춘 발만. 무릎은 IK로 다시 계산",
        "높이: 닿음 판정은 2D 화면에서 발이 멈췄는지로. 공중 높이는 2D 화면의 '바닥선 → 엉덩이'를 미터로 바꿔 씀 (3D엔 높이 정보가 없음)",
        "오른쪽 끝 P 번호 = 2쪽 표의 문제 번호"])

    # ---------- 4쪽: 필수 비교 raw vs provided (실제 영상)
    pj = p1["jump_cm"]
    stats = [(f"{min(pj):.0f}~{max(pj):.0f} cm",
              f"제공 코드가 남긴 점프 높이 (점프 4번). 체공이 바닥으로 눌림 (내 방법: {min(a8['jump_cm']):.0f}~{max(a8['jump_cm']):.0f} cm)"),
             (f"+{jit_up:.0f} %",
              f"떨림 {a0['jitter_ms2']:.1f} → {p1['jitter_ms2']:.1f} m/s²: 매 프레임 몸 전체를 옮겨서 발의 떨림이 모든 관절로 퍼짐"),
             (f"{p1['clamp_pct']:.1f} %", "뒤꿈치·발끝 값이 바닥 아래로 내려가 0으로 잘림. 발 모양이 찌그러짐")]
    cw = (W - 2 * 0.4) / 3                                   # 3칸, 칸 사이 0.4
    for i, (big, lab) in enumerate(stats):
        x = L + i * (cw + 0.4)
        text(s4, x, TOP - 0.05, cw, 0.45, [[(big, {"bold": True, "size": 22, "color": RED})]])
        text(s4, x, TOP + 0.4, cw, 0.5, [lab], size=11)
    gy, gw = TOP + 1.05, 6.6
    gh = gw * 2.5 / 7.4
    picture(s4, res / "report" / "fig_provided.png", L, gy, w=gw)
    vx = L + gw + 0.4
    text(s4, vx, gy + 0.05, L + W - vx, gh, [
        [("적용 전 → 후 (같은 영상)", {"bold": True, "color": BLUE, "size": 15})],
        [("잘 되는 것: ", {"bold": True, "color": GREEN}), ("서 있을 때 발이 바닥 위에 섬 (원본은 엉덩이가 항상 0)", {})],
        [("안 되는 것: ", {"bold": True, "color": RED}),
         (f"점프 4번이 모두 바닥에 붙음. 회전 중 다리를 놓친 프레임(그래프 {t0 + 29:.0f}초)에선 엉덩이가 0.1m까지 꺼짐", {})],
        [("원인: ", {"bold": True}), ("world 좌표엔 몸의 높이가 없고, 매 프레임 '가장 낮은 발 = 바닥'이라고 가정함", {})]],
        size=12, space=6)
    unity_png = res / "report" / "unity_frame.png"
    if unity_png.exists():
        # 보너스: Unity 캐릭터 비교 정지 화면 (unity_sidebyside.py가 만든 그림). 그래프 아래, 같은 왼쪽 선에 맞춤
        from PIL import Image
        iw, ih = Image.open(unity_png).size
        uy = gy + gh + GAP
        uh = 7.15 - uy
        uw = uh * iw / ih
        picture(s4, unity_png, L, uy, w=uw, h=uh)
        ux = L + uw + 0.3
        text(s4, ux, uy + 0.05, L + W - ux, uh, [
            [("Unity 시각화 (보너스)", {"bold": True, "color": BLUE, "size": 12})],
            "교수님 BlazePose 씬에서 원본 / 제공 코드 / 내 결과 CSV를 같은 카메라로 재생해 나란히 녹화",
            f"(results/{name}/unity_compare.mp4, Viser 비교는 compare.mp4)"], size=11, color=MUTED)
    notes(s4, [
        "4쪽 메모",
        "회색 = 원본(엉덩이 항상 0), 빨강 = 제공 코드 적용 후. 서 있을 때 약 0.8m로 바닥이 생김",
        f"점프(주황 띠)에서 빨간 선이 안 솟음. 남은 높이 {jumps(p1)} cm, 내 방법 {jumps(a8)} cm",
        f"{t0 + 29:.0f}초 급락: 회전 중 MediaPipe가 다리를 놓쳐(P6) 무너진 발을 바닥으로 씀",
        f"떨림 +{jit_up:.0f}%: 몸 전체를 발끝 높이만큼 매 프레임 옮겨서 발끝 떨림이 모든 관절에 더해짐",
        f"잘린 값 {p1['clamp_pct']:.1f}%는 발 관절 기준 (ablation.json). 발끝만 기준이라 뒤꿈치가 더 낮을 때 생김",
        "Unity: 가장 높은 점프의 최고점 근처 정지 화면. 내 결과만 떠 있음"])

    # ---------- 5쪽: 한 단계씩 (실제 영상) + 가짜 데이터 검증
    for sh_ in s5.shapes:
        if sh_.has_text_frame and sh_.text_frame.text.strip() == "Results & Evaluation":
            sh_.text_frame.paragraphs[0].runs[0].text = "Results & Evaluation: 한 단계씩 바꾸기"
    order = [k for k in R if k != "A9 +ballistic"]
    change = {"A0 raw": "MediaPipe 원본", "A1 provided": "제공 코드 p1_2", "A2 +gap/heel": "+ 보간, 뒤꿈치, 자르기 없음",
              "A3 +smooth": "+ 떨림 제거", "A4 +outlier": "+ 튀는 값 제거", "A5 +bones": "+ 뼈 길이 고정",
              "A6 +level": "+ 기울기 보정", "A7 +footlock": "+ 디딘 발 고정", "A8 +flight": "+ 발 접촉 기반 높이"}
    head_ = ["단계", "바꾼 것 (윗줄 대비)", "떨림 [m/s²]", "가속도 상위 0.1%", "발 미끄러짐 [cm/s]", "뼈 길이 변동 [%]",
             "바닥 아래 [%]", "기울기 [°]", "점프 4번 [cm]"]
    cols = ["jitter_ms2", "spike_ms2", "slide_cms", "bone_cv_pct", "clamp_pct", "tilt_deg"]
    target = {"A2 +gap/heel": [6], "A3 +smooth": [2], "A4 +outlier": [3], "A5 +bones": [5], "A6 +level": [7],
              "A7 +footlock": [4], "A8 +flight": [8]}
    rows, bold, red = [head_], set(), set()
    for i, k in enumerate(order, 1):
        r = R[k]
        rows.append([k.split()[0], change[k]] + [num(r.get(c)) for c in cols] + [jumps(r) or "-"])
        bold.update((i, j) for j in target.get(k, []))
        if k == "A1 provided":
            red.update({(i, 2), (i, 6), (i, 8)})
    rh = 0.275
    table(s5, L, TOP, W, rows, [0.55, 2.5, 1.05, 1.6, 1.65, 1.45, 1.2, 0.9, 1.43], size=11, row_h=rh,
          bold_cells=bold, red_cells=red)
    ny = TOP + rh * len(rows) + 0.1
    text(s5, L, ny, W, 0.25, [
        "파란 굵은 글씨는 그 단계가 겨냥한 지표. A1~A7은 공중 높이를 복원하지 않아 점프 값이 0 근처에서 오르내린다 (A4의 -2도 그 때문)."],
        size=11, color=MUTED)
    fy, fw, fh = ny + 0.25 + 0.15, 3.1, 2.2                  # 그림 두 장을 왼쪽에 나란히 (왼쪽 = 실제 영상, 오른쪽 = 가짜 데이터)
    picture(s5, res / "report" / "fig_hip_ours.png", L, fy, w=fw)
    picture(s5, sres / "report" / "fig_hip_ours.png", L + fw + 0.15, fy, w=fw)
    lx = L + 2 * fw + 0.15 + 0.4
    text(s5, lx, fy + 0.05, L + W - lx, fh, [
        [("실제 영상 (왼쪽 그래프): ", {"bold": True, "color": BLUE}),
         (f"각 단계는 자기 지표를 줄였고 점프는 A8에서만 살아남. 다만 뼈 길이 고정과 높이 복원은 가속도 상위 0.1%를 다시 키움 "
          f"(A5 {R['A4 +outlier']['spike_ms2']:.0f} → {R['A5 +bones']['spike_ms2']:.0f}, "
          f"A8 {R['A7 +footlock']['spike_ms2']:.0f} → {R['A8 +flight']['spike_ms2']:.0f}). A8은 2D에서 잰 높이의 잡음이 들어오기 때문", {})],
        [("가짜 데이터 (오른쪽 그래프, 같은 코드, 스쿼트 + 점프 2번): ", {"bold": True, "color": BLUE}),
         (f"공중 엉덩이 오차 {sp['hip_rmse_flight_cm']:.1f} → {s8['hip_rmse_flight_cm']:.1f} cm, 점프 {jumps(s8)} cm "
          f"(정답 {' / '.join(f'{v:.0f}' for v in SA['truth_jump_cm'])}), 발 미끄러짐 "
          f"{SR['A6 +level']['slide_cms']:.0f} → {SR['A7 +footlock']['slide_cms']:.0f} cm/s", {})],
        [("한계: ", {"bold": True, "color": RED}),
         (f"실제 영상의 점프 높이는 물리식 g·T²/8 ({' / '.join(f'{v:.0f}' for v in A['physics_cm'])} cm)보다 크게 나옴. "
          "회오리 발차기는 이륙 시점이 모호해 체공 시간 T를 믿기 어려워서, 높이 정확도는 가짜 데이터로만 확인함. "
          "회전 중 추적 실패는 후처리로 못 고침. 카메라 고정 필요, 걸어도 제자리", {})]], size=11, space=6)
    notes(s5, [
        "5쪽 메모",
        "한 줄 = 윗줄에 단계 하나만 추가. 같은 영상, 같은 지표. 숫자는 ablation.json",
        "떨림 = 관절 가속도 평균, 가속도 상위 0.1% = 튀는 값이 있으면 커짐, 바닥 아래 = 0 아래로 내려간 발 관절 값 비율",
        "표에선 튀는 값 제거가 떨림 제거 다음 줄. 필터 전엔 떨림이 지표를 지배해 효과가 안 보여서. 실제 실행 순서는 튀는 값 제거가 먼저",
        f"발 고정 효과({R['A6 +level']['slide_cms']:.1f} → {R['A7 +footlock']['slide_cms']:.1f})가 가짜 데이터보다 작음: 닿은 채 도는 발(피벗)이 많아서",
        "그래프: 빨강 = 제공 코드, 파랑 = 내 결과, 초록 = 정답(가짜 데이터만). 주황 띠 = 점프",
        "물리식은 T²에 비례해서 몇 프레임 차이로 크게 변함. 회오리는 한 발이 먼저 떠서 이륙 시점이 모호",
        "엉덩이가 원점이라 걸어서 이동하는 동작은 제자리걸음이 됨"])

    out = ROOT / "report" / "Assignment_3D_motiondata.pptx"
    prs.save(out)
    print(f"→ {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tornado_clip", sys.argv[2] if len(sys.argv) > 2 else "synthetic_jump")
