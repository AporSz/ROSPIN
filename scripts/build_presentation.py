"""Build the 7-minute (8-slide, no-demo) Dr. Equator PowerPoint presentation."""

from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "figures"
OUT_PATH = ROOT / "docs" / "Dr_Equator_Presentation.pptx"

# Okabe-Ito scientific palette matching figures and paper
C_DARK = RGBColor(15, 23, 42)        # #0f172a
C_TEXT = RGBColor(31, 35, 40)        # #1f2328
C_MUTED = RGBColor(87, 96, 106)      # #57606a
C_BLUE = RGBColor(0, 114, 178)       # #0072B2
C_SKY = RGBColor(86, 180, 233)       # #56B4E9
C_GREEN = RGBColor(0, 158, 115)      # #009E73
C_VERMILION = RGBColor(213, 94, 0)   # #D55E00
C_PURPLE = RGBColor(204, 121, 167)   # #CC79A7
C_ORANGE = RGBColor(230, 159, 0)     # #E69F00
C_BG = RGBColor(255, 255, 255)
C_SURFACE = RGBColor(246, 249, 252)  # #f6f9fc
C_BORDER = RGBColor(208, 217, 227)   # #d0d9e3
C_TINT_BLUE = RGBColor(235, 245, 252)
C_TINT_GREEN = RGBColor(230, 247, 241)
C_TINT_WARN = RGBColor(255, 244, 235)
C_TINT_PURPLE = RGBColor(250, 240, 246)

FONT_MAIN = "Segoe UI"


def set_notes(slide, text: str) -> None:
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = text


def add_top_spectrum_bar(slide) -> None:
    stops = [C_BLUE, C_SKY, C_GREEN, C_PURPLE, C_VERMILION]
    w = Inches(13.333) / len(stops)
    for i, color in enumerate(stops):
        bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, int(i * w), 0, int(w) + 1, Inches(0.07)
        )
        bar.fill.solid()
        bar.fill.fore_color.rgb = color
        bar.line.fill.background()


def add_header(slide, kicker: str, title: str, badge: str) -> None:
    add_top_spectrum_bar(slide)

    # Kicker pill
    k_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.24), Inches(9.5), Inches(0.28))
    ktf = k_box.text_frame
    ktf.word_wrap = True
    ktf.margin_left = ktf.margin_top = ktf.margin_right = ktf.margin_bottom = 0
    kp = ktf.paragraphs[0]
    kr = kp.add_run()
    kr.text = kicker.upper()
    kr.font.name = FONT_MAIN
    kr.font.size = Pt(10.5)
    kr.font.bold = True
    kr.font.color.rgb = C_BLUE

    # Speaker / timing pill
    pill = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(10.25), Inches(0.24), Inches(2.48), Inches(0.34)
    )
    pill.adjustments[0] = 0.5
    pill.fill.solid()
    pill.fill.fore_color.rgb = C_TINT_BLUE
    pill.line.color.rgb = RGBColor(184, 216, 238)
    pill.line.width = Pt(1)
    ptf = pill.text_frame
    ptf.word_wrap = False
    ptf.vertical_anchor = MSO_ANCHOR.MIDDLE
    pp = ptf.paragraphs[0]
    pp.alignment = PP_ALIGN.CENTER
    pr = pp.add_run()
    pr.text = badge
    pr.font.name = FONT_MAIN
    pr.font.size = Pt(10.5)
    pr.font.bold = True
    pr.font.color.rgb = RGBColor(11, 79, 120)

    # Slide title
    t_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.52), Inches(12.1), Inches(0.55))
    ttf = t_box.text_frame
    ttf.word_wrap = True
    ttf.margin_left = ttf.margin_top = ttf.margin_right = ttf.margin_bottom = 0
    tp = ttf.paragraphs[0]
    tr = tp.add_run()
    tr.text = title
    tr.font.name = FONT_MAIN
    tr.font.size = Pt(21.5)
    tr.font.bold = True
    tr.font.color.rgb = C_DARK

    # Divider line
    line = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.12), Inches(12.133), Inches(0.025)
    )
    line.fill.solid()
    line.fill.fore_color.rgb = C_BLUE
    line.line.fill.background()


def add_footer(slide, slide_num: int, total: int = 8) -> None:
    line = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(7.04), Inches(12.133), Inches(0.012)
    )
    line.fill.solid()
    line.fill.fore_color.rgb = C_BORDER
    line.line.fill.background()

    lbox = slide.shapes.add_textbox(Inches(0.6), Inches(7.08), Inches(8.0), Inches(0.28))
    ltf = lbox.text_frame
    ltf.margin_left = ltf.margin_top = 0
    lp = ltf.paragraphs[0]
    lr = lp.add_run()
    lr.text = "Team Dr. Equator · ROSPIN Scientific Research Track (2026)"
    lr.font.name = FONT_MAIN
    lr.font.size = Pt(10)
    lr.font.color.rgb = C_MUTED

    rbox = slide.shapes.add_textbox(Inches(11.2), Inches(7.08), Inches(1.533), Inches(0.28))
    rtf = rbox.text_frame
    rtf.margin_right = rtf.margin_top = 0
    rp = rtf.paragraphs[0]
    rp.alignment = PP_ALIGN.RIGHT
    rr = rp.add_run()
    rr.text = f"{slide_num} / {total}"
    rr.font.name = FONT_MAIN
    rr.font.size = Pt(10)
    rr.font.bold = True
    rr.font.color.rgb = C_MUTED


def add_rich_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    items: list[tuple[str, str]],
    font_size: float = 13.5,
    space_after: float = 10,
    bullet_color: RGBColor = C_BLUE,
) -> None:
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0

    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.22

        rb = p.add_run()
        rb.text = "● "
        rb.font.name = FONT_MAIN
        rb.font.size = Pt(font_size - 2)
        rb.font.color.rgb = bullet_color

        if lead:
            rl = p.add_run()
            rl.text = lead + " "
            rl.font.name = FONT_MAIN
            rl.font.size = Pt(font_size)
            rl.font.bold = True
            rl.font.color.rgb = C_DARK

        rt = p.add_run()
        rt.text = body
        rt.font.name = FONT_MAIN
        rt.font.size = Pt(font_size)
        rt.font.color.rgb = C_TEXT


def add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    heading: str,
    accent: RGBColor = C_BLUE,
    fill_color: RGBColor = C_SURFACE,
):
    card = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    card.adjustments[0] = 0.03
    card.fill.solid()
    card.fill.fore_color.rgb = fill_color
    card.line.color.rgb = C_BORDER
    card.line.width = Pt(1)

    # Top accent bar
    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(left + 0.02), Inches(top), Inches(width - 0.04), Inches(0.055)
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent
    bar.line.fill.background()

    # Heading
    hbox = slide.shapes.add_textbox(
        Inches(left + 0.18), Inches(top + 0.14), Inches(width - 0.36), Inches(0.36)
    )
    htf = hbox.text_frame
    htf.word_wrap = True
    htf.margin_left = htf.margin_top = 0
    hp = htf.paragraphs[0]
    hr = hp.add_run()
    hr.text = heading
    hr.font.name = FONT_MAIN
    hr.font.size = Pt(14.5)
    hr.font.bold = True
    hr.font.color.rgb = C_DARK
    return card


def add_callout(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    lead: str,
    text: str,
    accent: RGBColor = C_BLUE,
    bg: RGBColor = C_TINT_BLUE,
    font_size: float = 12.5,
) -> None:
    box = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    box.adjustments[0] = 0.04
    box.fill.solid()
    box.fill.fore_color.rgb = bg
    box.line.color.rgb = accent
    box.line.width = Pt(1)

    stripe = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(left), Inches(top + 0.03), Inches(0.07), Inches(height - 0.06)
    )
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = accent
    stripe.line.fill.background()

    tb = slide.shapes.add_textbox(
        Inches(left + 0.16), Inches(top + 0.08), Inches(width - 0.28), Inches(height - 0.16)
    )
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.line_spacing = 1.18

    rl = p.add_run()
    rl.text = lead + " "
    rl.font.name = FONT_MAIN
    rl.font.size = Pt(font_size)
    rl.font.bold = True
    rl.font.color.rgb = C_DARK

    rt = p.add_run()
    rt.text = text
    rt.font.name = FONT_MAIN
    rt.font.size = Pt(font_size)
    rt.font.color.rgb = C_TEXT


def add_figure_card(
    slide,
    img_path: Path,
    left: float,
    top: float,
    width: float,
    height: float,
    caption: str,
) -> None:
    frame = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    frame.adjustments[0] = 0.02
    frame.fill.solid()
    frame.fill.fore_color.rgb = C_BG
    frame.line.color.rgb = C_BORDER
    frame.line.width = Pt(1)

    cap_h = 0.44
    pad = 0.10
    avail_w = Inches(width - 2 * pad)
    avail_h = Inches(height - cap_h - 2 * pad)

    if img_path.exists():
        with Image.open(img_path) as im:
            w_px, h_px = im.size
        scale = min(avail_w / w_px, avail_h / h_px)
        pic_w = int(w_px * scale)
        pic_h = int(h_px * scale)
        pic_x = int(Inches(left + pad) + (avail_w - pic_w) / 2)
        pic_y = int(Inches(top + pad) + (avail_h - pic_h) / 2)
        slide.shapes.add_picture(str(img_path), pic_x, pic_y, width=pic_w, height=pic_h)
    else:
        miss = slide.shapes.add_textbox(
            Inches(left + 0.2), Inches(top + height / 2 - 0.2), Inches(width - 0.4), Inches(0.4)
        )
        miss.text_frame.paragraphs[0].text = f"[Missing figure: {img_path.name}]"

    cbox = slide.shapes.add_textbox(
        Inches(left + 0.12), Inches(top + height - cap_h), Inches(width - 0.24), Inches(cap_h - 0.04)
    )
    ctf = cbox.text_frame
    ctf.word_wrap = True
    ctf.margin_left = ctf.margin_top = ctf.margin_right = ctf.margin_bottom = 0
    cp = ctf.paragraphs[0]
    cp.alignment = PP_ALIGN.CENTER
    cr = cp.add_run()
    cr.text = caption
    cr.font.name = FONT_MAIN
    cr.font.size = Pt(10)
    cr.font.color.rgb = C_MUTED


def build_deck() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # -------------------------------------------------------------------------
    # SLIDE 1: Title, Research Question & Visual Hook (0:00 - 0:45 | Lucian)
    # -------------------------------------------------------------------------
    s1 = prs.slides.add_slide(blank)
    add_header(
        s1,
        "ROSPIN Scientific Research · Project Dr. Equator",
        "Measuring Bright-Pixel Outliers ('Snow') in GOES-16/18 ABI Imagery",
        "Slide 1 · Lucian (0:45)",
    )
    add_rich_bullets(
        s1,
        left=0.6,
        top=1.35,
        width=5.65,
        height=3.9,
        items=[
            (
                "Research Question:",
                "During extreme May–June 2024 solar storms at geostationary orbit (L ≈ 6.6), do isolated Type I bright-pixel outliers increase in quality-checked GOES ABI Level-1b (DQF == 0) imagery—or are anomalies dominated by scene texture?",
            ),
            (
                "Team Dr. Equator:",
                "Lucian Popescu · Claudiu Grigore · Apor-Tamás Szakács",
            ),
            (
                "Dataset Scope:",
                "2,878 projection-corrected GOES-16 & GOES-18 ABI L1b-RadF scans (718 paired epochs) matched with 1-min GOES-16 XRS & SGPS records across five 24-hour windows.",
            ),
        ],
        font_size=13.5,
        space_after=12,
    )
    add_callout(
        s1,
        left=0.6,
        top=5.35,
        width=5.65,
        height=1.42,
        lead="Direct Visual Contrast (Figure 5):",
        text="Native 0.5 km deep-night C02 Pacific frames isolate compact >5σ_MAD candidates—showing a 2-pixel +31.3σ_MAD cluster at 06:05 UTC on May 11 against a clean 0-hit quiet baseline.",
        accent=C_BLUE,
        bg=C_TINT_BLUE,
        font_size=12.5,
    )
    add_figure_card(
        s1,
        FIG_DIR / "figure_5_detector_snow_stamp.png",
        left=6.45,
        top=1.3,
        width=6.28,
        height=5.5,
        caption="Figure 5 — Native 0.5 km C02 nightside stamp: quiet baseline (0 hits, SZA=164.6°) vs. May 11 06:05 UTC storm (2-px +31.3σ_MAD cluster, 0.515 ppm, SZA=158.2°).",
    )
    add_footer(s1, 1)
    set_notes(
        s1,
        "0:00–0:45 (Lucian, 45s): Welcome! We investigated whether extreme May–June 2024 solar storms trigger detectable Type I single-event upset outliers in calibrated GOES-16 and GOES-18 ABI Earth imagery. Look at Figure 5 on the right: in deep-night 0.5 km visible imagery over the Pacific, we can isolate a compact 2-pixel +31.3-sigma spike during the May 11 storm against a zero-hit quiet baseline. Across 2,878 scans, we tested whether these outliers track solar X-rays and protons once scene weather is controlled.",
    )

    # -------------------------------------------------------------------------
    # SLIDE 2: Physics, Anomaly Taxonomy & 5-Window Design (0:45 - 1:35 | Lucian)
    # -------------------------------------------------------------------------
    s2 = prs.slides.add_slide(blank)
    add_header(
        s2,
        "Shielding Physics, Anomaly Taxonomy & Experimental Design",
        "Separating Penetrating Proton Spikes (Type I) from Weather Regimes (Types II–V)",
        "Slide 2 · Lucian (0:50)",
    )
    add_card(s2, 0.6, 1.3, 5.85, 2.55, "1. Detector Physics & Anomaly Taxonomy", accent=C_PURPLE)
    add_rich_bullets(
        s2,
        left=0.78,
        top=1.82,
        width=5.5,
        height=1.95,
        items=[
            (
                "Aperture Cutoff (~2–4 mm Al-eq):",
                "Soft flare X-rays (XRS-B, 0.1–0.8 nm) stop in front optics; only energetic protons (≳30–50 MeV) penetrate to Si (C02) and HgCdTe (C13) focal planes.",
            ),
            (
                "Type I vs. Types II–V:",
                "Particle strikes cause instantaneous Type I point spikes, whereas evolving clouds in thermal IR (C13) create sustained Type II/V baseline and regime shifts.",
            ),
            (
                "Why Nightside C02:",
                "Gating C02 to solar zenith angle SZA > 90° eliminates solar reflection and cloud-top thermal contrast to isolate Type I detector noise.",
            ),
        ],
        font_size=12.2,
        space_after=7,
        bullet_color=C_PURPLE,
    )

    add_card(s2, 0.6, 4.02, 5.85, 2.78, "2. Locked Dual-Satellite Pacific Geometry", accent=C_GREEN)
    add_rich_bullets(
        s2,
        left=0.78,
        top=4.54,
        width=5.5,
        height=2.15,
        items=[
            (
                "Dark-Ocean ROI:",
                "[-5°, 5°] × [-110°, -100°] (>1,000 km west of Galápagos), achieving 1.000 shared 0.05° geographic support across all 718 matched scan pairs.",
            ),
            (
                "Symmetric Views:",
                "GOES-16 (75.2°W) and GOES-18 (137.0°W) view the ROI at matched zenith angle θ_v ≈ 34° (sec θ_v ≈ 1.21, local midnight 07:00 UTC).",
            ),
            (
                "Archive Coverage:",
                "2,878 scans total (144/144 per satellite/band, except event_3 G16 C13 with 142/144 due to two NOAA-absent cadences).",
            ),
        ],
        font_size=12.2,
        space_after=7,
        bullet_color=C_GREEN,
    )

    # Compact Table 1 on Right
    t_title = s2.shapes.add_textbox(Inches(6.65), Inches(1.28), Inches(6.1), Inches(0.32))
    tp = t_title.text_frame.paragraphs[0]
    tr = tp.add_run()
    tr.text = "Five 24-Hour Experimental Windows (GOES-16 XRS-B & Reconstructed SGPS)"
    tr.font.name = FONT_MAIN
    tr.font.size = Pt(12.5)
    tr.font.bold = True
    tr.font.color.rgb = C_DARK

    rows_data = [
        ["Window", "Experimental Role", "Flare Peak", ">10 MeV", ">100 MeV"],
        ["event_1", "May Storm (GLE #74)", "X5.8 (May 11)", "324.0 pfu", "6.65 pfu"],
        ["event_2", "Strong Flare + SEP", "X8.7 (May 14)", "101.2 pfu", "0.38 pfu"],
        ["event_3", "June Proton Peak", "M9.8 (Jun 08)", "942.4 pfu", "13.85 pfu"],
        ["control_flare", "Non-SPE X-Ray Control", "X4.5 (May 06)", "0.78 pfu", "0.35 pfu"],
        ["baseline", "Pre-Storm Quiet Control", "Quiet / M1.9", "0.89 pfu", "0.36 pfu"],
    ]
    table_shape = s2.shapes.add_table(6, 5, Inches(6.65), Inches(1.65), Inches(6.08), Inches(3.25))
    tbl = table_shape.table
    col_widths = [Inches(1.18), Inches(1.75), Inches(1.25), Inches(0.95), Inches(0.95)]
    for idx, w in enumerate(col_widths):
        tbl.columns[idx].width = w

    for r_idx, row in enumerate(rows_data):
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.07)
            cell.margin_right = Inches(0.07)
            cell.margin_top = Inches(0.05)
            cell.margin_bottom = Inches(0.05)
            cell.fill.solid()
            if r_idx == 0:
                cell.fill.fore_color.rgb = C_DARK
            elif r_idx in (1, 2, 3):
                cell.fill.fore_color.rgb = C_TINT_WARN if r_idx % 2 == 1 else C_BG
            elif r_idx == 4:
                cell.fill.fore_color.rgb = C_TINT_GREEN
            else:
                cell.fill.fore_color.rgb = C_TINT_BLUE

            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.RIGHT if c_idx >= 3 else PP_ALIGN.LEFT
            run = p.add_run()
            run.text = val
            run.font.name = FONT_MAIN
            run.font.size = Pt(11.2)
            run.font.bold = (r_idx == 0 or c_idx == 0)
            run.font.color.rgb = C_BG if r_idx == 0 else C_TEXT

    add_callout(
        s2,
        left=6.65,
        top=5.12,
        width=6.08,
        height=1.68,
        lead="Why Five Windows?",
        text="Comparing three proton-rich storms (event_1..3) against both a quiet baseline and a bright non-proton X4.5 flare (control_flare) separates penetrating >30–50 MeV proton effects from soft X-ray bursts and diurnal cloud cycles.",
        accent=C_VERMILION,
        bg=C_TINT_WARN,
        font_size=12.2,
    )
    add_footer(s2, 2)
    set_notes(
        s2,
        "0:45–1:35 (Lucian, 50s): Physics dictates our experimental design. Soft flare X-rays stop at the front optics, whereas protons above 30 to 50 MeV can penetrate ABI's housing and trigger instantaneous Type I point spikes. Meanwhile, cloud evolution in thermal infrared C13 creates Type II and V weather shifts. That is why we pair nightside visible C02 with all-sky C13 across five 24-hour windows—including an X4.5 control flare with almost zero protons.",
    )

    # -------------------------------------------------------------------------
    # SLIDE 3: Pipeline & Empirical Calibration (1:35 - 2:30 | Claudiu)
    # -------------------------------------------------------------------------
    s3 = prs.slides.add_slide(blank)
    add_header(
        s3,
        "Native-Grid Dark-Target Methodology & Calibration",
        "3×3 Local-Median MAD Spike Detector & Empirical Baseline Injection Curves",
        "Slide 3 · Claudiu (0:55)",
    )
    steps = [
        ("1. Native-Grid Crops", "Keep C02 (0.5 km) & C13 (2.0 km) at native grids—avoiding 16× spatial dilution.", C_BLUE),
        ("2. DQF & SZA Gating", "Audit DQF 1–4 fractions; gate C02 to SZA > 90°; median-fill non-DQF=0 pixels.", C_GREEN),
        ("3. 3×3 MAD High-Pass", "Residual r = R − Median_3×3(R); flag positive spikes > 5σ_MAD (ppm).", C_VERMILION),
        ("4. Streak Morphology", "8-connected labeling separates 1-px spikes from multi-pixel cosmic streaks.", C_PURPLE),
    ]
    for idx, (st_title, st_body, st_col) in enumerate(steps):
        x = 0.6 + idx * 3.08
        add_card(s3, x, 1.28, 2.9, 1.48, st_title, accent=st_col)
        tb = s3.shapes.add_textbox(Inches(x + 0.16), Inches(1.78), Inches(2.58), Inches(0.9))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = 0
        p = tf.paragraphs[0]
        p.line_spacing = 1.18
        r = p.add_run()
        r.text = st_body
        r.font.name = FONT_MAIN
        r.font.size = Pt(11.3)
        r.font.color.rgb = C_TEXT

    add_figure_card(
        s3,
        FIG_DIR / "figure_1_method_and_injection.png",
        left=0.6,
        top=2.92,
        width=8.1,
        height=3.95,
        caption="Figure 1 — Locked 105°W Pacific ROI, baseline C13 +8σ 2×2 injection patch, and empirical recovery curves (95% Wilson CIs).",
    )

    add_card(s3, 8.9, 2.92, 3.83, 3.95, "Calibration Takeaways", accent=C_BLUE)
    add_rich_bullets(
        s3,
        left=9.08,
        top=3.45,
        width=3.5,
        height=3.3,
        items=[
            (
                "1,728 C02 & 3,456 C13 Trials:",
                "Injected synthetic 1-px and 2×2 spikes into real baseline G16 scans.",
            ),
            (
                "+5σ Sensitivity:",
                "1-px recovery is 42.2% (C02) and 30.6% (C13); 2×2 recovery is <1%.",
            ),
            (
                "+8σ Full Recovery:",
                "Reaches 100% / 100% in C02 and 95.0% / 87.3% in C13.",
            ),
            (
                "Baseline Floor:",
                "Mean candidate rates are 220.5 ppm (C02) vs. 60,474.3 ppm (C13) from cloud texture.",
            ),
        ],
        font_size=11.8,
        space_after=9,
        bullet_color=C_BLUE,
    )
    add_footer(s3, 3)
    set_notes(
        s3,
        "1:35–2:30 (Claudiu, 55s): Our pipeline processes C02 at 0.5 km and C13 at 2 km on their native grids so single-pixel spikes aren't diluted by 16x averaging. We audit DQF flags first, restrict C02 to SZA above 90 degrees, and flag pixels exceeding 5 robust MAD standard deviations above a 3x3 local median. Figure 1 calibrates this detector on real baseline scans: at +8 sigma we recover 100% of C02 and 95% of C13 single-pixel injections, while baseline candidate rates sit at 220 ppm in nightside C02 versus over 60,000 ppm in textured C13 clouds.",
    )

    # -------------------------------------------------------------------------
    # SLIDE 4: May 2024 Storm Case Study (2:30 - 3:25 | Lucian)
    # -------------------------------------------------------------------------
    s4 = prs.slides.add_slide(blank)
    add_header(
        s4,
        "Storm Case Study · Event 1 (GLE #74, May 10–11, 2024)",
        "Solar X-Ray & Proton Evolution vs. GOES-16 ABI Outlier Time Series",
        "Slide 4 · Lucian (0:55)",
    )
    add_figure_card(
        s4,
        FIG_DIR / "figure_2_event1_timeseries.png",
        left=0.6,
        top=1.28,
        width=8.25,
        height=5.55,
        caption="Figure 2 — Event 1 (May 10 18:00Z → May 11 18:00Z): GOES-16 XRS-B (X5.8 at 01:23Z), ABI C02/C13 outlier rates, and reconstructed SGPS protons.",
    )
    add_card(s4, 9.05, 1.28, 3.68, 5.55, "Key Event 1 Observations", accent=C_VERMILION)
    add_rich_bullets(
        s4,
        left=9.22,
        top=1.82,
        width=3.35,
        height=4.85,
        items=[
            (
                "Prompt X5.8 Flare:",
                "XRS-B peaks at 01:23 UTC on May 11 (5.82 × 10⁻⁴ W m⁻²) during local evening over the 105°W Pacific ROI.",
            ),
            (
                "Delayed Hard Protons:",
                "Reconstructed >100 MeV flux peaks 5.7 hours later at 07:06 UTC (6.65 pfu), right near local midnight (07:00 UTC).",
            ),
            (
                "Quiet Deep-Night C02:",
                "During SZA ≥ 105° deep night, C02 outlier rates collapse near 0 ppm despite peak >100 MeV proton flux; twilight edges (90°–105°) drive the 167.5 ppm window mean.",
            ),
            (
                "Smooth C13 Weather Curve:",
                "Infrared C13 varies smoothly with tropical convective cloud evolution rather than sharp proton bursts.",
            ),
        ],
        font_size=12.0,
        space_after=11,
        bullet_color=C_VERMILION,
    )
    add_footer(s4, 4)
    set_notes(
        s4,
        "2:30–3:25 (Lucian, 55s): Figure 2 shows the full 24-hour timeline of the May 10–11 storm. The X5.8 solar flare peaks at 01:23 UTC, while penetrating >100 MeV protons peak at 07:06 UTC—right at local midnight over our Pacific ROI. Crucially, during deep night when solar scatter is absent, the blue C02 outlier rate stays near zero despite the proton peak, whereas C13 follows smooth meteorological cloud evolution.",
    )

    # -------------------------------------------------------------------------
    # SLIDE 5: Formal Event-vs-Control Inference (P1) (3:25 - 4:25 | Claudiu)
    # -------------------------------------------------------------------------
    s5 = prs.slides.add_slide(blank)
    add_header(
        s5,
        "Formal Event-vs-Control Statistical Inference (P1)",
        "Nightside C02 Confirms Null Result; Bidirectional C13 Shifts Reflect Clouds",
        "Slide 5 · Claudiu (1:00)",
    )
    add_figure_card(
        s5,
        FIG_DIR / "figure_3_event_comparison.png",
        left=0.6,
        top=1.28,
        width=6.65,
        height=5.55,
        caption="Figure 3 — Five-window GOES-16 C13 means with 95% circular moving-block bootstrap intervals (stats_summary.csv; paired contrasts in event_vs_control.csv).",
    )
    add_card(s5, 7.45, 1.28, 5.28, 3.85, "24 Paired Block-Bootstrap Contrasts", accent=C_GREEN)
    add_rich_bullets(
        s5,
        left=7.63,
        top=1.80,
        width=4.95,
        height=3.25,
        items=[
            (
                "Method (event_vs_control.csv):",
                "Δμ = x̄_event − x̄_control across 24 (sat, band, event, control) pairs using 60-min (6-scan) circular moving-block bootstrap 95% CIs, block permutations, and BH FDR.",
            ),
            (
                "Nightside C02 (12/12 Null):",
                "Every 95% CI across G16 & G18 straddles zero (p ∈ [0.614, 0.909], all q = 0.9085)—zero storm-driven Type I spike elevation.",
            ),
            (
                "Event 1 C13 (Null after FDR):",
                "No significant elevation vs. control_flare (q = 0.9085) or baseline (G16 q = 0.1643; G18 q = 0.0986).",
            ),
            (
                "Bidirectional C13 Shifts:",
                "event_2 drops (−15.2k to −23.1k ppm, q ≤ 0.012) while event_3 rises (+15.7k to +24.9k ppm, q ≤ 0.012) in lockstep on G16 & G18.",
            ),
        ],
        font_size=11.8,
        space_after=8,
        bullet_color=C_GREEN,
    )
    add_callout(
        s5,
        left=7.45,
        top=5.28,
        width=5.28,
        height=1.55,
        lead="Physical Proof of Weather Confounding:",
        text="Ionizing particle strikes are strictly additive and cannot suppress outlier rates by ~23,000 ppm during event_2. Synchronized G16/G18 shifts prove synoptic cloud-cover variability across 24-hour windows.",
        accent=C_VERMILION,
        bg=C_TINT_WARN,
        font_size=12.0,
    )
    add_footer(s5, 5)
    set_notes(
        s5,
        "3:25–4:25 (Claudiu, 60s): Moving beyond descriptive means, we computed 24 formal storm-minus-control contrasts using 60-minute moving-block bootstrap confidence intervals and Benjamini-Hochberg FDR adjustment. In nightside C02, all 12 storm-vs-control intervals straddle zero with q = 0.9085—confirming no detectable radiation-induced spike elevation. In C13, Event 1 is null after FDR, while Event 2 drops by up to 23,000 ppm and Event 3 rises by up to 25,000 ppm identically on both satellites. Because particle strikes are strictly additive and cannot reduce outliers in Event 2, these bidirectional shifts prove synoptic cloud-cover confounding.",
    )

    # -------------------------------------------------------------------------
    # SLIDE 6: Cross-Validation & Gap-Aware Lags (P0) (4:25 - 5:25 | Apor)
    # -------------------------------------------------------------------------
    s6 = prs.slides.add_slide(blank)
    add_header(
        s6,
        "Dual-Satellite Cross-Validation & Gap-Aware Lags (P0)",
        "High Spatial Mask Overlap & Null Lag Inference on a Uniform 10-Min UTC Grid",
        "Slide 6 · Apor (1:00)",
    )
    add_figure_card(
        s6,
        FIG_DIR / "figure_4_cross_validation_and_lags.png",
        left=0.6,
        top=1.28,
        width=6.65,
        height=5.55,
        caption="Figure 4 — Co-temporal Event 1 C13 scatter (G16 vs. G18) and descriptive signed correlations at selected lags.",
    )
    add_card(s6, 7.45, 1.28, 5.28, 3.85, "Spatial Overlap & Gap-Aware Permutation Audit", accent=C_BLUE)
    add_rich_bullets(
        s6,
        left=7.63,
        top=1.80,
        width=4.95,
        height=3.25,
        items=[
            (
                "718 Aligned G16/G18 Pairs:",
                "Scan rates correlate strongly (r = 0.873–0.999), and geographic outlier masks overlap heavily (mean spatial Jaccard 0.427–0.550; coincident fraction 0.621–0.960)—reflecting shared cloud decks.",
            ),
            (
                "10-Min UTC Grid Reindexing (P0):",
                "stats_summary_gapaware.csv masks missing cadences as NaN across the 730-min event_2 C02 daylight gap and 2 missing event_3 scans (shifting G16 C02 event_2 XRS-B lag from +160 to 0 min).",
            ),
            (
                "Selected-Peak Permutation Test:",
                "Repeating the full ±180 min lag search inside every circular shift yields min p = 0.010 and min FDR q = 0.559 across all 80 series (zero < 0.05).",
            ),
        ],
        font_size=11.8,
        space_after=9,
        bullet_color=C_BLUE,
    )
    add_callout(
        s6,
        left=7.45,
        top=5.28,
        width=5.28,
        height=1.55,
        lead="Consistent Null Across Both Lag Pipelines:",
        text="Both baseline zero-lag permutations (min q = 0.546) and uniform 10-min UTC selected-peak permutations (min q = 0.559) confirm no statistically significant coupling with XRS-B or SGPS protons.",
        accent=C_GREEN,
        bg=C_TINT_GREEN,
        font_size=12.0,
    )
    add_footer(s6, 6)
    set_notes(
        s6,
        "4:25–5:25 (Apor, 60s): Pairing GOES-16 and GOES-18 across 718 epochs reveals strong rate correlation—up to 0.999—alongside 43 to 55 percent geographic Jaccard overlap in the outlier masks, confirming that both imagers are tracking the same tropical Pacific cloud structures rather than independent focal-plane hits. To ensure time gaps didn't distort our lag correlations, we reindexed every series onto a strict 10-minute UTC grid with missing scans masked as NaN and repeated the full lag search inside every circular-shift permutation. Across all 80 series, the minimum FDR q-value is 0.559—confirming no significant lag association.",
    )

    # -------------------------------------------------------------------------
    # SLIDE 7: Scientific Guardrails & Constraints (5:25 - 6:15 | Apor)
    # -------------------------------------------------------------------------
    s7 = prs.slides.add_slide(blank)
    add_header(
        s7,
        "Methodological Rigor & Observational Boundaries",
        "Statistical Guardrails vs. Remaining Level-1b Physical Constraints",
        "Slide 7 · Apor (0:50)",
    )
    add_card(s7, 0.6, 1.32, 5.9, 5.45, "Active Observational & Statistical Controls", accent=C_GREEN)
    add_rich_bullets(
        s7,
        left=0.8,
        top=1.88,
        width=5.5,
        height=4.7,
        items=[
            (
                "Dark-Target & Native-Grid Isolation:",
                "Open-ocean ROI (>1,000 km from land), SZA > 90° nightside VNIR gate, and native 0.5 km / 2.0 km 3×3 MAD filtering prevent resampling dilution.",
            ),
            (
                "Dual-Control Experimental Design:",
                "Testing against both a quiet baseline and an X4.5 non-proton control flare separates X-ray bursts and diurnal cycles from SPE protons.",
            ),
            (
                "Gap-Aware & Autocorrelation-Safe Inference:",
                "Uniform 10-min UTC reindexing with full-search selected-peak permutations (gap_aware_stats.py) plus 60-min block-bootstrap CIs (compare_events.py).",
            ),
            (
                "Strict Multiplicity Control:",
                "Benjamini–Hochberg FDR adjustment across all 80 lag tests and 24 event-vs-control contrasts prevents false positives from serial correlation.",
            ),
        ],
        font_size=12.6,
        space_after=13,
        bullet_color=C_GREEN,
    )

    add_card(s7, 6.83, 1.32, 5.9, 5.45, "Remaining Level-1b Scope & Constraints", accent=C_ORANGE)
    add_rich_bullets(
        s7,
        left=7.03,
        top=1.88,
        width=5.5,
        height=4.7,
        items=[
            (
                "Ground-Segment DQF Filtering:",
                "Operational L1b processing flags and masks anomalous pixels prior to publication, potentially removing genuine single-pixel cosmic/proton strikes.",
            ),
            (
                "10-Minute Cadence Integration:",
                "Full-disk ABI scans average over sub-second focal-plane transients, diluting brief single-epoch particle hits.",
            ),
            (
                "No Ground-Truth Strike Labels:",
                "Without raw telemetry strike labels or coincident EUMETSAT MTG/MSG data (blocked by HTTP 403 license), missed-hit recall cannot be quantified.",
            ),
            (
                "Integral Proton Channel Provenance:",
                "Cached NOAA AvgIntProtonFlux is P11 >500 MeV (r = −0.0377 vs. reconstructed >10 MeV; range consistency check only).",
            ),
        ],
        font_size=12.6,
        space_after=13,
        bullet_color=C_ORANGE,
    )
    add_footer(s7, 7)
    set_notes(
        s7,
        "5:25–6:15 (Apor, 50s): To keep our conclusions airtight, we combined dark-target SZA gating, dual controls, gap-aware UTC grid permutations, and Benjamini-Hochberg FDR correction across all 104 hypothesis tests. At the same time, we explicitly bound what Level-1b data can show: 10-minute full-disk cadences average over sub-second transients, and operational ground-segment DQF processing may already filter out true single-pixel particle hits before L1b files are published.",
    )

    # -------------------------------------------------------------------------
    # SLIDE 8: Conclusions, Operational Concepts & Thank You (6:15 - 7:00 | Lucian)
    # -------------------------------------------------------------------------
    s8 = prs.slides.add_slide(blank)
    add_header(
        s8,
        "Conclusions, Operational Concepts & Future Direction",
        "Key Findings & Roadmap Toward Level-0 Focal-Plane Monitoring",
        "Slide 8 · Lucian (0:45)",
    )
    cards_s8 = [
        (
            "1. Core Scientific Conclusion",
            "Quality-checked nightside GOES-16/18 C02 shows zero storm-driven Type I outlier elevation across all 12 storm-vs-control contrasts (q = 0.9085), and gap-aware lag tests are null (min q = 0.559). Bidirectional C13 shifts reflect synoptic cloud cover, not particle hits.",
            C_BLUE,
        ),
        (
            "2. Proposed Operational Concepts",
            "Pending Level-0 strike calibration, the lightweight 3×3 MAD detector supports two agency concepts (NOAA/NESDIS & EUMETSAT): (a) a zero-hardware passive 'Secondary Dosimeter' on deep-night VNIR frames, and (b) an L1b/L2 transient pre-filter.",
            C_GREEN,
        ),
        (
            "3. Reproducible Code & Next Steps",
            "100% offline-reproducible repository verified by 68 automated tests and verify_publication.py. Future direction: inspect uncalibrated Level-0 detector frames prior to DQF masking and extend cross-validation to EUMETSAT MTG/MSG imagers.",
            C_PURPLE,
        ),
    ]
    for idx, (c_head, c_body, c_col) in enumerate(cards_s8):
        x = 0.6 + idx * 4.12
        add_card(s8, x, 1.32, 3.89, 3.85, c_head, accent=c_col)
        tb = s8.shapes.add_textbox(Inches(x + 0.18), Inches(1.86), Inches(3.53), Inches(3.15))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = 0
        p = tf.paragraphs[0]
        p.line_spacing = 1.24
        r = p.add_run()
        r.text = c_body
        r.font.name = FONT_MAIN
        r.font.size = Pt(12.6)
        r.font.color.rgb = C_TEXT

    add_callout(
        s8,
        left=0.6,
        top=5.38,
        width=12.133,
        height=1.35,
        lead="Thank You! · Questions & Discussion",
        text="Team Dr. Equator (Lucian Popescu, Claudiu Grigore, Apor-Tamás Szakács) · Full manuscript, 68-test suite, and offline reproduction commands available in our GitHub repository.",
        accent=C_BLUE,
        bg=C_TINT_BLUE,
        font_size=13.5,
    )
    add_footer(s8, 8)
    set_notes(
        s8,
        "6:15–7:00 (Lucian, 45s): In conclusion, rigorous event-vs-control intervals and gap-aware lag permutations show no statistically significant storm-driven elevation in quality-checked nightside GOES-16 or GOES-18 C02 outliers, while synchronized C13 offsets reflect synoptic cloud cover. Our 68-test open-source pipeline provides a benchmark for two operational concepts—a passive secondary dosimeter and an L1b/L2 transient pre-filter—with future work targeting uncalibrated Level-0 frames and EUMETSAT MTG/MSG imagers. Thank you, and we welcome your questions!",
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PATH))
    print(f"Wrote {len(prs.slides)}-slide presentation to {OUT_PATH}")


if __name__ == "__main__":
    build_deck()