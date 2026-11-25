"""
교수님 PPT 템플릿(report/template.pptx)의 2~5쪽을 결과로 채운다 → report/Assignment_3D_motiondata.pptx
숫자는 results/<이름>/metrics.json, ablation.json 에서 읽으므로, 실제 영상으로 다시 돌리면 그대로 갱신된다.
(순서: postprocess.py → evaluate.py → ablation.py → report_figs.py → make_ppt.py)
사용: python make_ppt.py synthetic_jump
"""
import json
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
def main(name):
    res = ROOT / "results" / name
    M = json.load(open(res / "metrics.json"))
    A = json.load(open(res / "ablation.json"))
    R = A["rows"]
    info = json.load(open(ROOT / "data" / "processed" / f"{name}_info.json"))
    synthetic = "truth_jump_cm" in A
    truth_j = A.get("truth_jump_cm", A["physics_cm"])
    ref_word = "정답" if synthetic else "물리식 g·T²/8"

    prs = Presentation(ROOT / "report" / "template.pptx")
    s2, s3, s4, s5 = (prs.slides[i] for i in (1, 2, 3, 4))
    for s in (s2, s3, s4, s5):
        clear_body(s)

    # ---------- 2쪽: 데이터 + 문제 찾기
    dur = len(info["frames"]) / info["fps"]
    if synthetic:
        data_line = [("데이터  ", {"bold": True, "color": BLUE}),
                     (f"스쿼트 + 점프 2회, {dur:.1f}초 @ {info['fps']:.0f}fps. 정답을 아는 가짜 데이터에 MediaPipe 같은 오차"
                      f"(떨림, 튀는 값, 뼈 길이 ±3%, 다리의 느린 흔들림, 카메라 기울기 4°, 빈 프레임 {info['filled_frames']}개)를 넣음. "
                      "파이널 프로젝트 영상도 같은 스크립트로 그대로 처리.", {})]
    else:
        data_line = [("데이터  ", {"bold": True, "color": BLUE}),
                     (f"{info['source']}: {dur:.1f}초 @ {info['fps']:.0f}fps, 빈 프레임 {info['filled_frames']}개", {})]
    text(s2, 0.5, 1.4, 12.33, 0.75, [
        [("추출  ", {"bold": True, "color": BLUE}),
         ("scripts/extract.py (MediaPipe Pose): 프레임마다 관절 33개의 3D world 좌표 [m, 원점 = 엉덩이 중심] "
          "+ 2D 화면 좌표 [px] 저장", {})], data_line], size=13)
    picture(s2, res / "report" / "fig_problems.png", 0.5, 2.2, w=12.33)
    raw = M["raw"]
    rows = [["#", "찾은 문제", "원인", "raw에서 측정한 값"],
            ["P1", "바닥 없음, 점프 높이 사라짐", "world 좌표는 엉덩이가 항상 원점", "모든 프레임 엉덩이 y = 0"],
            ["P2", "떨림, 가끔 튀는 값", "프레임마다 따로 추정, 가끔 관절을 놓침", f"관절 가속도 {raw['jitter_ms2']:.1f} m/s²"],
            ["P3", "뼈 길이가 계속 변함", "3D 깊이 추정 오차", f"뼈 길이 변동계수 {raw['bone_cv_pct']:.1f}%"],
            ["P4", "몸이 기울어짐", "카메라가 수평이 아님", f"서 있을 때 {R['A0 raw']['tilt_deg']:.1f}°"],
            ["P5", "빈 프레임 누락", "제공 코드가 빈 프레임을 건너뜀", f"{info['filled_frames']}프레임 → 시간이 건너뜀"],
            ["P6", "디딘 발이 미끄러짐", "발 위치가 프레임마다 조금씩 흔들림", f"닿은 발 수평 속도 {R['A0 raw']['slide_cms']:.0f} cm/s"]]
    table(s2, 0.5, 5.25, 12.33, rows, [0.5, 3.4, 4.6, 3.83], size=10, row_h=0.28)

    # ---------- 3쪽: 후처리 방법
    box(s3, 0.5, 1.45, 5.0, 5.65, TINT)
    text(s3, 0.75, 1.65, 4.6, 0.4, [[("필수: 제공된 후처리 방법", {"bold": True, "color": BLUE, "size": 17})]])
    text(s3, 0.75, 2.05, 4.6, 0.3, ["p1_2_post_processing.py (수정 없이 그대로 불러와 실행)"], size=11, color=MUTED)
    code = box(s3, 0.75, 2.45, 4.5, 1.05, WHITE)
    text(s3, 0.9, 2.55, 4.3, 1.1, [
        "foot_y = min(y[31], y[32])  # 발끝", "y = y - foot_y  # 매 프레임", "y = max(y, 0)   # 0 아래 자르기"],
        size=12, font="Courier New")
    text(s3, 0.75, 3.75, 4.6, 3.2, [
        [("+ ", {"bold": True, "color": GREEN}), ("바닥이 생김: 발이 y = 0 위에 섬", {})],
        [("+ ", {"bold": True, "color": GREEN}), ("발이 땅에 닿아 있을 땐 정확 (스쿼트로 내려가는 것도 맞게 표현)", {})],
        [("− ", {"bold": True, "color": RED}), ("공중에서도 몸을 바닥으로 끌어내림 → 점프가 사라짐 (P1)", {})],
        [("− ", {"bold": True, "color": RED}), ("발끝만 기준: 뒤꿈치가 0 아래로 → 잘려서 발 모양이 찌그러짐", {})],
        [("− ", {"bold": True, "color": RED}), ("떨림·튀는 값·뼈 길이·기울기·빈 프레임·발 미끄러짐은 그대로 (P2–P6)", {})]],
        size=14)

    text(s3, 5.9, 1.5, 6.9, 0.4, [[("보너스: 직접 만든 후처리  ", {"bold": True, "color": BLUE, "size": 17}),
                                   ("scripts/postprocess.py", {"color": MUTED, "size": 11})]])
    steps = [("빈 프레임 보간", "건너뛰지 않고 앞뒤 프레임으로 선형 보간", "P5"),
             ("튀는 값 제거", "앞뒤 7프레임 중앙값에서 너무 먼 값은 중앙값으로 (Hampel)", "P2"),
             ("떨림 제거", "Butterworth 6Hz 필터를 앞→뒤, 뒤→앞 (시간 지연 없음)", "P2"),
             ("뼈 길이 고정", "뼈마다 영상 전체 중앙값 길이로, 방향은 유지", "P3"),
             ("기울기 보정", "서 있을 때 '발 → 엉덩이'가 정확히 위(+y)가 되게 회전", "P4"),
             ("디딘 발 고정", "닿아서 멈춘 발은 제자리에 고정, 무릎은 IK로 다시 계산", "P6"),
             ("발 접촉 기반 높이", "닿음: 최저 발 관절 = 0 (자르기 없음) / 공중: 화면에서 잰 높이", "P1")]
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
        "참고한 구조: 보간·Butterworth 6Hz·뼈 길이 고정 = FreeMoCap/Pose2Sim 표준, 튀는 값 = Pose2Sim, 발 접촉 = WHAM·PhysCap",
        "모든 단계는 --no-outlier, --no-footlock 등으로 끌 수 있음 → 한 단계씩 바꾸는 실험 (5쪽)"], size=10, color=MUTED)

    # ---------- 4쪽: 필수 비교 raw vs provided
    P = R["A1 provided"]   # 5쪽 표와 같은 숫자를 쓰도록 ablation.json에서
    jit_up = (R["A1 provided"]["jitter_ms2"] / R["A0 raw"]["jitter_ms2"] - 1) * 100
    stats = [(f"{R['A1 provided']['jump_cm'][0]:.1f} cm",
              f"제공 코드 적용 후 점프 높이 ({ref_word} {truth_j[0]:.1f} cm) → 체공이 사라짐"),
             (f"+{jit_up:.0f} %",
              f"떨림 {R['A0 raw']['jitter_ms2']:.1f} → {R['A1 provided']['jitter_ms2']:.1f} m/s²: 매 프레임 몸 전체를 옮겨서 "
              "발의 떨림이 모든 관절로 퍼짐"),
             (f"{R['A1 provided']['clamp_pct']:.1f} %",
              "뒤꿈치·발끝 값이 바닥 아래 → 0으로 잘려 발 모양이 찌그러짐")]
    for i, (big, lab) in enumerate(stats):
        x = 0.5 + i * 4.19
        box(s4, x, 1.45, 3.95, 1.3, REDTINT)
        text(s4, x + 0.2, 1.52, 3.6, 0.6, [[(big, {"bold": True, "size": 30, "color": RED})]])
        text(s4, x + 0.2, 2.1, 3.6, 0.6, [lab], size=11)
    picture(s4, res / "report" / "fig_provided.png", 0.5, 2.95, h=3.3)
    vx = 0.5 + 3.3 * 2006 / 710 + 0.3
    vw = 12.83 - vx
    verdict = [[("적용 전 → 후 (같은 입력)", {"bold": True, "color": BLUE, "size": 15})],
               [("잘 되는 것: ", {"bold": True, "color": GREEN}),
                ("서 있기·스쿼트는 정답을 잘 따라감" + (f" (전체 엉덩이 오차 {P['hip_rmse_cm']:.1f} cm)" if synthetic else ""), {})],
               [("안 되는 것: ", {"bold": True, "color": RED}),
                ("점프 중에도 발이 바닥에 붙어 있음" + (f" (공중 엉덩이 오차 {P['hip_rmse_flight_cm']:.1f} cm)" if synthetic else ""), {})],
               [("원인: ", {"bold": True}),
                ("world 좌표엔 몸 전체의 높이 정보가 없고, 코드는 매 프레임 발이 바닥에 닿아 있다고 가정함", {})]]
    text(s4, vx, 3.05, vw, 3.2, verdict, size=12)
    text(s4, 0.5, 6.5, 12.33, 0.5, [[("시각화: ", {"bold": True, "color": BLUE}),
                                     ("scripts/viser_compare.py로 raw / 제공 코드 / 내 결과를 Viser에서 나란히 재생, "
                                      "results/" + name + "/compare.mp4에 비교 영상 저장", {})]], size=11, color=MUTED)

    # ---------- 5쪽: 보너스, 한 단계씩 켜기
    for sh in s5.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip() == "Results & Evaluation":
            sh.text_frame.paragraphs[0].runs[0].text = "Results & Evaluation: 한 단계씩 바꾸기"
    order = [k for k in R if k != "A9 +ballistic"]   # A9는 가짜 데이터에서 판단 불가 → 본문 표에서 제외
    change = {"A0 raw": "MediaPipe 원본", "A1 provided": "제공 코드 p1_2", "A2 +gap/heel": "+ 보간, 뒤꿈치, 자르기 없음",
              "A3 +smooth": "+ 떨림 제거", "A4 +outlier": "+ 튀는 값 제거", "A5 +bones": "+ 뼈 길이 고정",
              "A6 +level": "+ 기울기 보정", "A7 +footlock": "+ 디딘 발 고정", "A8 +flight": "+ 발 접촉 기반 높이"}
    spike_col, spike_head = ("spike_err_cm", "튄 값 주변 오차 [cm]") if synthetic else ("spike_ms2", "가속도 상위 0.1%")
    head = ["단계", "바꾼 것 (윗줄 대비)", "떨림 [m/s²]", spike_head, "발 미끄러짐 [cm/s]", "뼈 길이 변동 [%]",
            "바닥 아래 [%]", "기울기 [°]", "공중 엉덩이 오차 [cm]" if synthetic else "—",
            f"점프 [cm] ({ref_word} {'/'.join(f'{v:g}' for v in truth_j)})"]
    cols = ["jitter_ms2", spike_col, "slide_cms", "bone_cv_pct", "clamp_pct", "tilt_deg",
            "hip_rmse_flight_cm" if synthetic else None, "jump_cm"]
    target = {"A2 +gap/heel": [6], "A3 +smooth": [2], "A4 +outlier": [3], "A5 +bones": [5], "A6 +level": [7],
              "A7 +footlock": [4], "A8 +flight": [8, 9]}
    rows, bold, red = [head], set(), set()
    for i, k in enumerate(order, 1):
        r = R[k]
        g = lambda key: "" if key is None else "-" if key not in r else (
            f"{r[key]:g}" if not isinstance(r[key], list) else " / ".join(f"{v:g}" for v in r[key]))
        rows.append([k.split()[0], change[k]] + [g(c) for c in cols])
        bold.update((i, j) for j in target.get(k, []))
        if k == "A1 provided":
            red.update({(i, 2), (i, 6), (i, 9)})
    table(s5, 0.5, 1.35, 12.33, rows, [0.5, 2.3, 0.95, 1.2, 1.2, 1.0, 0.95, 0.85, 1.2, 2.18], size=10, row_h=0.31,
          bold_cells=bold, red_cells=red)
    picture(s5, res / "ablation_hip.png", 0.5, 4.65, h=2.45)
    lx = 0.5 + 2.45 * 1500 / 510 + 0.3
    text(s5, lx, 4.7, 12.83 - lx, 2.45, [
        [("각 단계는 자기가 노린 지표만 줄인다", {"bold": True, "color": BLUE, "size": 14})],
        "새로 넣은 A4·A7: 튄 값 주변 오차 "
        f"{R['A3 +smooth'].get('spike_err_cm', 0):g} → {R['A4 +outlier'].get('spike_err_cm', 0):g} cm, 발 미끄러짐 "
        f"{R['A6 +level']['slide_cms']:g} → {R['A7 +footlock']['slide_cms']:g} cm/s",
        "점프는 A8에서만 돌아옴: 높이 정보가 3D 데이터에 없어서 A2–A7로는 복원 불가.",
        [("한계: ", {"bold": True, "color": RED}),
         ("카메라가 고정돼 있어야 함, 걸어도 제자리(이동 복원 없음), "
          + ("가짜 데이터로만 검증 → 실제 영상 필요" if synthetic else "6Hz 필터가 아주 빠른 동작은 약간 뭉갬"), {})]],
        size=12)

    out = ROOT / "report" / "Assignment_3D_motiondata.pptx"
    prs.save(out)
    print(f"→ {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "synthetic_jump")
