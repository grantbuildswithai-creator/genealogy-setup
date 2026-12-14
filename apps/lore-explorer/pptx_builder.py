"""Generate widescreen (16:9) PowerPoint (.pptx) presentations in the Michael's Lore editorial theme.

Uses python-pptx + matplotlib (headless Agg backend) + Pillow so exported decks open cleanly
in Google Slides and Microsoft PowerPoint with real ancestor photos and high-DPI charts.
"""

from __future__ import annotations

import io
from typing import Any, Callable

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageOps
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

# Michael's Lore Editorial Palette
COLOR_PARCHMENT = RGBColor(0xFA, 0xF6, 0xEE)
COLOR_CREAM = RGBColor(0xF1, 0xE8, 0xD7)
COLOR_NAVY = RGBColor(0x1B, 0x2A, 0x4A)
COLOR_SLATE = RGBColor(0x3E, 0x4A, 0x5E)
COLOR_MUTED = RGBColor(0x6E, 0x76, 0x85)
COLOR_TERRACOTTA = RGBColor(0xB8, 0x5D, 0x3B)
COLOR_TEAL = RGBColor(0x2A, 0x6F, 0x7B)
COLOR_GOLD = RGBColor(0xD4, 0xB8, 0x86)
COLOR_WHITE = RGBColor(0xFF, 0xFF, 0xFF)

HEX_PARCHMENT = "#FAF6EE"
HEX_NAVY = "#1B2A4A"
HEX_TERRACOTTA = "#B85D3B"
HEX_TEAL = "#2A6F7B"
HEX_GOLD = "#C89D54"
HEX_SLATE = "#3E4A5E"
CHART_PALETTE = [HEX_TERRACOTTA, HEX_TEAL, HEX_NAVY, HEX_GOLD, "#7A5C88", "#5E8C61"]

FONT_HEADING = "Georgia"
FONT_BODY = "Calibri"


def _set_slide_background(slide: Any, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_accent_rule(slide: Any, left: float, top: float, width: float, color: RGBColor = COLOR_GOLD) -> None:
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(0.04))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()


def _add_footer(slide: Any, slide_num: int, total_slides: int, citation: str = "") -> None:
    box = slide.shapes.add_textbox(Inches(0.75), Inches(6.95), Inches(10.5), Inches(0.35))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = citation or "Michael's Lore · Grounded in Family Archive"
    p.font.name = FONT_BODY
    p.font.size = Pt(11)
    p.font.color.rgb = COLOR_MUTED

    num_box = slide.shapes.add_textbox(Inches(11.6), Inches(6.95), Inches(1.0), Inches(0.35))
    ntf = num_box.text_frame
    np = ntf.paragraphs[0]
    np.alignment = PP_ALIGN.RIGHT
    np.text = f"{slide_num} / {total_slides}"
    np.font.name = FONT_BODY
    np.font.size = Pt(11)
    np.font.color.rgb = COLOR_MUTED


def _add_header(slide: Any, heading: str, subheading: str = "") -> None:
    title_box = slide.shapes.add_textbox(Inches(0.75), Inches(0.45), Inches(11.8), Inches(0.7))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = heading
    p.font.name = FONT_HEADING
    p.font.size = Pt(30)
    p.font.bold = True
    p.font.color.rgb = COLOR_NAVY

    if subheading:
        sub_box = slide.shapes.add_textbox(Inches(0.75), Inches(1.12), Inches(11.8), Inches(0.4))
        stf = sub_box.text_frame
        stf.word_wrap = True
        sp = stf.paragraphs[0]
        sp.text = subheading
        sp.font.name = FONT_BODY
        sp.font.size = Pt(15)
        sp.font.color.rgb = COLOR_TERRACOTTA
        _add_accent_rule(slide, 0.75, 1.56, 11.8)
    else:
        _add_accent_rule(slide, 0.75, 1.24, 11.8)


def _add_bullets_block(
    slide: Any,
    bullets: list[str],
    left: float,
    top: float,
    width: float,
    height: float,
    font_size: int = 18,
) -> None:
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    for idx, text in enumerate(bullets[:8]):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.text = f"•  {str(text).strip()}"
        p.font.name = FONT_BODY
        p.font.size = Pt(font_size)
        p.font.color.rgb = COLOR_SLATE
        p.space_after = Pt(12)


def _fit_image_bytes(
    image_bytes: bytes,
    box_left: float,
    box_top: float,
    box_width: float,
    box_height: float,
) -> tuple[io.BytesIO, float, float, float, float]:
    """Normalize image via Pillow and compute centered aspect-ratio-preserving placement in inches."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        w_px, h_px = img.size
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

    img_ratio = w_px / max(h_px, 1)
    box_ratio = box_width / max(box_height, 0.01)
    if img_ratio > box_ratio:
        draw_w = box_width
        draw_h = box_width / img_ratio
    else:
        draw_h = box_height
        draw_w = box_height * img_ratio

    draw_left = box_left + (box_width - draw_w) / 2.0
    draw_top = box_top + (box_height - draw_h) / 2.0
    return buf, draw_left, draw_top, draw_w, draw_h


def render_chart_to_png(chart_spec: dict[str, Any]) -> bytes:
    """Render a structured chart specification to a crisp high-DPI PNG matching Michael's Lore."""
    chart_type = str(chart_spec.get("chart_type", "bar")).lower()
    labels = [str(x) for x in (chart_spec.get("labels") or [])]
    values = [float(v) for v in (chart_spec.get("values") or [])]
    title = str(chart_spec.get("title") or "")
    x_label = str(chart_spec.get("x_label") or "")
    y_label = str(chart_spec.get("y_label") or "")
    extra_series = chart_spec.get("extra_series") or []

    fig, ax = plt.subplots(figsize=(7.6, 4.4), dpi=200)
    fig.patch.set_facecolor(HEX_PARCHMENT)
    ax.set_facecolor(HEX_PARCHMENT)

    if not labels or not values:
        ax.text(0.5, 0.5, "No chart data available", ha="center", va="center", color=HEX_NAVY, fontsize=14)
        ax.axis("off")
    elif chart_type == "pie":
        wedges, texts, autotexts = ax.pie(
            values[:10],
            labels=labels[:10],
            autopct="%1.0f%%",
            colors=CHART_PALETTE,
            textprops={"color": HEX_NAVY, "fontsize": 9},
        )
        for t in autotexts:
            t.set_color("white")
            t.set_fontweight("bold")
    elif chart_type in ("hbar", "choropleth_world", "choropleth_us"):
        # Render geographic/horizontal distributions cleanly as sorted horizontal bars in PPTX
        pairs = list(zip(labels, values))[:15]
        pairs.reverse()
        y_labels = [p[0] for p in pairs]
        x_vals = [p[1] for p in pairs]
        bars = ax.barh(y_labels, x_vals, color=HEX_TEAL, edgecolor="none", height=0.65)
        ax.bar_label(bars, padding=4, color=HEX_NAVY, fontsize=9, fmt="%.0f")
        ax.set_xlabel(x_label or y_label, color=HEX_SLATE, fontsize=10)
    elif chart_type == "line":
        ax.plot(labels, values, marker="o", linewidth=2.4, color=HEX_TERRACOTTA, label=chart_spec.get("series_name") or "")
        for idx, ser in enumerate(extra_series):
            s_vals = [float(v) for v in (ser.get("values") or [])]
            if len(s_vals) == len(labels):
                ax.plot(
                    labels,
                    s_vals,
                    marker="o",
                    linewidth=2.2,
                    color=CHART_PALETTE[(idx + 1) % len(CHART_PALETTE)],
                    label=ser.get("name") or f"Series {idx + 2}",
                )
        if extra_series:
            ax.legend(frameon=False, fontsize=9)
        ax.tick_params(axis="x", rotation=25)
        ax.set_xlabel(x_label, color=HEX_SLATE, fontsize=10)
        ax.set_ylabel(y_label, color=HEX_SLATE, fontsize=10)
    elif chart_type == "scatter":
        ax.scatter(labels, values, s=70, color=HEX_TERRACOTTA, alpha=0.88)
        ax.tick_params(axis="x", rotation=25)
        ax.set_xlabel(x_label, color=HEX_SLATE, fontsize=10)
        ax.set_ylabel(y_label, color=HEX_SLATE, fontsize=10)
    else:
        # Default vertical bar chart
        bars = ax.bar(labels[:15], values[:15], color=HEX_TERRACOTTA, width=0.62)
        ax.bar_label(bars, padding=3, color=HEX_NAVY, fontsize=9, fmt="%.0f")
        if len(labels) > 6:
            ax.tick_params(axis="x", rotation=28)
        ax.set_xlabel(x_label, color=HEX_SLATE, fontsize=10)
        ax.set_ylabel(y_label, color=HEX_SLATE, fontsize=10)

    if title:
        ax.set_title(title, color=HEX_NAVY, fontsize=13, fontweight="bold", pad=12)

    if chart_type != "pie":
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#C5B9A5")
        ax.spines["bottom"].set_color("#C5B9A5")
        ax.tick_params(colors=HEX_SLATE, labelsize=9)
        ax.grid(axis="y" if chart_type not in ("hbar", "choropleth_world", "choropleth_us") else "x", alpha=0.25, color="#B0A490")

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, facecolor=HEX_PARCHMENT)
    plt.close(fig)
    return buf.getvalue()


def build_pptx_bytes(
    title: str,
    subtitle: str,
    slides: list[dict[str, Any]],
    *,
    media_fetcher: Callable[[str, str], bytes | None] | None = None,
    charts_by_id: dict[str, dict[str, Any]] | None = None,
) -> bytes:
    """Build a polished 16:9 .pptx deck from structured slide dicts and return raw bytes."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    charts_map = charts_by_id or {}

    # Always ensure slide 1 is a title slide if caller didn't start with one
    normalized_slides = list(slides)
    if not normalized_slides or str(normalized_slides[0].get("layout", "")).lower() != "title":
        normalized_slides.insert(
            0,
            {
                "layout": "title",
                "heading": title,
                "subheading": subtitle,
                "speaker_notes": f"Welcome to {title}.",
            },
        )

    total = len(normalized_slides)

    for idx, spec in enumerate(normalized_slides, start=1):
        slide = prs.slides.add_slide(blank_layout)
        layout = str(spec.get("layout", "bullets")).lower()
        heading = str(spec.get("heading") or title)
        subheading = str(spec.get("subheading") or "")
        bullets = [str(b) for b in (spec.get("bullets") or [])]
        citation = str(spec.get("citation") or "")
        speaker_notes = str(spec.get("speaker_notes") or "")

        if layout == "title":
            _set_slide_background(slide, COLOR_NAVY)
            # Warm top gold accent band
            bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.16))
            bar.fill.solid()
            bar.fill.fore_color.rgb = COLOR_TERRACOTTA
            bar.line.fill.background()

            tbox = slide.shapes.add_textbox(Inches(1.1), Inches(2.1), Inches(11.1), Inches(1.8))
            tf = tbox.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            p.text = heading
            p.font.name = FONT_HEADING
            p.font.size = Pt(44)
            p.font.bold = True
            p.font.color.rgb = COLOR_PARCHMENT

            _add_accent_rule(slide, 4.66, 4.05, 4.0, color=COLOR_GOLD)

            if subheading or subtitle:
                sbox = slide.shapes.add_textbox(Inches(1.5), Inches(4.35), Inches(10.3), Inches(1.1))
                stf = sbox.text_frame
                stf.word_wrap = True
                sp = stf.paragraphs[0]
                sp.alignment = PP_ALIGN.CENTER
                sp.text = subheading or subtitle
                sp.font.name = FONT_BODY
                sp.font.size = Pt(22)
                sp.font.color.rgb = COLOR_CREAM

            brand_box = slide.shapes.add_textbox(Inches(1.5), Inches(6.45), Inches(10.3), Inches(0.45))
            btf = brand_box.text_frame
            bp = btf.paragraphs[0]
            bp.alignment = PP_ALIGN.CENTER
            bp.text = "MICHAEL'S LORE · FAMILY ARCHIVE"
            bp.font.name = FONT_BODY
            bp.font.size = Pt(12)
            bp.font.color.rgb = COLOR_GOLD

        elif layout == "photo":
            _set_slide_background(slide, COLOR_PARCHMENT)
            _add_header(slide, heading, subheading)
            _add_bullets_block(slide, bullets, left=0.75, top=1.85, width=6.1, height=4.8, font_size=18)

            # Frame on right for real ancestor photo
            frame = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.2), Inches(1.8), Inches(5.35), Inches(4.55))
            frame.fill.solid()
            frame.fill.fore_color.rgb = COLOR_CREAM
            frame.line.color.rgb = COLOR_GOLD
            frame.line.width = Pt(1.25)

            media_ref = spec.get("media_ref") or {}
            img_bytes = None
            if media_fetcher and media_ref.get("tree_id") and media_ref.get("media_handle"):
                try:
                    img_bytes = media_fetcher(str(media_ref["tree_id"]), str(media_ref["media_handle"]))
                except Exception:
                    img_bytes = None

            if img_bytes:
                buf, dl, dt, dw, dh = _fit_image_bytes(img_bytes, 7.4, 1.98, 4.95, 3.85)
                slide.shapes.add_picture(buf, Inches(dl), Inches(dt), width=Inches(dw), height=Inches(dh))
            else:
                ph = slide.shapes.add_textbox(Inches(7.5), Inches(3.6), Inches(4.75), Inches(0.8))
                ptf = ph.text_frame
                pp = ptf.paragraphs[0]
                pp.alignment = PP_ALIGN.CENTER
                pp.text = "[Archival photo unavailable]"
                pp.font.name = FONT_BODY
                pp.font.size = Pt(14)
                pp.font.color.rgb = COLOR_MUTED

            caption = str(media_ref.get("caption") or "")
            if caption:
                cbox = slide.shapes.add_textbox(Inches(7.35), Inches(5.9), Inches(5.05), Inches(0.45))
                ctf = cbox.text_frame
                ctf.word_wrap = True
                cp = ctf.paragraphs[0]
                cp.alignment = PP_ALIGN.CENTER
                cp.text = caption
                cp.font.name = FONT_BODY
                cp.font.size = Pt(12)
                cp.font.italic = True
                cp.font.color.rgb = COLOR_SLATE

            _add_footer(slide, idx, total, citation)

        elif layout == "chart":
            _set_slide_background(slide, COLOR_PARCHMENT)
            _add_header(slide, heading, subheading)

            chart_id = spec.get("chart_id")
            chart_spec = spec.get("chart_spec") or (charts_map.get(str(chart_id)) if chart_id else None)
            if chart_spec:
                png_bytes = render_chart_to_png(chart_spec)
                if bullets:
                    buf, dl, dt, dw, dh = _fit_image_bytes(png_bytes, 0.75, 1.8, 7.6, 4.85)
                    slide.shapes.add_picture(buf, Inches(dl), Inches(dt), width=Inches(dw), height=Inches(dh))
                    _add_bullets_block(slide, bullets, left=8.6, top=1.9, width=4.0, height=4.7, font_size=16)
                else:
                    buf, dl, dt, dw, dh = _fit_image_bytes(png_bytes, 1.0, 1.8, 11.3, 4.9)
                    slide.shapes.add_picture(buf, Inches(dl), Inches(dt), width=Inches(dw), height=Inches(dh))
            else:
                _add_bullets_block(slide, bullets, left=0.75, top=1.85, width=11.8, height=4.8, font_size=19)

            _add_footer(slide, idx, total, citation)

        elif layout == "stats":
            _set_slide_background(slide, COLOR_PARCHMENT)
            _add_header(slide, heading, subheading)

            stats = list(spec.get("stats") or [])[:4]
            if stats:
                gap = 0.35
                total_w = 11.8
                card_w = (total_w - gap * (len(stats) - 1)) / len(stats)
                for s_idx, stat in enumerate(stats):
                    cx = 0.75 + s_idx * (card_w + gap)
                    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx), Inches(1.9), Inches(card_w), Inches(2.2))
                    card.fill.solid()
                    card.fill.fore_color.rgb = COLOR_CREAM
                    card.line.color.rgb = COLOR_GOLD
                    card.line.width = Pt(1.0)

                    tf = card.text_frame
                    tf.word_wrap = True
                    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                    vp = tf.paragraphs[0]
                    vp.alignment = PP_ALIGN.CENTER
                    vp.text = str(stat.get("value", ""))
                    vp.font.name = FONT_HEADING
                    vp.font.size = Pt(34)
                    vp.font.bold = True
                    vp.font.color.rgb = COLOR_TERRACOTTA

                    lp = tf.add_paragraph()
                    lp.alignment = PP_ALIGN.CENTER
                    lp.text = str(stat.get("label", ""))
                    lp.font.name = FONT_BODY
                    lp.font.size = Pt(14)
                    lp.font.color.rgb = COLOR_NAVY
                    lp.space_before = Pt(6)

            if bullets:
                _add_bullets_block(slide, bullets, left=0.75, top=4.4, width=11.8, height=2.3, font_size=17)

            _add_footer(slide, idx, total, citation)

        else:
            # Default: bullets / narrative slide
            _set_slide_background(slide, COLOR_PARCHMENT)
            _add_header(slide, heading, subheading)
            _add_bullets_block(slide, bullets, left=0.85, top=1.85, width=11.6, height=4.85, font_size=20)
            _add_footer(slide, idx, total, citation)

        if speaker_notes:
            notes_slide = slide.notes_slide
            notes_slide.notes_text_frame.text = speaker_notes

    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()
