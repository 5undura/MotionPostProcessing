"""
교수님 PPT 템플릿(report/template.pptx)의 2~5쪽을 결과로 채워 report/Assignment_3D_motiondata.pptx 로 저장한다.
숫자는 모두 results/<이름>/ablation.json 에서 읽는다.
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
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
BLUE, RED, GREEN = RGBColor(0x00, 0x6C, 0xB8), RGBColor(0xD1, 0x24, 0x2F), RGBColor(0x1A, 0x7F, 0x37)
INK, MUTED, TINT, WHITE = RGBColor(0x1F, 0x29, 0x37), RGBColor(0x5B, 0x64, 0x70), RGBColor(0xEE, 0xF5, 0xFB), RGBColor(255, 255, 255)
REDTINT = RGBColor(0xFC, 0xEE, 0xEF)


# ------------------------------------------------------------------ 도우미
def clear_body(slide):
    """템플릿의 안내 문구 3줄(TextBox 33/2/3)만 지우고 머리글·쪽번호는 남김"""
    for sh in list(slide.shapes):
        if sh.name in ("TextBox 33", "TextBox 2", "TextBox 3"):
            sh._element.getparent().remove(sh._element)


def text(slide, x, y, w, h, paras, size=14, color=INK, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT, font=None):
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
        p.space_after = Pt(4)
        for run_text, o in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run()
            r.text = run_text
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", False)
            r.font.color.rgb = o.get("color", color)
            if font or o.get("font"):
                r.font.name = o.get("font", font)
    return tb


def box(slide, x, y, w, h, fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.06
    return s


def table(slide, x, y, w, rows, col_w, size=11, row_h=0.32, bold_cells=(), red_cells=()):
    t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows))).table
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, v in enumerate(row):
            c = t.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.06)
            c.margin_top = c.margin_bottom = Inches(0.02)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.fill.solid()
            c.fill.fore_color.rgb = BLUE if i == 0 else (TINT if i % 2 == 0 else WHITE)
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j < 2 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(v)
            r.font.size = Pt(size)
            r.font.bold = i == 0 or (i, j) in bold_cells or (i, j) in red_cells
            r.font.color.rgb = WHITE if i == 0 else RED if (i, j) in red_cells else BLUE if (i, j) in bold_cells else INK
    return t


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

    prs = Presentation(ROOT / "report" / "template.pptx")
    # 1쪽 표지: 이름·학번 (제목 아래)
    text(prs.slides[0], 0.74, 4.45, 6.0, 0.5, [[(AUTHOR, {"bold": True, "size": 20, "color": WHITE})]])
    s2, s3, s4, s5 = (prs.slides[i] for i in (1, 2, 3, 4))
    for s in (s2, s3, s4, s5):
        clear_body(s)

    # ---------- 2쪽: 데이터 + 문제 찾기 (실제 영상)
    text(s2, 0.5, 1.35, 12.33, 0.75, [
        [("데이터  ", {"bold": True, "color": BLUE}),
         (f"파이널 프로젝트 클래스 '회오리(점프) 발차기' 튜토리얼 영상 (youtu.be/{vid}), 고정 카메라 구간 "
          f"{t0:.0f}~{t0 + dur:.0f}초 ({dur:.0f}초, {fps:.0f}fps, {len(info['frames'])}프레임), 사람 검출 {det:.1f}%", {})],
        [("추출  ", {"bold": True, "color": BLUE}),
         ("scripts/extract.py (MediaPipe Pose 0.10.21): 관절 33개 3D world 좌표[m, 원점 = 엉덩이] + 2D 화면 좌표[px]. "
          "주황 = 점프로 판정된 4번", {})]], size=12)
    picture(s2, res / "report" / "fig_problems_real.png", 0.5, 2.15, w=12.33)
    a0 = R["A0 raw"]
    rows = [["#", "찾은 문제", "원인", "이 영상에서 잰 값"],
            ["P1", "바닥이 없어 점프 높이 정보가 없음", "world 좌표는 엉덩이가 항상 원점", "모든 프레임 엉덩이 y ≈ 0"],
            ["P2", "떨림, 가끔 튀는 값", "프레임마다 따로 추정", f"관절 가속도 {a0['jitter_ms2']:.1f} m/s², 상위 0.1% {a0['spike_ms2']:.0f}"],
            ["P3", "뼈 길이가 계속 변함", "3D 깊이 추정 오차", f"뼈 길이 변동계수 평균 {a0['bone_cv_pct']:.1f}%"],
            ["P4", "몸이 기울어짐", "카메라가 위에서 내려다봄", f"서 있을 때 {a0['tilt_deg']:.1f}°"],
            ["P5", "디딘 발이 미끄러짐", "발 위치가 프레임마다 흔들림", f"닿은 발 수평 속도 {a0['slide_cms']:.0f} cm/s"],
            ["P6", "회전할 때 다리를 놓침", "몸이 돌며 두 다리가 겹침", "화면 속 다리 185 → 30px (점프 4번 중 3번)"]]
    table(s2, 0.5, 4.8, 12.33, rows, [0.5, 3.3, 3.7, 4.83], size=10, row_h=0.29)

    # ---------- 3쪽: 후처리 방법
    box(s3, 0.5, 1.45, 5.0, 5.65, TINT)
    text(s3, 0.75, 1.65, 4.6, 0.4, [[("필수: 제공된 후처리 방법", {"bold": True, "color": BLUE, "size": 17})]])
    text(s3, 0.75, 2.05, 4.6, 0.3, ["p1_2_post_processing.py (수정 없이 그대로 불러와 실행)"], size=11, color=MUTED)
    box(s3, 0.75, 2.45, 4.5, 1.05, WHITE)
    text(s3, 0.9, 2.55, 4.3, 1.1, [
        "foot_y = min(y[31], y[32])  # 발끝", "y = y - foot_y  # 매 프레임", "y = max(y, 0)   # 0 아래 자르기"],
        size=12, font="Courier New")
    text(s3, 0.75, 3.75, 4.6, 3.2, [
        [("+ ", {"bold": True, "color": GREEN}), ("바닥이 생김: 발이 y = 0 위에 섬", {})],
        [("+ ", {"bold": True, "color": GREEN}), ("발이 땅에 닿아 있을 땐 정확", {})],
        [("− ", {"bold": True, "color": RED}), ("공중에서도 몸을 바닥으로 끌어내려 점프가 사라짐 (P1)", {})],
        [("− ", {"bold": True, "color": RED}), ("발끝만 기준이라 뒤꿈치가 0 아래로 내려가면 잘려서 발 모양이 찌그러짐", {})],
        [("− ", {"bold": True, "color": RED}), ("떨림·뼈 길이·기울기·발 미끄러짐은 그대로 (P2–P5)", {})]],
        size=14)
    text(s3, 5.9, 1.5, 6.9, 0.4, [[("보너스: 직접 만든 후처리  ", {"bold": True, "color": BLUE, "size": 17}),
                                   ("scripts/postprocess.py", {"color": MUTED, "size": 11})]])
    steps = [("빈 프레임 보간", "건너뛰지 않고 앞뒤 프레임으로 선형 보간 (이 영상은 빈 프레임 없음)", "–"),
             ("튀는 값 제거", "앞뒤 7프레임 중앙값에서 너무 먼 값은 중앙값으로 (Hampel)", "P2"),
             ("떨림 제거", "Butterworth 6Hz 필터를 앞→뒤, 뒤→앞 (시간 지연 없음)", "P2"),
             ("뼈 길이 고정", "뼈마다 영상 전체 중앙값 길이로, 방향은 유지", "P3"),
             ("기울기 보정", "서 있을 때 '발 → 엉덩이'가 정확히 위(+y)가 되게 회전", "P4"),
             ("디딘 발 고정", "닿아서 멈춘 발은 제자리에 고정, 무릎은 IK로 다시 계산", "P5"),
             ("발 접촉 기반 높이", "발이 멈췄거나 바닥선 근처면 '닿음': 최저 발 = 0 / 공중: 화면에서 잰 높이", "P1")]
    for i, (title, desc, fix) in enumerate(steps):
        y = 1.98 + i * 0.66
        c = box(s3, 5.9, y + 0.07, 0.42, 0.42, BLUE, MSO_SHAPE.OVAL)
        tf = c.text_frame
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        r = tf.paragraphs[0].add_run(); r.text = str(i + 1)
        r.font.size, r.font.bold, r.font.color.rgb = Pt(13), True, WHITE
        text(s3, 6.5, y, 5.5, 0.62, [[(title, {"bold": True, "size": 13})], desc], size=11)
        tag = box(s3, 12.15, y + 0.1, 0.65, 0.36, REDTINT)
        tf = tag.text_frame
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        r = tf.paragraphs[0].add_run(); r.text = fix
        r.font.size, r.font.bold, r.font.color.rgb = Pt(11), True, RED
    text(s3, 5.9, 6.7, 6.9, 0.5, [
        "근거: 보간, Butterworth 6Hz, 뼈 길이 고정은 FreeMoCap과 Pose2Sim, 튀는 값 제거는 Pose2Sim, 발 접촉은 WHAM과 PhysCap 방식을 따름",
        "모든 단계는 --no-outlier, --no-footlock 등으로 끌 수 있어서 한 단계씩 켜며 비교함 (5쪽)"], size=10, color=MUTED)

    # ---------- 4쪽: 필수 비교 raw vs provided (실제 영상)
    p1, a8 = R["A1 provided"], R["A8 +flight"]
    jit_up = (p1["jitter_ms2"] / a0["jitter_ms2"] - 1) * 100
    pj = p1["jump_cm"]
    stats = [(f"{min(pj):.0f}~{max(pj):.0f} cm",
              f"제공 코드가 남긴 점프 높이 (점프 4번). 체공이 바닥으로 눌림 (내 방법: {min(a8['jump_cm']):.0f}~{max(a8['jump_cm']):.0f} cm)"),
             (f"+{jit_up:.0f} %",
              f"떨림 {a0['jitter_ms2']:.1f} → {p1['jitter_ms2']:.1f} m/s²: 매 프레임 몸 전체를 옮겨서 발의 떨림이 모든 관절로 퍼짐"),
             (f"{p1['clamp_pct']:.1f} %", "뒤꿈치·발끝 값이 바닥 아래로 내려가 0으로 잘림. 발 모양이 찌그러짐")]
    for i, (big, lab) in enumerate(stats):
        x = 0.5 + i * 4.19
        box(s4, x, 1.4, 3.95, 1.0, REDTINT)
        text(s4, x + 0.2, 1.43, 3.6, 0.45, [[(big, {"bold": True, "size": 22, "color": RED})]])
        text(s4, x + 0.2, 1.86, 3.6, 0.5, [lab], size=10)
    unity_png = res / "report" / "unity_frame.png"
    fig_h = 1.8 if unity_png.exists() else 3.3        # Unity 정지 화면이 있으면 그래프를 줄이고 그 아래에 크게 넣음
    fig_y = 2.5 if unity_png.exists() else 2.95
    picture(s4, res / "report" / "fig_provided.png", 0.5, fig_y, h=fig_h)
    vx = 0.5 + fig_h * 2006 / 710 + 0.3
    text(s4, vx, fig_y + 0.05, 12.83 - vx, fig_h, [
        [("적용 전 → 후 (같은 영상)", {"bold": True, "color": BLUE, "size": 15})],
        [("잘 되는 것: ", {"bold": True, "color": GREEN}), ("서 있을 때 발이 바닥 위에 섬 (원본은 엉덩이가 항상 0)", {})],
        [("안 되는 것: ", {"bold": True, "color": RED}),
         (f"점프 4번이 모두 바닥에 붙음. 회전 중 다리를 놓친 프레임(그래프 29초 = 영상 {t0 + 29:.0f}초)에선 엉덩이가 0.1m까지 꺼짐", {})],
        [("원인: ", {"bold": True}), ("world 좌표엔 몸의 높이가 없고, 매 프레임 '가장 낮은 발 = 바닥'이라고 가정함", {})]],
        size=12)
    if unity_png.exists():
        # 보너스: Unity 캐릭터 비교 정지 화면 (unity_sidebyside.py가 만든 그림). 슬라이드 폭에 맞춰 크게 넣음
        from PIL import Image
        iw, ih = Image.open(unity_png).size
        uw = 11.6
        uh = uw * ih / iw
        picture(s4, unity_png, (13.33 - uw) / 2, 4.4, w=uw, h=uh)
        text(s4, 0.5, 4.4 + uh + 0.06, 12.33, 0.3, [[("Unity 시각화 (보너스): ", {"bold": True, "color": BLUE}),
                                                    ("교수님 BlazePose 씬에서 원본 / 제공 코드 / 내 결과 CSV를 같은 카메라로 재생해 나란히 녹화 "
                                                     f"(results/{name}/unity_compare.mp4, Viser 비교는 compare.mp4)", {})]],
             size=10, color=MUTED)
    else:
        text(s4, 0.5, 6.5, 12.33, 0.5, [[("시각화: ", {"bold": True, "color": BLUE}),
                                         ("scripts/viser_compare.py로 원본 / 제공 코드 / 내 결과를 Viser에서 나란히 재생, "
                                          f"results/{name}/compare.mp4에 비교 영상 저장", {})]], size=11, color=MUTED)

    # ---------- 5쪽: 한 단계씩 (실제 영상) + 가짜 데이터 검증
    for sh in s5.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip() == "Results & Evaluation":
            sh.text_frame.paragraphs[0].runs[0].text = "Results & Evaluation: 한 단계씩 바꾸기"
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
    table(s5, 0.5, 1.35, 12.33, rows, [0.5, 2.3, 1.0, 1.25, 1.25, 1.1, 0.95, 0.85, 3.13], size=10, row_h=0.3,
          bold_cells=bold, red_cells=red)
    text(s5, 0.5, 4.48, 12.33, 0.25, [
        "파란 굵은 글씨는 그 단계가 겨냥한 지표. A1~A7은 공중 높이를 복원하지 않아 점프 값이 0 근처에서 오르내린다 (A4의 -2도 그 때문)."],
        size=9, color=MUTED)
    text(s5, 0.5, 4.9, 7.0, 0.3, [[("정답이 있는 가짜 데이터로 검증 (같은 코드, 스쿼트 + 점프 2번)", {"bold": True, "color": BLUE, "size": 12})]])
    picture(s5, sres / "ablation_hip.png", 0.5, 5.2, h=2.05)
    lx = 0.5 + 2.05 * 1500 / 510 + 0.3
    sp, s8 = SR["A1 provided"], SR["A8 +flight"]
    text(s5, lx, 4.95, 12.83 - lx, 2.3, [
        [("가짜 데이터: ", {"bold": True, "color": BLUE}),
         (f"공중 엉덩이 오차 {sp['hip_rmse_flight_cm']:.1f} → {s8['hip_rmse_flight_cm']:.1f} cm, 점프 {jumps(s8)} cm "
          f"(정답 {' / '.join(f'{v:.0f}' for v in SA['truth_jump_cm'])}), 발 미끄러짐 "
          f"{SR['A6 +level']['slide_cms']:.0f} → {SR['A7 +footlock']['slide_cms']:.0f} cm/s", {})],
        [("실제 영상: ", {"bold": True, "color": BLUE}),
         (f"각 단계는 자기 지표를 줄였고 점프는 A8에서만 살아남. 다만 뼈 길이 고정과 높이 복원은 가속도 상위 0.1%를 다시 키움 "
          f"(A5 {R['A4 +outlier']['spike_ms2']:.0f} → {R['A5 +bones']['spike_ms2']:.0f}, "
          f"A8 {R['A7 +footlock']['spike_ms2']:.0f} → {R['A8 +flight']['spike_ms2']:.0f}). A8은 2D에서 잰 높이의 잡음이 들어오기 때문", {})],
        [("한계: ", {"bold": True, "color": RED}),
         (f"실제 영상의 점프 높이는 물리식 g·T²/8 ({' / '.join(f'{v:.0f}' for v in A['physics_cm'])} cm)보다 크게 나옴. "
          "회오리 발차기는 이륙 시점이 모호해 체공 시간 T를 믿기 어려워서, 높이 정확도는 가짜 데이터로만 확인함. "
          "회전 중 추적 실패는 후처리로 못 고침. 카메라 고정 필요, 걸어도 제자리", {})]], size=10.5)

    out = ROOT / "report" / "Assignment_3D_motiondata.pptx"
    prs.save(out)
    print(f"→ {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tornado_clip", sys.argv[2] if len(sys.argv) > 2 else "synthetic_jump")
