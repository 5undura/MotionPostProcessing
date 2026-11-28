"""
교수님 PPT 템플릿(report/template.pptx)의 2~5쪽을 결과로 채워 report/Assignment_3D_motiondata.pptx 로 저장한다.
숫자는 모두 results/<이름>/ablation.json 에서 읽는다.
쪽마다 맨 위에 결론 한 문장을 두고, 자세한 설명은 발표자 노트에 넣는다.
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
REDTINT, GREENTINT, KEYTINT = RGBColor(0xFC, 0xEE, 0xEF), RGBColor(0xE9, 0xF6, 0xEC), RGBColor(0xD6, 0xE9, 0xF8)
GRAYTEXT = RGBColor(0x7A, 0x82, 0x8C)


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


def headline(slide, sentence):
    """쪽마다 맨 위에 두는 결론 한 문장"""
    box(slide, 0.5, 1.5, 0.07, 0.36, BLUE, MSO_SHAPE.RECTANGLE)
    text(slide, 0.72, 1.45, 12.1, 0.46, [[(sentence, {"bold": True})]], size=19, anchor=MSO_ANCHOR.MIDDLE)


def notes(slide, lines):
    """발표자 노트: 슬라이드에 다 못 쓴 설명"""
    slide.notes_slide.notes_text_frame.text = "\n".join(lines)


def box(slide, x, y, w, h, fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.06
    return s


def badge(slide, x, y, w, h, label, fill, color, size=12, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    """글자가 가운데 들어간 작은 도형 (단계 번호, 문제 번호)"""
    s = box(slide, x, y, w, h, fill, shape)
    tf = s.text_frame
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, 0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    r = tf.paragraphs[0].add_run()
    r.text = label
    r.font.size, r.font.bold, r.font.color.rgb = Pt(size), True, color
    return s


def table(slide, x, y, w, rows, col_w, size=12, row_h=0.32, head_h=None, left_cols=2, key_cells=(), red_cells=(),
          dim_from=None):
    """key_cells: 파란 바탕 굵은 글씨, red_cells: 빨간 바탕 굵은 글씨, dim_from: 이 열부터 나머지 숫자는 회색"""
    head_h = head_h or row_h
    t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w),
                               Inches(head_h + row_h * (len(rows) - 1))).table
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(head_h if i == 0 else row_h)
        for j, v in enumerate(row):
            c = t.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.08)
            c.margin_top = c.margin_bottom = Inches(0.02)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            key, bad = (i, j) in key_cells, (i, j) in red_cells
            c.fill.solid()
            c.fill.fore_color.rgb = BLUE if i == 0 else KEYTINT if key else REDTINT if bad else (TINT if i % 2 == 0 else WHITE)
            for k, line in enumerate(str(v).split("\n")):
                p = c.text_frame.paragraphs[0] if k == 0 else c.text_frame.add_paragraph()
                p.alignment = PP_ALIGN.LEFT if j < left_cols else PP_ALIGN.CENTER
                r = p.add_run()
                r.text = line
                r.font.size = Pt(size - 2 if (i == 0 and k > 0) else size)
                r.font.bold = i == 0 or key or bad
                dim = dim_from is not None and i > 0 and j >= dim_from and not (key or bad)
                r.font.color.rgb = WHITE if i == 0 else RED if bad else BLUE if key else GRAYTEXT if dim else INK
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


def span(vals):
    """여러 점프의 값을 '최소~최대'로"""
    return f"{min(vals):.0f}~{max(vals):.0f}" if vals else "-"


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
    truth_j = " / ".join(f"{v:.0f}" for v in SA["truth_jump_cm"])
    L, W = 0.5, 12.33                       # 본문 왼쪽 여백과 폭 (모든 쪽 공통)

    prs = Presentation(ROOT / "report" / "template.pptx")
    # 1쪽 표지: 이름·학번 (제목 아래)
    text(prs.slides[0], 0.74, 4.45, 6.0, 0.5, [[(AUTHOR, {"bold": True, "size": 20, "color": WHITE})]])
    s2, s3, s4, s5 = (prs.slides[i] for i in (1, 2, 3, 4))
    for s in (s2, s3, s4, s5):
        clear_body(s)

    # ---------- 2쪽: 데이터 + 문제 찾기 (실제 영상)
    headline(s2, "회오리 발차기 영상에서 뽑은 3D 좌표를 그려 보니 문제 6가지가 보였다")
    text(s2, L, 2.02, W, 0.5, [
        [("데이터  ", {"bold": True, "color": BLUE}),
         (f"파이널 프로젝트용 회오리 발차기 영상 (youtu.be/{vid})의 고정 카메라 구간 "
          f"{t0:.0f}~{t0 + dur:.0f}초 ({dur:.0f}초, {fps:.0f}fps, 사람 검출 {det:.1f}%)", {})],
        [("추출  ", {"bold": True, "color": BLUE}),
         ("MediaPipe Pose로 관절 33개의 3D 좌표[m]와 2D 화면 좌표[px]를 뽑음. 3D 좌표는 엉덩이가 항상 원점", {})]],
        size=12, space=3)
    picture(s2, res / "report" / "fig_problems_real.png", L, 2.62, w=W)          # 12.33 x 2.15
    text(s2, L, 4.8, W, 0.22, [
        f"그래프 읽는 법: 가로축은 영상 시간[초], 주황 띠는 두 발이 땅에서 떨어진 구간(점프 {n_jump}번). 문제는 주로 점프하며 도는 순간에 커진다."],
        size=10, color=MUTED)
    rows = [["", "화면에서 보이는 문제", "왜 생기나", "이 영상에서 잰 값", "고치는 단계 (3쪽)"],
            ["P1", "점프해도 몸이 뜨지 않음 (바닥이 없음)", "3D 좌표는 엉덩이가 항상 원점", "모든 프레임 엉덩이 y ≈ 0", "7"],
            ["P2", "관절이 떨리고 가끔 크게 튐", "프레임마다 따로 추정", f"관절 가속도 평균 {a0['jitter_ms2']:.1f} m/s²", "2, 3"],
            ["P3", "팔다리 길이가 늘었다 줄었다 함", "깊이 방향 추정 오차", f"뼈 길이 변동계수 {a0['bone_cv_pct']:.1f}%", "4"],
            ["P4", "똑바로 서 있는데 몸이 기울어 있음", "카메라가 위에서 내려다봄", f"서 있을 때 {a0['tilt_deg']:.1f}°", "5"],
            ["P5", "디딘 발이 바닥에서 미끄러짐", "발 위치가 프레임마다 흔들림", f"닿은 발 수평 속도 {a0['slide_cms']:.0f} cm/s", "6"],
            ["P6", "회전할 때 다리를 놓침", "몸이 돌며 두 다리가 겹침", "화면 속 다리 길이 185px에서 30px로", "못 고침 (한계)"]]
    table(s2, L, 5.08, W, rows, [0.6, 3.75, 3.0, 3.18, 1.8], size=11.5, row_h=0.295, left_cols=4)
    notes(s2, [
        "[2쪽] 데이터와 문제 찾기",
        f"데이터: 파이널 프로젝트 클래스 중 회오리(점프) 발차기 튜토리얼 영상 (youtu.be/{vid}). 영상 전체에서 카메라가 고정된 "
        f"{t0:.0f}~{t0 + dur:.0f}초만 잘라 썼다 ({len(info['frames'])}프레임, {fps:.0f}fps). 이 구간에 점프가 {n_jump}번 있다.",
        "추출: scripts/extract.py (MediaPipe Pose 0.10.21). 관절 33개의 3D world 좌표와 2D 화면 좌표를 함께 저장했다. "
        "world 좌표는 엉덩이 중심이 항상 (0, 0, 0)이라서 사람이 뛰어도 엉덩이 높이가 변하지 않는다. 이것이 P1의 원인이다.",
        "그래프 왼쪽(P2): 왼쪽 손목의 원본 위치에서 6Hz로 부드럽게 한 위치를 뺀 값이다. 실제 팔 동작은 빠지고 떨림만 남는다. 평소엔 작다가 회전할 때 20~30cm까지 튄다.",
        "그래프 가운데(P3): 왼쪽 정강이 길이. 뼈 길이는 변할 수 없는데 3D 추정에서는 계속 변한다. 표의 "
        f"{a0['bone_cv_pct']:.1f}%는 팔다리 뼈 전체의 변동계수(표준편차 ÷ 평균) 평균이다.",
        "그래프 오른쪽(P6): 2D 화면에서 잰 엉덩이~발목 길이. 점프하며 돌 때 185px쯤이던 다리가 30px까지 줄어든다. "
        "MediaPipe가 겹친 다리를 놓친 것이고, 점프 4번 중 3번에서 나타났다. 입력 자체가 틀린 것이라 후처리로는 못 고친다.",
        f"P4: 서 있을 때 발에서 엉덩이로 가는 방향이 수직에서 {a0['tilt_deg']:.1f}° 기울어 있다. P5: 바닥에 닿은 발의 뒤꿈치와 발끝이 평균 "
        f"{a0['slide_cms']:.0f} cm/s로 움직인다.",
        "표의 마지막 열은 3쪽의 내 후처리 단계 번호다."])

    # ---------- 3쪽: 후처리 방법
    headline(s3, "제공 코드는 높이만 맞춘다. 남은 문제는 내 후처리 7단계로 하나씩 고쳤다")
    cy = 2.05
    box(s3, L, cy, 4.85, 5.15, TINT)
    text(s3, L + 0.25, cy + 0.18, 4.4, 0.35, [[("필수  ", {"bold": True, "color": MUTED, "size": 12}),
                                               ("제공된 후처리", {"bold": True, "color": BLUE, "size": 17})]])
    text(s3, L + 0.25, cy + 0.6, 4.4, 0.25, ["p1_2_post_processing.py를 고치지 않고 그대로 실행"], size=11, color=MUTED)
    box(s3, L + 0.25, cy + 0.95, 4.35, 1.0, WHITE)
    text(s3, L + 0.4, cy + 1.05, 4.1, 0.9, [
        "foot_y = min(y[31], y[32])  # 두 발끝", "y = y - foot_y              # 매 프레임", "y = max(y, 0)               # 0 아래 자름"],
        size=11, font="Courier New", space=3)
    text(s3, L + 0.25, cy + 2.1, 4.35, 0.6, [
        "매 프레임 더 낮은 발끝을 바닥(y = 0)에 맞추고, 0보다 낮은 값은 0으로 자른다."], size=12)
    marks = [("+", GREEN, "바닥이 생겨서, 서 있을 때는 발이 바닥 위에 선다"),
             ("−", RED, "공중에서도 발을 바닥에 붙여 점프가 사라진다 (P1)"),
             ("−", RED, "뒤꿈치가 발끝보다 낮으면 잘려서 발 모양이 찌그러진다"),
             ("−", RED, "떨림, 뼈 길이, 기울기, 미끄러짐은 그대로다 (P2~P5)")]
    for i, (m, c, t_) in enumerate(marks):
        y = cy + 2.8 + i * 0.57
        text(s3, L + 0.25, y, 0.3, 0.3, [[(m, {"bold": True, "color": c, "size": 15})]])
        text(s3, L + 0.55, y + 0.02, 4.1, 0.5, [t_], size=12)

    rx = 5.75
    text(s3, rx, cy + 0.18, 7.0, 0.35, [[("보너스  ", {"bold": True, "color": MUTED, "size": 12}),
                                         ("직접 만든 후처리 7단계", {"bold": True, "color": BLUE, "size": 17}),
                                         ("   scripts/postprocess.py", {"color": MUTED, "size": 11})]])
    text(s3, 12.0, cy + 0.3, 0.83, 0.25, ["고치는 문제"], size=10, color=MUTED, align=PP_ALIGN.CENTER)
    steps = [("빈 프레임 보간", "검출하지 못한 프레임을 앞뒤 값으로 채움 (이 영상은 빈 프레임 없음)", "–"),
             ("튀는 값 제거", "앞뒤 7프레임 중앙값에서 크게 벗어난 값을 중앙값으로 바꿈 (Hampel)", "P2"),
             ("떨림 제거", "Butterworth 6Hz 필터를 앞뒤로 두 번 걸어 시간 지연 없이 부드럽게", "P2"),
             ("뼈 길이 고정", "뼈마다 영상 전체의 중앙값 길이로 맞추고 방향은 그대로 둠", "P3"),
             ("기울기 보정", "서 있을 때 발에서 엉덩이로 가는 방향이 수직이 되게 전체를 회전", "P4"),
             ("디딘 발 고정", "바닥에 닿아 멈춘 발은 제자리에 고정하고 무릎은 IK로 다시 계산", "P5"),
             ("발 접촉 기반 높이", "닿은 프레임은 가장 낮은 발 = 0, 공중은 2D 화면에서 잰 높이를 씀", "P1")]
    pitch = 0.585
    for i, (title, desc, fix) in enumerate(steps):
        y = cy + 0.7 + i * pitch
        badge(s3, rx, y + 0.06, 0.4, 0.4, str(i + 1), BLUE, WHITE, 13, MSO_SHAPE.OVAL)
        text(s3, rx + 0.55, y, 5.65, 0.55, [[(title, {"bold": True, "size": 13})], desc], size=11, space=1)
        badge(s3, 12.08, y + 0.08, 0.67, 0.36, fix, WHITE if fix == "–" else REDTINT, MUTED if fix == "–" else RED, 12)
    text(s3, rx, cy + 0.7 + 7 * pitch + 0.05, 7.08, 0.45, [
        "방법은 공개 도구를 따름: 보간, 6Hz 필터, 뼈 길이 고정은 FreeMoCap과 Pose2Sim, 발 접촉은 WHAM과 PhysCap. "
        "단계마다 옵션으로 끌 수 있어서 5쪽에서 하나씩 켜며 비교함"], size=10, color=MUTED)
    notes(s3, [
        "[3쪽] 후처리 방법",
        "제공 코드(필수): 관절 31, 32번(두 발끝) 중 낮은 쪽의 y를 매 프레임 구해서 몸 전체에서 빼고, 0 아래 값은 0으로 자른다. "
        "'가장 낮은 발 = 바닥'이라고 매 프레임 가정하는 셈이다. 서 있을 때는 맞는 가정이라 발이 바닥에 서지만, 공중에서도 같은 가정을 쓰기 때문에 점프한 몸을 바닥으로 끌어내린다. "
        "또 기준이 발끝뿐이라 뒤꿈치가 발끝보다 낮은 자세에서는 뒤꿈치가 0 아래로 내려갔다가 잘린다. 떨림이나 뼈 길이는 건드리지 않는다.",
        "내 후처리(보너스): scripts/postprocess.py. 제공 코드의 '닿은 발 = 바닥'은 옳은 부분이라 그대로 두고, 그 앞뒤에 단계를 붙였다.",
        "1 빈 프레임 보간: 사람을 못 찾은 프레임을 건너뛰지 않고 앞뒤 프레임으로 선형 보간한다. 이 영상은 검출률이 100%라 실제로 채운 프레임은 없다.",
        "2 튀는 값 제거(Hampel): 앞뒤 7프레임의 중앙값과 비교해 크게 벗어난 값만 중앙값으로 바꾼다. 필터 전에 해야 튄 값이 주변으로 번지지 않는다.",
        "3 떨림 제거: 2차 Butterworth 저역 필터(6Hz)를 앞에서 뒤로, 뒤에서 앞으로 두 번 건다. 한 방향만 걸면 동작이 늦어지는데 두 번 걸면 지연이 상쇄된다.",
        "4 뼈 길이 고정: 뼈마다 영상 전체의 중앙값 길이를 구하고, 방향은 유지한 채 길이만 그 값으로 맞춘다.",
        "5 기울기 보정: 서 있는 프레임에서 발에서 엉덩이로 가는 평균 방향을 구해 그것이 +y가 되도록 전체를 한 번 회전한다.",
        "6 디딘 발 고정: 닿아서 멈춘 발은 그 구간 동안 한 자리에 고정하고, 무릎 위치는 IK(역기구학)로 다시 계산한다.",
        "7 발 접촉 기반 높이: 2D 화면에서 발이 멈춰 있으면 닿은 것으로 본다. 닿은 프레임은 제공 코드처럼 가장 낮은 발을 0에 맞추고, "
        "공중 프레임은 2D 화면에서 잰 '바닥선에서 엉덩이까지' 높이를 미터로 바꿔 쓴다. 3D 좌표에는 높이 정보가 없어서 2D에서 가져온 것이다.",
        "근거: 보간, Butterworth 6Hz, 뼈 길이 고정은 FreeMoCap과 Pose2Sim, 튀는 값 제거는 Pose2Sim, 발 접촉은 WHAM과 PhysCap의 방식을 따랐다. "
        "모든 단계는 --no-outlier, --no-footlock 같은 옵션으로 끌 수 있다."])

    # ---------- 4쪽: 필수 비교 raw vs provided (실제 영상)
    pj = p1["jump_cm"]
    headline(s4, f"제공 코드를 적용하면 발은 바닥에 서지만, 점프 {n_jump}번이 모두 사라진다")
    gy = 2.05
    picture(s4, res / "report" / "fig_provided.png", L, gy, w=7.4)          # 7.4 x 2.5
    text(s4, L, gy + 2.55, 7.4, 0.42, [
        "그래프 읽는 법: 회색은 적용 전(엉덩이가 항상 0), 빨강은 적용 후. 점프(주황 띠)에서 빨간 선이 위로 솟아야 하는데 "
        f"그대로이거나 오히려 꺼진다. {t0 + 29:.0f}초의 급락은 회전 중 다리를 놓친 프레임이다."], size=10, color=MUTED)
    stats = [("y = 0", GREEN, GREENTINT, "서 있을 때 발이 바닥 위에 선다 (원본은 엉덩이가 항상 0이라 바닥이 없음)"),
             (f"{span(pj)} cm", RED, REDTINT, "적용 후 남은 점프 높이. 공중에서도 발을 바닥에 붙이기 때문"),
             (f"+{jit_up:.0f} %", RED, REDTINT,
              f"떨림 {a0['jitter_ms2']:.1f}에서 {p1['jitter_ms2']:.1f} m/s²로 증가. 발의 떨림이 몸 전체로 퍼짐"),
             (f"{p1['clamp_pct']:.1f} %", RED, REDTINT, "0 아래로 내려가 잘린 발 관절 값. 발 모양이 찌그러짐")]
    sx, sw, sh = 8.2, L + W - 8.2, 0.66
    for i, (big, c, tint, lab) in enumerate(stats):
        y = gy + 0.05 + i * (sh + 0.1)
        box(s4, sx, y, sw, sh, tint)
        text(s4, sx + 0.15, y, 1.45, sh, [[(big, {"bold": True, "size": 19, "color": c})]], anchor=MSO_ANCHOR.MIDDLE)
        text(s4, sx + 1.62, y, sw - 1.72, sh, [lab], size=11, anchor=MSO_ANCHOR.MIDDLE, space=0)
    unity_png = res / "report" / "unity_frame.png"
    if unity_png.exists():
        # 보너스: Unity 캐릭터 비교 정지 화면 (unity_sidebyside.py가 만든 그림)
        from PIL import Image
        iw, ih = Image.open(unity_png).size
        uh = 2.0
        uw = uh * iw / ih
        uy = 5.15
        picture(s4, unity_png, L, uy, w=uw, h=uh)
        text(s4, L + uw + 0.25, uy + 0.05, L + W - (L + uw + 0.25), uh, [
            [("Unity로 본 같은 순간", {"bold": True, "color": BLUE, "size": 13})],
            [("가장 높은 점프의 최고점. 원본과 제공 코드는 캐릭터가 바닥 근처에 있고, 내 결과(오른쪽)만 공중에 떠 있다.", {})],
            [(f"영상: results/{name}/unity_compare.mp4", {"size": 10, "color": MUTED})]], size=11)
    notes(s4, [
        "[4쪽] 필수 비교: 원본 vs 제공 코드 (같은 영상)",
        "그래프: 바닥에서 엉덩이까지의 높이. 원본(회색)은 엉덩이가 원점이라 항상 0이다. 제공 코드(빨강)를 적용하면 서 있을 때 약 0.8m가 되어 바닥이 생긴다. 이것이 제공 코드가 잘하는 부분이다.",
        f"점프(주황 띠) {n_jump}번에서 빨간 선은 솟지 않는다. 적용 후 남은 점프 높이는 {jumps(p1)} cm이고, 내 방법으로는 {jumps(a8)} cm가 나온다 (5쪽). "
        "world 좌표에는 몸의 높이가 없고, 제공 코드는 매 프레임 가장 낮은 발을 바닥으로 보기 때문이다.",
        f"{t0 + 29:.0f}초(클립 기준 29초)에는 엉덩이가 0.1m까지 꺼진다. 회전 중 MediaPipe가 다리를 놓쳐(P6) 무너진 발 위치를 바닥으로 썼기 때문이다.",
        f"떨림이 {a0['jitter_ms2']:.1f}에서 {p1['jitter_ms2']:.1f} m/s²로 {jit_up:.0f}% 늘었다. 매 프레임 몸 전체를 발끝 높이만큼 옮기니, 발끝의 떨림이 모든 관절에 더해진다.",
        f"발 관절 값의 {p1['clamp_pct']:.1f}%가 0 아래로 내려가 0으로 잘렸다. 발끝만 기준으로 삼아서 뒤꿈치가 더 낮은 자세에서 생긴다.",
        "Unity(보너스): 교수님 BlazePose 씬에서 원본, 제공 코드, 내 결과 CSV를 같은 카메라로 재생해 녹화하고 가로로 붙였다. "
        f"results/{name}/unity_compare.mp4. Viser로 뼈대를 나란히 본 영상은 compare.mp4."])

    # ---------- 5쪽: 한 단계씩 (실제 영상) + 가짜 데이터 검증
    for sh_ in s5.shapes:
        if sh_.has_text_frame and sh_.text_frame.text.strip() == "Results & Evaluation":
            sh_.text_frame.paragraphs[0].runs[0].text = "Results & Evaluation: 한 단계씩 바꾸기"
    headline(s5, f"단계마다 겨냥한 지표가 좋아졌고, 점프 높이는 마지막 단계에서 살아났다 ({span(a8['jump_cm'])}cm)")
    order = [k for k in R if k != "A9 +ballistic"]
    change = {"A0 raw": "MediaPipe 원본", "A1 provided": "제공 코드 (p1_2)", "A2 +gap/heel": "+ 1 보간, 뒤꿈치도 기준, 안 자름",
              "A3 +smooth": "+ 3 떨림 제거", "A4 +outlier": "+ 2 튀는 값 제거", "A5 +bones": "+ 4 뼈 길이 고정",
              "A6 +level": "+ 5 기울기 보정", "A7 +footlock": "+ 6 디딘 발 고정", "A8 +flight": "+ 7 발 접촉 기반 높이"}
    head_ = ["", "켠 단계 (윗줄에 하나씩 추가)", "떨림\nm/s²", "튀는 가속도\n상위 0.1%, m/s²", "발 미끄러짐\ncm/s", "뼈 길이 변동\n%",
             "바닥 아래\n%", "기울기\n°", "점프 높이\ncm"]
    cols = ["jitter_ms2", "spike_ms2", "slide_cms", "bone_cv_pct", "clamp_pct", "tilt_deg"]
    target = {"A2 +gap/heel": [6], "A3 +smooth": [2], "A4 +outlier": [3], "A5 +bones": [5], "A6 +level": [7],
              "A7 +footlock": [4], "A8 +flight": [8]}
    rows, key, red = [head_], set(), set()
    for i, k in enumerate(order, 1):
        r = R[k]
        rows.append([k.split()[0], change[k]] + [num(r.get(c)) for c in cols] + [span(r.get("jump_cm", []))])
        key.update((i, j) for j in target.get(k, []))
        if k == "A1 provided":
            red.update({(i, 2), (i, 6), (i, 8)})
    ty, hh, rh = 2.03, 0.44, 0.272
    table(s5, L, ty, W, rows, [0.6, 3.25, 1.05, 1.6, 1.4, 1.4, 1.1, 0.9, 1.03], size=11, row_h=rh, head_h=hh,
          key_cells=key, red_cells=red, dim_from=2)
    by = ty + hh + rh * (len(rows) - 1) + 0.06
    text(s5, L, by, W, 0.22, [
        f"표 읽는 법: 한 줄은 윗줄에 단계 하나만 더한 결과. 파란 칸은 그 단계가 겨냥한 지표, 빨간 칸은 제공 코드에서 나빠진 값. 점프 높이는 {n_jump}번의 최소~최대."],
        size=10, color=MUTED)
    fy, fw, fh = by + 0.32, 4.2, 1.5                         # 그림은 4.2 x 1.5 로 만들어 둠 (report_figs.py)
    text(s5, L, fy, fw, 0.4, [[("실제 영상  ", {"bold": True, "color": BLUE}), (f"점프 {n_jump}번, 정답 없음", {})],
                              f"점프 높이: 제공 코드 {span(pj)}cm, 내 결과 {span(a8['jump_cm'])}cm"], size=11, space=0)
    picture(s5, res / "report" / "fig_hip_ours.png", L, fy + 0.42, w=fw)
    x2 = L + fw + 0.2
    text(s5, x2, fy, fw, 0.4, [[("가짜 데이터  ", {"bold": True, "color": BLUE}),
                                (f"점프 {jumps(s8)}cm, 정답 {truth_j}", {})],
                               f"공중 엉덩이 오차: 제공 코드 {sp['hip_rmse_flight_cm']:.1f}cm, 내 결과 {s8['hip_rmse_flight_cm']:.1f}cm"],
         size=11, space=0)
    picture(s5, sres / "report" / "fig_hip_ours.png", x2, fy + 0.42, w=fw)
    x3 = x2 + fw + 0.25
    box(s5, x3, fy, L + W - x3, 0.42 + fh, REDTINT)
    text(s5, x3 + 0.15, fy + 0.1, L + W - x3 - 0.3, 0.3 + fh, [
        [("남은 한계", {"bold": True, "color": RED, "size": 13})],
        f"뼈 길이 고정과 높이 복원은 튀는 가속도를 다시 키웠다 (A5 {R['A4 +outlier']['spike_ms2']:.0f}에서 {R['A5 +bones']['spike_ms2']:.0f}, "
        f"A8 {R['A7 +footlock']['spike_ms2']:.0f}에서 {R['A8 +flight']['spike_ms2']:.0f}).",
        f"실제 영상의 점프 높이는 정답이 없다. 물리식 g·T²/8({span(A['physics_cm'])}cm)보다 크게 나와, 정확도는 가짜 데이터로만 확인했다.",
        "회전 중 다리를 놓치는 문제(P6)는 못 고친다."], size=11, space=4)
    notes(s5, [
        "[5쪽] 내 후처리를 한 단계씩 켜며 비교 (실제 영상) + 가짜 데이터 검증",
        "표: A0은 원본, A1은 제공 코드, A2부터는 내 단계를 하나씩 더했다. 같은 영상, 같은 지표로 쟀다. 숫자는 results/" + name + "/ablation.json.",
        "지표: 떨림 = 관절 가속도 평균. 튀는 가속도 = 관절 가속도 상위 0.1% 값. 발 미끄러짐 = 닿은 발의 뒤꿈치와 발끝 수평 속도 평균. "
        "뼈 길이 변동 = 팔다리 뼈 길이의 변동계수 평균. 바닥 아래 = 0 아래로 내려간 발 관절 값 비율. 기울기 = 서 있을 때 수직에서 기운 각도. 점프 높이 = 점프마다 엉덩이가 올라간 최고 높이.",
        f"결과: 떨림 제거에서 떨림 {R['A2 +gap/heel']['jitter_ms2']:.1f}에서 {R['A3 +smooth']['jitter_ms2']:.1f} m/s², "
        f"튀는 값 제거에서 튀는 가속도 {R['A3 +smooth']['spike_ms2']:.0f}에서 {R['A4 +outlier']['spike_ms2']:.0f}, "
        f"뼈 길이 고정에서 변동 {R['A4 +outlier']['bone_cv_pct']:.1f}에서 0%, "
        f"기울기 보정에서 {R['A5 +bones']['tilt_deg']:.1f}에서 {R['A6 +level']['tilt_deg']:.2f}°, "
        f"디딘 발 고정에서 미끄러짐 {R['A6 +level']['slide_cms']:.1f}에서 {R['A7 +footlock']['slide_cms']:.1f} cm/s.",
        "표에서 튀는 값 제거(2)가 떨림 제거(3) 다음 줄에 있는 것은 효과를 따로 보이기 위해서다. 필터 전에는 일반 떨림이 지표를 지배해 튀는 값 효과가 묻힌다. 실제 실행 순서는 3쪽과 같이 튀는 값 제거가 먼저다.",
        f"점프 높이: A1~A7은 공중 높이를 복원하지 않아 0 근처에서 오르내린다 (음수도 그래서 나온다). A8에서만 {jumps(a8)} cm로 살아난다.",
        f"발 고정 효과가 가짜 데이터({SR['A6 +level']['slide_cms']:.0f}에서 {SR['A7 +footlock']['slide_cms']:.0f} cm/s)보다 작은 것은 회오리 발차기에 닿은 채로 도는 발(피벗)이 많아서다.",
        f"가짜 데이터: 스쿼트 1번과 점프 2번을 만든 뒤 떨림, 튀는 값, 느린 흔들림을 넣은 것으로 정답을 안다. 같은 코드를 돌리면 공중 구간 엉덩이 높이 오차가 "
        f"{sp['hip_rmse_flight_cm']:.1f}cm(제공 코드)에서 {s8['hip_rmse_flight_cm']:.1f}cm로 줄고, 점프 높이는 {jumps(s8)}cm로 정답 {truth_j}cm와 맞는다.",
        "한계 1: 뼈 길이 고정과 높이 복원은 튀는 가속도를 다시 키운다. 높이 복원은 2D 화면에서 잰 높이의 잡음이 들어오기 때문이다.",
        f"한계 2: 실제 영상의 점프 높이({jumps(a8)}cm)는 물리식 g·T²/8({' / '.join(f'{v:.0f}' for v in A['physics_cm'])}cm)보다 크다. "
        "회오리 발차기는 한 발이 먼저 뜨는 구간이 길어 이륙 시점이 모호하고, 체공 시간 T의 제곱에 비례하는 식이라 몇 프레임 차이로 값이 크게 변한다. 그래서 높이 정확도는 가짜 데이터로만 주장한다.",
        "한계 3: 회전 중 추적 실패(P6)는 입력이 틀린 것이라 후처리로 못 고친다. 카메라가 고정이어야 하고, 엉덩이가 원점이라 걸어서 이동하는 동작은 제자리걸음이 된다."])

    out = ROOT / "report" / "Assignment_3D_motiondata.pptx"
    prs.save(out)
    print(f"→ {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tornado_clip", sys.argv[2] if len(sys.argv) > 2 else "synthetic_jump")
