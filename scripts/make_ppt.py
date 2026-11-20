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
    ref_word = "truth" if synthetic else "physics g·T²/8"

    prs = Presentation(ROOT / "report" / "template.pptx")
    s2, s3, s4, s5 = (prs.slides[i] for i in (1, 2, 3, 4))
    for s in (s2, s3, s4, s5):
        clear_body(s)

    # ---------- 2쪽: 데이터 + 문제 찾기
    dur = len(info["frames"]) / info["fps"]
    if synthetic:
        data_line = [("Data  ", {"bold": True, "color": BLUE}),
                     (f"Squat + 2 jumps, {dur:.1f} s @ {info['fps']:.0f} fps, generated with known ground truth and "
                      f"MediaPipe-like errors (noise, ±3 % bone length, 4° camera tilt, {info['filled_frames']} missing frames). "
                      "Final-project videos are not filmed yet; the same scripts run on them unchanged.", {})]
    else:
        data_line = [("Data  ", {"bold": True, "color": BLUE}),
                     (f"{info['source']}: {dur:.1f} s @ {info['fps']:.0f} fps, {info['filled_frames']} missing frames.", {})]
    text(s2, 0.5, 1.4, 12.33, 0.75, [
        [("Extraction  ", {"bold": True, "color": BLUE}),
         ("scripts/extract.py (MediaPipe Pose): per frame 33 joints as 3D world coords [m, origin = hip centre] "
          "+ 2D image coords [px].", {})], data_line], size=13)
    picture(s2, res / "report" / "fig_problems.png", 0.5, 2.2, w=12.33)
    raw = M["raw"]
    rows = [["#", "Problem found", "Why it happens", "Measured on raw"],
            ["P1", "No floor, jump height lost", "World coords keep the hip at the origin", "hip y = 0 in every frame"],
            ["P2", "Jitter", "Each frame estimated independently", f"joint accel. {raw['jitter_ms2']:.1f} m/s²"],
            ["P3", "Bone length changes", "3D depth estimation error", f"bone length CV {raw['bone_cv_pct']:.1f} %"],
            ["P4", "Body leans (tilted floor)", "Camera not level", f"{R['A0 raw']['tilt_deg']:.1f}° while standing"],
            ["P5", "Missing frames dropped", "Provided loader skips empty frames", f"{info['filled_frames']} frames → time jumps"]]
    table(s2, 0.5, 5.25, 12.33, rows, [0.5, 3.4, 4.6, 3.83], size=11, row_h=0.31)

    # ---------- 3쪽: 후처리 방법
    box(s3, 0.5, 1.45, 5.0, 5.65, TINT)
    text(s3, 0.75, 1.65, 4.6, 0.4, [[("Required: provided method", {"bold": True, "color": BLUE, "size": 17})]])
    text(s3, 0.75, 2.05, 4.6, 0.3, ["p1_2_post_processing.py"], size=11, color=MUTED)
    code = box(s3, 0.75, 2.45, 4.5, 1.05, WHITE)
    text(s3, 0.9, 2.55, 4.3, 1.1, [
        "foot_y = min(y[31], y[32])  # toes", "y = y - foot_y  # every frame", "y = max(y, 0)   # clamp"],
        size=12, font="Courier New")
    text(s3, 0.75, 3.75, 4.6, 3.2, [
        [("+ ", {"bold": True, "color": GREEN}), ("Gives a floor: feet stand on y = 0", {})],
        [("+ ", {"bold": True, "color": GREEN}), ("Right while a foot touches the ground (squat goes down correctly)", {})],
        [("− ", {"bold": True, "color": RED}), ("Pulls the body to the floor in the air too → jumps disappear (P1)", {})],
        [("− ", {"bold": True, "color": RED}), ("Toes only: heels go below 0 and get clamped → foot shape squashed", {})],
        [("− ", {"bold": True, "color": RED}), ("No fix for jitter, bone length, tilt, missing frames (P2–P5)", {})]],
        size=14)

    text(s3, 5.9, 1.5, 6.9, 0.4, [[("Bonus: my pipeline  ", {"bold": True, "color": BLUE, "size": 17}),
                                   ("scripts/postprocess.py", {"color": MUTED, "size": 11})]])
    steps = [("Gap fill", "Linearly interpolate missing frames instead of skipping them", "P5"),
             ("Smooth", "Butterworth low-pass 6 Hz, run forward + backward (no time lag)", "P2"),
             ("Fix bones", "Each bone = its median length over the video; keep the direction", "P3"),
             ("Level", "Rotate so 'feet → hip' while standing points straight up (+y)", "P4"),
             ("Contact-aware height", "Feet at floor level in the 2D image → lowest heel/toe = 0 (no clamp). "
              "In the air → hip height measured in the image (px × m/px)", "P1")]
    for i, (title, desc, fix) in enumerate(steps):
        y = 2.05 + i * 0.93
        c = box(s3, 5.9, y + 0.08, 0.5, 0.5, BLUE, MSO_SHAPE.OVAL)
        tf = c.text_frame
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        r = tf.paragraphs[0].add_run(); r.text = str(i + 1)
        r.font.size, r.font.bold, r.font.color.rgb = Pt(16), True, WHITE
        text(s3, 6.6, y, 5.4, 0.85, [[(title, {"bold": True, "size": 14})], desc], size=12)
        tag = box(s3, 12.15, y + 0.12, 0.65, 0.38, REDTINT)
        tf = tag.text_frame
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        r = tf.paragraphs[0].add_run(); r.text = fix
        r.font.size, r.font.bold, r.font.color.rgb = Pt(12), True, RED
    text(s3, 5.9, 6.75, 6.9, 0.35, ["Every step can be switched off (--no-smooth, --no-bones, ...) → one-change experiment, p.5"],
         size=11, color=MUTED)

    # ---------- 4쪽: 필수 비교 raw vs provided
    P = R["A1 provided"]   # 5쪽 표와 같은 숫자를 쓰도록 ablation.json에서
    jit_up = (R["A1 provided"]["jitter_ms2"] / R["A0 raw"]["jitter_ms2"] - 1) * 100
    stats = [(f"{R['A1 provided']['jump_cm'][0]:.1f} cm",
              f"jump height after provided method ({ref_word} {truth_j[0]:.1f} cm): flight is erased"),
             (f"+{jit_up:.0f} %",
              f"jitter {R['A0 raw']['jitter_ms2']:.1f} → {R['A1 provided']['jitter_ms2']:.1f} m/s²: the per-frame shift "
              "spreads foot noise to every joint"),
             (f"{R['A1 provided']['clamp_pct']:.1f} %",
              "of heel/toe values were below the floor before clamping → squashed to 0")]
    for i, (big, lab) in enumerate(stats):
        x = 0.5 + i * 4.19
        box(s4, x, 1.45, 3.95, 1.3, REDTINT)
        text(s4, x + 0.2, 1.52, 3.6, 0.6, [[(big, {"bold": True, "size": 30, "color": RED})]])
        text(s4, x + 0.2, 2.1, 3.6, 0.6, [lab], size=11)
    picture(s4, res / "report" / "fig_provided.png", 0.5, 2.95, h=3.3)
    vx = 0.5 + 3.3 * 2006 / 710 + 0.3
    vw = 12.83 - vx
    verdict = [[("Before → after (same input)", {"bold": True, "color": BLUE, "size": 15})],
               [("Works: ", {"bold": True, "color": GREEN}),
                ("standing and squat follow the truth" + (f" (hip error {P['hip_rmse_cm']:.1f} cm overall)" if synthetic else ""), {})],
               [("Fails: ", {"bold": True, "color": RED}),
                ("feet are glued to the floor during jumps" + (f" (hip error {P['hip_rmse_flight_cm']:.1f} cm in the air)" if synthetic else ""), {})],
               [("Why: ", {"bold": True}),
                ("world coords have no global height, and the code assumes a foot touches the floor in every frame", {})]]
    text(s4, vx, 3.05, vw, 3.2, verdict, size=12)
    text(s4, 0.5, 6.5, 12.33, 0.5, [[("Visual check: ", {"bold": True, "color": BLUE}),
                                     ("scripts/viser_compare.py plays raw / provided / mine side by side in Viser; "
                                      "results/" + name + "/compare.mp4 is the recorded comparison.", {})]], size=11, color=MUTED)

    # ---------- 5쪽: 보너스, 한 단계씩 켜기
    for sh in s5.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip() == "Results & Evaluation":
            sh.text_frame.paragraphs[0].runs[0].text = "Results & Evaluation: One Change at a Time"
    order = ["A0 raw", "A1 provided", "A2 +gap/heel", "A3 +smooth", "A4 +bones", "A5 +level", "A6 +flight"]
    change = {"A0 raw": "MediaPipe output", "A1 provided": "provided p1_2", "A2 +gap/heel": "+ gap fill, heel, no clamp",
              "A3 +smooth": "+ smoothing", "A4 +bones": "+ bone length fix", "A5 +level": "+ tilt correction",
              "A6 +flight": "+ contact-aware height"}
    err_col = "hip_rmse_flight_cm" if synthetic else "clamp_pct"
    head = ["Step", "Change (vs row above)", "Jitter [m/s²]", "Bone CV [%]", "Below floor [%]", "Tilt [°]",
            "Hip error in air [cm]" if synthetic else "—", f"Jump [cm] ({ref_word} {'/'.join(f'{v:g}' for v in truth_j)})"]
    rows, bold, red = [head], set(), set()
    target = {"A2 +gap/heel": 4, "A3 +smooth": 2, "A4 +bones": 3, "A5 +level": 5, "A6 +flight": 6}
    for i, k in enumerate(order, 1):
        r = R[k]
        g = lambda key: "-" if key not in r else (f"{r[key]:g}" if not isinstance(r[key], list) else " / ".join(f"{v:g}" for v in r[key]))
        rows.append([k.split()[0], change[k], g("jitter_ms2"), g("bone_cv_pct"), g("clamp_pct"), g("tilt_deg"),
                     g(err_col) if synthetic else "", g("jump_cm")])
        if k in target:
            bold.add((i, target[k]))
        if k == "A6 +flight":
            bold.add((i, 7))
        if k == "A1 provided":
            red.update({(i, 2), (i, 4), (i, 7)})
    table(s5, 0.5, 1.4, 12.33, rows, [0.55, 2.75, 1.35, 1.25, 1.4, 1.0, 1.75, 2.28], size=11, row_h=0.36,
          bold_cells=bold, red_cells=red)
    picture(s5, res / "ablation_hip.png", 0.5, 4.4, h=2.6)
    lx = 0.5 + 2.6 * 1500 / 510 + 0.3
    text(s5, lx, 4.4, 12.83 - lx, 2.7, [
        [("Each step lowers the error it targets", {"bold": True, "color": BLUE, "size": 14})],
        "Only A6 brings the jump back: steps A2–A5 cannot, because the height is not in the 3D data.",
        [("Limits: ", {"bold": True, "color": RED}),
         ("needs a fixed camera; no walking translation (hip stays in place); "
          + ("validated on synthetic data, real videos next." if synthetic else "6 Hz filter softens very fast motion."), {})]],
        size=12)

    out = ROOT / "report" / "Assignment_3D_motiondata.pptx"
    prs.save(out)
    print(f"→ {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "synthetic_jump")
