"""
Self-contained pure-Python PDF 1.4 generator for DIB Assurance Hub.
Produces an enterprise multi-page A4 report with:
  - Formal Title Page (Dark Navy / Warm Ivory / Champagne palette)
  - Executive Assurance Posture & Data Validation Flags
  - Vector Bar Charts (Control Testing Posture, NIST CSF 2.0, Risk Distribution)
  - Structured Tables (Policies, Controls, Risks, Findings, Incidents, Audit Summary)
Zero external library dependencies so PDF export works reliably in any runtime.
"""

from __future__ import annotations

import zlib
from typing import Any

PAGE_W = 595.28  # A4 width in pt
PAGE_H = 841.89  # A4 height in pt
MARGIN_L = 42.0
MARGIN_R = 42.0
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R  # 511.28 pt
MARGIN_B = 46.0

# Palette in 0..1 RGB
NAVY = (15 / 255, 29 / 255, 50 / 255)         # #0F1D32
NAVY_SOFT = (24 / 255, 44 / 255, 75 / 255)   # #182C4B
IVORY = (250 / 255, 248 / 255, 244 / 255)    # #FAF8F4
STONE = (230 / 255, 226 / 255, 216 / 255)    # #E6E2D8
CHAMPAGNE = (198 / 255, 173 / 255, 120 / 255)# #C6AD78
GOLD_DARK = (138 / 255, 109 / 255, 51 / 255) # #8A6D33
INK = (28 / 255, 32 / 255, 38 / 255)         # #1C2026
MUTED = (95 / 255, 104 / 255, 118 / 255)     # #5F6876
WHITE = (1.0, 1.0, 1.0)
CRIMSON = (140 / 255, 35 / 255, 35 / 255)    # #8C2323
AMBER = (168 / 255, 109 / 255, 26 / 255)     # #A86D1A
EMERALD = (31 / 255, 110 / 255, 74 / 255)    # #1F6E4A
ROSE_BG = (253 / 255, 243 / 255, 243 / 255)
AMBER_BG = (251 / 255, 246 / 255, 236 / 255)


def _pdf_escape(text: Any) -> str:
    s = str(text if text is not None else "")
    # Normalize unicode characters outside WinAnsi basic range so PDF Type1 Helvetica stays crisp
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00b7": "-",
        "\u2192": "->",
        "\u00d7": "x",
        "\u2265": ">=",
        "\u2264": "<=",
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    s = s.encode("latin-1", "replace").decode("latin-1")
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_text(text: Any, max_chars: int) -> list[str]:
    raw = str(text if text is not None else "").strip()
    if not raw:
        return ["—"]
    out: list[str] = []
    for para in raw.splitlines():
        words = para.split()
        if not words:
            out.append("")
            continue
        cur = words[0]
        for w in words[1:]:
            if len(cur) + 1 + len(w) <= max_chars:
                cur = f"{cur} {w}"
            else:
                out.append(cur)
                cur = w
        out.append(cur)
    return out or ["—"]


class _PageCanvas:
    def __init__(self) -> None:
        self.ops: list[str] = []

    def rect(self, x: float, y: float, w: float, h: float, fill: tuple[float, float, float] | None = None, stroke: tuple[float, float, float] | None = None, line_w: float = 0.6) -> None:
        parts = []
        if fill is not None:
            parts.append(f"{fill[0]:.3f} {fill[1]:.3f} {fill[2]:.3f} rg")
        if stroke is not None:
            parts.append(f"{line_w:.2f} w {stroke[0]:.3f} {stroke[1]:.3f} {stroke[2]:.3f} RG")
        op = "B" if (fill is not None and stroke is not None) else ("f" if fill is not None else "S")
        parts.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {op}")
        self.ops.append(" ".join(parts))

    def line(self, x1: float, y1: float, x2: float, y2: float, stroke: tuple[float, float, float] = STONE, line_w: float = 0.6) -> None:
        self.ops.append(
            f"{line_w:.2f} w {stroke[0]:.3f} {stroke[1]:.3f} {stroke[2]:.3f} RG {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S"
        )

    def text(self, x: float, y: float, s: Any, size: float = 9.0, font: str = "F1", color: tuple[float, float, float] = INK) -> None:
        esc = _pdf_escape(s)
        self.ops.append(
            f"BT /{font} {size:.1f} Tf {color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg 1 0 0 1 {x:.2f} {y:.2f} Tm ({esc}) Tj ET"
        )

    def text_right(self, right_x: float, y: float, s: Any, size: float = 9.0, font: str = "F1", color: tuple[float, float, float] = INK) -> None:
        txt = _pdf_escape(s)
        approx_w = len(txt) * size * 0.49
        self.text(max(MARGIN_L, right_x - approx_w), y, s, size=size, font=font, color=color)

    def stream_bytes(self) -> bytes:
        return "\n".join(self.ops).encode("latin-1", "replace")


class _PdfReportBuilder:
    def __init__(self, generated_at: str, generated_by: str) -> None:
        self.generated_at = generated_at
        self.generated_by = generated_by
        self.pages: list[_PageCanvas] = []
        self.cur = _PageCanvas()
        self.y = PAGE_H - 52.0

    def new_page(self, with_header: bool = True) -> None:
        self.pages.append(self.cur)
        self.cur = _PageCanvas()
        self.y = PAGE_H - 48.0
        if with_header:
            self.cur.rect(0, PAGE_H - 30, PAGE_W, 30, fill=NAVY)
            self.cur.rect(0, PAGE_H - 32, PAGE_W, 2, fill=CHAMPAGNE)
            self.cur.text(MARGIN_L, PAGE_H - 20, "DIB ASSURANCE HUB  |  ENTERPRISE INFORMATION ASSURANCE REPORT", size=8.0, font="F2", color=WHITE)
            self.cur.text_right(PAGE_W - MARGIN_R, PAGE_H - 20, "DIB Money Transfers (CYBR201)", size=7.5, font="F1", color=CHAMPAGNE)
            self.y = PAGE_H - 56.0

    def ensure_space(self, needed_h: float) -> None:
        if self.y - needed_h < MARGIN_B:
            self.new_page(with_header=True)

    def section_heading(self, title: str, subtitle: str = "") -> None:
        self.ensure_space(42.0)
        self.cur.text(MARGIN_L, self.y, title, size=12.5, font="F2", color=NAVY)
        self.y -= 5.0
        self.cur.line(MARGIN_L, self.y, MARGIN_L + 110, self.y, stroke=CHAMPAGNE, line_w=1.6)
        self.cur.line(MARGIN_L + 110, self.y, PAGE_W - MARGIN_R, self.y, stroke=STONE, line_w=0.6)
        self.y -= 13.0
        if subtitle:
            self.cur.text(MARGIN_L, self.y, subtitle, size=8.0, font="F1", color=MUTED)
            self.y -= 12.0

    def paragraph(self, text: str, size: float = 8.5, color: tuple[float, float, float] = INK, max_chars: int = 100) -> None:
        lines = _wrap_text(text, max_chars)
        for ln in lines:
            self.ensure_space(13.0)
            self.cur.text(MARGIN_L, self.y, ln, size=size, font="F1", color=color)
            self.y -= (size + 3.5)
        self.y -= 2.0

    def callout(self, title: str, bullets: list[str], bg: tuple[float, float, float] = IVORY, border: tuple[float, float, float] = CHAMPAGNE, title_color: tuple[float, float, float] = NAVY) -> None:
        wrapped_bullets: list[list[str]] = [_wrap_text(f"* {b}", 92) for b in bullets]
        total_lines = sum(len(wb) for wb in wrapped_bullets)
        box_h = 24.0 + total_lines * 11.5 + 8.0
        self.ensure_space(box_h + 6.0)
        top_y = self.y
        self.cur.rect(MARGIN_L, top_y - box_h, CONTENT_W, box_h, fill=bg, stroke=STONE, line_w=0.7)
        self.cur.rect(MARGIN_L, top_y - box_h, 3.0, box_h, fill=border)
        cy = top_y - 16.0
        self.cur.text(MARGIN_L + 10.0, cy, title, size=9.0, font="F2", color=title_color)
        cy -= 13.0
        for wb in wrapped_bullets:
            for line in wb:
                self.cur.text(MARGIN_L + 10.0, cy, line, size=8.0, font="F1", color=INK)
                cy -= 11.5
        self.y = top_y - box_h - 10.0

    def draw_table(self, headers: list[str], rows: list[list[Any]], widths: list[float], empty_msg: str = "No records recorded.") -> None:
        if not rows:
            self.paragraph(empty_msg, size=8.5, color=MUTED)
            return

        def _header_bar() -> None:
            self.cur.rect(MARGIN_L, self.y - 18.0, CONTENT_W, 18.0, fill=NAVY)
            cx = MARGIN_L + 5.0
            for idx, h in enumerate(headers):
                self.cur.text(cx, self.y - 12.5, h[: max(3, int(widths[idx] / 4.8))], size=7.5, font="F2", color=WHITE)
                cx += widths[idx]
            self.y -= 18.0

        self.ensure_space(40.0)
        _header_bar()

        for r_idx, row in enumerate(rows):
            wrapped_cols: list[list[str]] = []
            max_lines = 1
            for c_idx, val in enumerate(row):
                max_ch = max(6, int((widths[c_idx] - 8) / 4.4))
                lines = _wrap_text(val, max_ch)[:3]
                wrapped_cols.append(lines)
                max_lines = max(max_lines, len(lines))
            row_h = max(16.0, max_lines * 10.0 + 6.0)
            if self.y - row_h < MARGIN_B:
                self.new_page(with_header=True)
                _header_bar()

            bg = WHITE if r_idx % 2 == 0 else IVORY
            self.cur.rect(MARGIN_L, self.y - row_h, CONTENT_W, row_h, fill=bg, stroke=STONE, line_w=0.4)
            cx = MARGIN_L + 5.0
            for c_idx, lines in enumerate(wrapped_cols):
                ly = self.y - 11.0
                for ln in lines:
                    self.cur.text(cx, ly, ln, size=7.5, font="F1", color=INK)
                    ly -= 10.0
                cx += widths[c_idx]
            self.y -= row_h

        self.y -= 10.0

    def draw_bar_chart_pair(
        self,
        left_title: str,
        left_items: list[tuple[str, int, tuple[float, float, float]]],
        right_title: str,
        right_items: list[tuple[str, int, tuple[float, float, float]]],
    ) -> None:
        max_rows = max(len(left_items), len(right_items), 1)
        box_h = 34.0 + max_rows * 20.0 + 10.0
        self.ensure_space(box_h + 8.0)

        col_w = (CONTENT_W - 14.0) / 2.0
        top_y = self.y

        for box_idx, (title, items, start_x) in enumerate([
            (left_title, left_items, MARGIN_L),
            (right_title, right_items, MARGIN_L + col_w + 14.0),
        ]):
            self.cur.rect(start_x, top_y - box_h, col_w, box_h, fill=WHITE, stroke=STONE, line_w=0.7)
            self.cur.rect(start_x, top_y - 22.0, col_w, 22.0, fill=IVORY, stroke=STONE, line_w=0.5)
            self.cur.text(start_x + 8.0, top_y - 14.5, title, size=8.5, font="F2", color=NAVY)
            max_val = max([v for _, v, _ in items] + [1])
            bar_max_w = col_w - 115.0
            ry = top_y - 38.0
            if not items:
                self.cur.text(start_x + 10.0, ry, "No records recorded.", size=8.0, font="F1", color=MUTED)
            else:
                for lbl, val, color in items:
                    self.cur.text(start_x + 8.0, ry + 2.0, str(lbl)[:18], size=7.5, font="F1", color=INK)
                    bar_x = start_x + 86.0
                    self.cur.rect(bar_x, ry, bar_max_w, 8.5, fill=IVORY, stroke=STONE, line_w=0.3)
                    fill_w = max(2.0 if val > 0 else 0.0, (val / max_val) * bar_max_w)
                    if fill_w > 0:
                        self.cur.rect(bar_x, ry, fill_w, 8.5, fill=color)
                    self.cur.text(bar_x + bar_max_w + 6.0, ry + 1.5, str(val), size=7.5, font="F2", color=NAVY)
                    ry -= 20.0

        self.y = top_y - box_h - 12.0

    def finalize(self) -> bytes:
        self.pages.append(self.cur)
        total_pages = len(self.pages)

        # Stamp clean footers on every page (skip page 1 banner redundancy, still number Page 1 of N)
        for idx, page in enumerate(self.pages, start=1):
            page.line(MARGIN_L, 30.0, PAGE_W - MARGIN_R, 30.0, stroke=STONE, line_w=0.5)
            page.text(MARGIN_L, 19.0, f"DIB Assurance Hub  |  Generated {self.generated_at} by {self.generated_by}", size=7.0, font="F1", color=MUTED)
            page.text_right(PAGE_W - MARGIN_R, 19.0, f"Page {idx} of {total_pages}", size=7.0, font="F2", color=NAVY)

        # Assemble valid PDF 1.4 object table
        objects: list[bytes] = []

        def add_obj(body: bytes) -> int:
            objects.append(body)
            return len(objects)

        font1_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        font2_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        pages_id = add_obj(b"")  # placeholder

        page_ids: list[int] = []
        for page in self.pages:
            raw = page.stream_bytes()
            compressed = zlib.compress(raw)
            content_id = add_obj(
                f"<< /Length {len(compressed)} /Filter /FlateDecode >>\nstream\n".encode("ascii")
                + compressed
                + b"\nendstream"
            )
            p_id = add_obj(
                f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {PAGE_W:.2f} {PAGE_H:.2f}] "
                f"/Resources << /Font << /F1 {font1_id} 0 R /F2 {font2_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>".encode("ascii")
            )
            page_ids.append(p_id)

        kids = " ".join(f"{pid} 0 R" for pid in page_ids)
        objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")
        catalog_id = add_obj(f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii"))

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = [0]
        for idx, obj_body in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode("ascii"))
            out.extend(obj_body)
            out.extend(b"\nendobj\n")

        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        out.extend(
            f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
        )
        return bytes(out)


def build_assurance_pdf_bytes(payload: dict[str, Any]) -> bytes:
    """Render complete multi-page executive PDF report from `build_assurance_report_payload`."""
    gen_at = str(payload.get("generated_at") or "")
    gen_by = str(payload.get("generated_by") or "system")
    summary = payload.get("summary") or {}
    val_flags = payload.get("validation_flags") or []
    ctrl_testing = payload.get("control_testing") or {}

    def _records(key: str) -> list[dict[str, Any]]:
        val = payload.get(key)
        if val is None:
            return []
        if hasattr(val, "to_dict"):
            return val.to_dict("records")
        return list(val)

    orgs = _records("organizations")
    depts = _records("departments")
    assets = _records("assets")
    policies = _records("policies")
    controls = _records("controls")
    evidence = _records("evidence")
    assessments = _records("assessments")
    risks = _records("risks")
    findings = _records("findings")
    incidents = _records("incidents")
    remediation = _records("remediation")
    retests = _records("retests")
    audit_summary = _records("audit_summary")

    pdf = _PdfReportBuilder(generated_at=gen_at, generated_by=gen_by)

    # ---------------------------------------------------------------
    # PAGE 1: FORMAL TITLE PAGE
    # ---------------------------------------------------------------
    c = pdf.cur
    c.rect(0, 0, PAGE_W, PAGE_H, fill=IVORY)
    c.rect(0, PAGE_H - 250, PAGE_W, 250, fill=NAVY)
    c.rect(0, PAGE_H - 254, PAGE_W, 4, fill=CHAMPAGNE)

    c.text(MARGIN_L, PAGE_H - 72, "DUBAI ISLAMIC BANK (DIB)  |  CYBR201 CAPSTONE SIMULATION", size=9.5, font="F2", color=CHAMPAGNE)
    c.text(MARGIN_L, PAGE_H - 115, "DIB ASSURANCE HUB", size=24.0, font="F2", color=WHITE)
    c.text(MARGIN_L, PAGE_H - 144, "Organizational Information Assurance & Governance Report", size=14.0, font="F1", color=STONE)
    c.line(MARGIN_L, PAGE_H - 168, MARGIN_L + 180, PAGE_H - 168, stroke=CHAMPAGNE, line_w=1.8)
    c.text(MARGIN_L, PAGE_H - 190, "Scope: DIB Money Transfers Service -- Governance, Risk, Controls, Evidence & Remediation", size=9.5, font="F1", color=WHITE)
    c.text(MARGIN_L, PAGE_H - 208, f"Generated: {gen_at}   |   Prepared By: {gen_by}", size=9.0, font="F1", color=CHAMPAGNE)

    # Executive Cover Posture Card
    card_top = PAGE_H - 295
    card_h = 205.0
    c.rect(MARGIN_L, card_top - card_h, CONTENT_W, card_h, fill=WHITE, stroke=STONE, line_w=0.8)
    c.rect(MARGIN_L, card_top - 30, CONTENT_W, 30, fill=NAVY_SOFT)
    c.text(MARGIN_L + 14, card_top - 19, "EXECUTIVE POSTURE SNAPSHOT (LIVE SQLITE RECORD TOTALS)", size=9.0, font="F2", color=WHITE)

    tested_n = int(ctrl_testing.get("tested_controls", 0))
    untested_n = int(ctrl_testing.get("untested_controls", max(0, len(controls) - tested_n)))
    passed_ctrl_n = int(ctrl_testing.get("passed_controls", 0))
    failed_ctrl_n = int(ctrl_testing.get("failed_controls", 0))
    coverage_pct = ctrl_testing.get("coverage_pct", 0.0)
    pass_rate = ctrl_testing.get("control_pass_rate", 0.0)
    open_only_risks = int(summary.get("open_only_risks", 0))
    mitigating_risks = int(summary.get("mitigating_risks", 0))
    open_risks = int(summary.get("open_risks", open_only_risks + mitigating_risks))
    accepted_risks = int(summary.get("accepted_risks", 0))
    open_findings = int(summary.get("open_findings", 0))
    in_rem_findings = int(summary.get("in_remediation_findings", 0))
    closed_findings = int(summary.get("closed_findings", 0))
    active_incidents = int(summary.get("open_incidents", 0))
    overdue_reviews = int(summary.get("overdue_reviews", 0))
    overdue_ca = int(summary.get("overdue_corrective_actions", 0))
    ack_rate = summary.get("ack_rate", 0.0)
    active_users_n = int(summary.get("active_users_count", 0))

    hist_pass_n = sum(1 for a in assessments if str(a.get("result", "")).upper() == "PASS")
    hist_fail_n = sum(1 for a in assessments if str(a.get("result", "")).upper() == "FAIL")

    cover_stats = [
        ("Org / Depts / Assets", f"{len(orgs)} / {len(depts)} / {len(assets)}", "Mandatory Ack Scope", f"{ack_rate}% ({active_users_n} active users)"),
        ("Governance Policies", f"{len(policies)} ({sum(1 for p in policies if p.get('status') == 'Published')} Pub)", "Security Controls", f"{len(controls)} ({tested_n} Tested / {untested_n} Untested)"),
        ("Latest Control Pass Rate", f"{pass_rate}% ({passed_ctrl_n}/{tested_n} tested)", "Historical Assessments", f"{len(assessments)} ({hist_pass_n} PASS / {hist_fail_n} FAIL)"),
        ("Enterprise Risks", f"{len(risks)} ({open_only_risks} Open / {mitigating_risks} Mit / {accepted_risks} Acc)", "Evidence Artifacts", f"{len(evidence)} (SHA-256 Hashed)"),
        ("Findings / Incidents", f"{len(findings)} ({open_findings} Open,{in_rem_findings} Rem) / {len(incidents)} ({active_incidents} Act)", "Overdue / Validation", f"{overdue_reviews} Overdue ({overdue_ca} CA) / {len(val_flags)} Flags"),
    ]
    sy = card_top - 56
    for l1, v1, l2, v2 in cover_stats:
        c.text(MARGIN_L + 14, sy, l1, size=8.3, font="F1", color=MUTED)
        c.text(MARGIN_L + 132, sy, v1, size=8.6, font="F2", color=NAVY)
        c.text(MARGIN_L + 278, sy, l2, size=8.3, font="F1", color=MUTED)
        c.text(MARGIN_L + 382, sy, v2, size=8.6, font="F2", color=NAVY)
        c.line(MARGIN_L + 14, sy - 8, MARGIN_L + CONTENT_W - 14, sy - 8, stroke=STONE, line_w=0.4)
        sy -= 29

    # Governance & Compliance Methodology Note on Cover
    note_top = card_top - card_h - 28
    note_h = 126.0
    c.rect(MARGIN_L, note_top - note_h, CONTENT_W, note_h, fill=WHITE, stroke=STONE, line_w=0.8)
    c.rect(MARGIN_L, note_top - note_h, 4, note_h, fill=CHAMPAGNE)
    c.text(MARGIN_L + 14, note_top - 20, "ASSURANCE METHODOLOGY & ACADEMIC SIMULATION NOTICE", size=9.0, font="F2", color=NAVY)
    methodology_lines = [
        "1. Latest Control Verification vs. History: Pass rate uses latest result per unique control; historical FAIL runs remain preserved.",
        "2. Governance vs. Technical Testing: Published, Approved, or Under Review reflects document lifecycle, not proof of passing tests.",
        "3. Partial Assessment & Risk Rules: Passing a control test never auto-closes open findings (FND-002/FND-003) or mitigating risks.",
        "4. Evidence Integrity: Evidence artifacts are SHA-256 hashed at upload; integrity re-verification is not claimed without re-check.",
        "5. Academic Case Study: Simulated CYBR201 banking assurance workspace (DIB Money Transfers Service); no live banking data.",
    ]
    my = note_top - 38
    for ml in methodology_lines:
        for wln in _wrap_text(ml, 94):
            c.text(MARGIN_L + 14, my, wln, size=7.8, font="F1", color=INK)
            my -= 11.2

    c.text(MARGIN_L, 62, "Prepared for CYBR201 Information Assurance Final Submission  |  Simulated Enterprise Banking Environment", size=8.0, font="F1", color=MUTED)

    # ---------------------------------------------------------------
    # PAGE 2: EXECUTIVE SUMMARY, VALIDATION FLAGS & VISUAL CHARTS
    # ---------------------------------------------------------------
    pdf.new_page(with_header=True)
    pdf.section_heading("1. Executive Summary & Assurance Metrics", "Calculated dynamically from live SQLite records")

    pdf.draw_table(
        ["Assurance Metric", "Current Value", "Assurance Metric", "Current Value"],
        [
            ["Org / Depts / Assets", f"{len(orgs)} / {len(depts)} / {len(assets)}", "Evidence Records (SHA-256 Hashed)", len(evidence)],
            ["Policies (Pub/Rev/Draft)", f"{len(policies)} ({sum(1 for p in policies if p.get('status') == 'Published')}/{sum(1 for p in policies if p.get('status') == 'Under Review')}/{sum(1 for p in policies if p.get('status') == 'Draft')})", "Controls (Total / Published)", f"{len(controls)} / {sum(1 for ct in controls if ct.get('status') == 'Published')}"],
            ["Latest Control Status", f"{tested_n} Tested ({passed_ctrl_n} PASS / {failed_ctrl_n} FAIL), {untested_n} Untested", "Testing Coverage", f"{coverage_pct}% ({tested_n}/{len(controls)})"],
            ["Latest Tested Pass Rate", f"{pass_rate}% (unique tested controls)", "Historical Assessment Ledger", f"{len(assessments)} runs ({hist_pass_n} PASS / {hist_fail_n} FAIL)"],
            ["Enterprise Risks (5)", f"{open_only_risks} Open, {mitigating_risks} Mitigating, {accepted_risks} Accepted", "Findings (4 Total)", f"{open_findings} Open, {in_rem_findings} In Rem, {closed_findings} Closed"],
            ["Incidents (Total / Active)", f"{len(incidents)} / {active_incidents} Active", "Overdue / Validation Flags", f"{overdue_reviews} Overdue ({overdue_ca} CA) / {len(val_flags)} Flags"],
        ],
        [145.0, 110.0, 145.0, 111.28],
    )

    if val_flags:
        flag_bullets = [
            f"[{f.get('severity', 'Warning')}] {f.get('code')}: {f.get('message')}"
            for f in val_flags
        ]
        pdf.callout(
            f"DATA VALIDATION & INTEGRITY WARNINGS ({len(val_flags)})",
            flag_bullets,
            bg=AMBER_BG,
            border=AMBER,
            title_color=CRIMSON,
        )

    pdf.section_heading("2. Analytical Posture Charts", "Control coverage by NIST CSF 2.0, verification status, and risk severity")

    nist_counts: dict[str, int] = {}
    for ct in controls:
        fn = str(ct.get("nist_function") or "PROTECT").upper()
        nist_counts[fn] = nist_counts.get(fn, 0) + 1
    nist_items = [(k, v, NAVY) for k, v in sorted(nist_counts.items(), key=lambda x: -x[1])]

    testing_items = [
        ("Tested PASS", passed_ctrl_n, EMERALD),
        ("Tested FAIL", failed_ctrl_n, CRIMSON),
        ("Untested", untested_n, CHAMPAGNE),
    ]
    pdf.draw_bar_chart_pair("Controls by NIST CSF 2.0 Function", nist_items, "Control Testing Posture (11 Controls)", testing_items)

    risk_sev: dict[str, int] = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    for r in risks:
        lvl = str(r.get("risk_level") or "Medium")
        risk_sev[lvl] = risk_sev.get(lvl, 0) + 1
    risk_items = [
        ("Critical", risk_sev.get("Critical", 0), CRIMSON),
        ("High", risk_sev.get("High", 0), AMBER),
        ("Medium", risk_sev.get("Medium", 0), NAVY_SOFT),
        ("Low", risk_sev.get("Low", 0), EMERALD),
    ]
    risk_stat_counts: dict[str, int] = {}
    for r in risks:
        st = str(r.get("status") or "Open")
        risk_stat_counts[st] = risk_stat_counts.get(st, 0) + 1
    stat_colors = {"Open": CRIMSON, "Mitigating": AMBER, "Accepted": CHAMPAGNE, "Closed": EMERALD}
    risk_status_items = [(k, v, stat_colors.get(k, NAVY)) for k, v in risk_stat_counts.items()]
    pdf.draw_bar_chart_pair("Enterprise Risks by Severity", risk_items, "Enterprise Risks by Status", risk_status_items)

    # ---------------------------------------------------------------
    # PAGE 3+: STRUCTURED TABLES
    # ---------------------------------------------------------------
    pdf.section_heading("3. Governance Policies & Security Controls")
    pdf.draw_table(
        ["Code", "Policy Title", "Status", "Effective", "Next Review", "Owner"],
        [
            [p.get("policy_code") or f"POL-{p['id']}", p.get("title"), p.get("status"), p.get("effective_date") or "—", p.get("next_review_date") or "—", p.get("policy_owner") or "—"]
            for p in policies
        ],
        [52.0, 185.0, 68.0, 65.0, 68.0, 73.28],
    )

    latest_map = ctrl_testing.get("latest_by_control_id") or {}
    pdf.draw_table(
        ["Code", "Control Title & Linked Evidence", "NIST", "Gov Status", "Latest Test", "Next Test"],
        [
            [
                ct.get("control_code"),
                f"{ct.get('title')} | Ev: {ct.get('linked_evidence') or 'None'}"
                + (f" | Open Exc: {ct.get('open_exceptions')}" if ct.get("open_exceptions") else ""),
                ct.get("nist_function"),
                ct.get("status"),
                (
                    f"{(latest_map.get(ct['id'], {}) or {}).get('result') or ct.get('latest_assessment_result')}"
                    f" ({str(ct.get('latest_assessment_date') or (latest_map.get(ct['id'], {}) or {}).get('assessment_date') or '')[:10]})"
                    if ((latest_map.get(ct['id'], {}) or {}).get("result") or ct.get("latest_assessment_result"))
                    else "UNTESTED"
                ),
                ct.get("next_testing_date") or "—",
            ]
            for ct in controls
        ],
        [52.0, 198.0, 50.0, 66.0, 82.0, 63.28],
    )

    pdf.section_heading("4. Enterprise Risk Register & Audit Findings")
    pdf.draw_table(
        ["Code", "Risk Title", "Score", "Level", "Treatment", "Status"],
        [
            [r.get("risk_code"), r.get("title"), f"{r.get('risk_score')}/25", r.get("risk_level"), r.get("treatment_strategy") or "—", r.get("status")]
            for r in risks
        ],
        [52.0, 210.0, 46.0, 58.0, 70.0, 75.28],
    )

    pdf.draw_table(
        ["Code", "Finding Title", "Control / Test", "Score", "Due Date", "Status"],
        [
            [
                f.get("finding_code") or f"FND-{f['id']}",
                f.get("title"),
                f"{f.get('control_code') or '—'} ({f.get('latest_control_result') or 'UNTESTED'})",
                f"{f.get('risk_score')}/25",
                f.get("due_date") or "—",
                f.get("status"),
            ]
            for f in findings
        ],
        [48.0, 178.0, 84.0, 46.0, 68.0, 87.28],
    )

    pdf.section_heading("5. Incidents, Remediation & Audit Activity")
    pdf.draw_table(
        ["Code", "Incident Title", "Severity", "Asset", "Detected", "Status"],
        [
            [i.get("incident_code"), i.get("title"), i.get("severity"), i.get("affected_asset") or "—", i.get("detection_date") or "—", i.get("status")]
            for i in incidents
        ],
        [68.0, 165.0, 56.0, 92.0, 65.0, 65.28],
    )

    pdf.draw_table(
        ["Action Plan", "Assignee", "Due Date", "Action Status", "Finding Status"],
        [
            [rem.get("action_description"), rem.get("assigned_to") or "—", rem.get("due_date") or "—", rem.get("action_status"), rem.get("finding_status")]
            for rem in remediation
        ],
        [205.0, 78.0, 68.0, 80.0, 80.28],
    )

    pdf.draw_table(
        ["Audit Event Type", "Outcome", "Recorded Events"],
        [[a.get("action"), a.get("status"), a.get("event_count")] for a in audit_summary[:18]],
        [240.0, 130.0, 141.28],
    )

    return pdf.finalize()
