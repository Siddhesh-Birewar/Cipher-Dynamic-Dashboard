"""M21 A4 PDF renderer using fpdf2 + uharfbuzz with SIL OFL Latin + Devanagari fonts."""

from __future__ import annotations

from pathlib import Path

from fpdf import FPDF
from fpdf.fonts import FontFace

from app.schemas.analytics_reports import CaseReportPreviewResponse

_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


def _sanitize_meta(value: str) -> str:
    return " ".join(value.replace("\r", " ").replace("\n", " ").split())[:120]


class _CipherReportPdf(FPDF):
    """Institutional A4 PDF document with dynamic CIPHER header & scrubbed footer."""

    def __init__(self, *, case_reference: str, profile_label: str, report_title: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self._case_reference = case_reference
        self._profile_label = profile_label
        self._report_title = report_title
        self.set_margins(left=15, top=24, right=15)
        self.set_auto_page_break(auto=True, margin=18)
        self.alias_nb_pages()

        self.add_font("NotoSans", "", str(_FONTS_DIR / "NotoSans-Regular.ttf"))
        self.add_font("NotoSans", "B", str(_FONTS_DIR / "NotoSans-Bold.ttf"))
        self.add_font("NotoDeva", "", str(_FONTS_DIR / "NotoSansDevanagari-Regular.ttf"))
        self.add_font("NotoDeva", "B", str(_FONTS_DIR / "NotoSansDevanagari-Bold.ttf"))
        self.set_text_shaping(use_shaping_engine=True)
        self.set_fallback_fonts(["NotoDeva"])

    def header(self) -> None:
        # Institutional navy slate top band matching DESIGN.md
        self.set_fill_color(15, 23, 42)  # #0F172A
        self.rect(0, 0, self.w, 16, style="F")

        self.set_xy(15, 4)
        self.set_font("NotoSans", "B", 11)
        self.set_text_color(255, 255, 255)
        self.cell(65, 5, "CIPHER | Case Analytics & Reporting")

        self.set_font("NotoSans", "", 8.5)
        self.set_text_color(226, 232, 240)
        right_label = f"Case {self._case_reference}  |  Profile: {self._profile_label}"
        self.set_xy(85, 4)
        self.cell(self.w - 100, 5, right_label, align="R")

        self.set_y(20)
        self.set_text_color(15, 23, 42)

    def footer(self) -> None:
        self.set_y(-13)
        self.set_draw_color(203, 213, 225)
        self.line(15, self.get_y() - 1.5, self.w - 15, self.get_y() - 1.5)
        self.set_font("NotoSans", "", 7.5)
        self.set_text_color(100, 116, 139)
        self.cell(85, 5, f"CIPHER Platform — Profile: {self._profile_label}")
        self.cell(55, 5, "NOT AN OFFICIALLY SIGNED RECORD", align="C")
        self.cell(40, 5, f"Page {self.page_no()} of {{nb}}", align="R")


def render_case_report_pdf(report: CaseReportPreviewResponse) -> bytes:
    """Render an already-redacted CaseReportPreviewResponse into A4 PDF bytes."""
    pdf = _CipherReportPdf(
        case_reference=report.case_reference,
        profile_label=report.redaction_profile,
        report_title=report.report_title,
    )
    # Explicitly scrub metadata so no local paths, emails, or internal IDs leak into PDF Info
    pdf.set_title(_sanitize_meta(f"CIPHER {report.report_title} - {report.case_reference}"))
    pdf.set_author("CIPHER Platform")
    pdf.set_creator("CIPHER Reporting Engine v1")
    pdf.set_subject(_sanitize_meta(f"{report.report_type} ({report.redaction_profile})"))
    pdf.set_keywords("CIPHER, Case Report, Public Grievance")

    pdf.add_page()

    # Title block
    pdf.set_font("NotoSans", "B", 15)
    pdf.set_text_color(15, 23, 42)
    pdf.multi_cell(pdf.epw, 7, report.report_title, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("NotoSans", "", 9)
    pdf.set_text_color(71, 85, 105)
    subtitle = (
        f"Report ID: {report.report_id}  |  Case: {report.case_reference}  |  "
        f"Generated: {report.provenance.generated_at.strftime('%Y-%m-%d %H:%M UTC')}"
    )
    pdf.multi_cell(pdf.epw, 5, subtitle, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Provenance & Non-Endorsement Banner (amber highlight for demo / institutional warning)
    banner_top = pdf.get_y()
    banner_lines = [
        f"DATA PROVENANCE: {report.provenance.data_provenance_label}   |   "
        f"SLA / WORKFLOW: {report.provenance.sla_workflow_provenance}",
        f"ML PREDICTION STATUS: {report.provenance.ml_prediction_status} (CASE-M12-04)   |   "
        f"REDACTION PROFILE: {report.provenance.redaction_profile_applied}",
        report.provenance.official_endorsement_disclaimer,
        report.provenance.provenance_notice,
    ]
    banner_text = "\n".join(banner_lines)
    pdf.set_fill_color(
        255, 251, 235
    ) if report.provenance.is_demo_record else pdf.set_fill_color(248, 250, 252)
    pdf.set_draw_color(
        217, 119, 6
    ) if report.provenance.is_demo_record else pdf.set_draw_color(203, 213, 225)
    pdf.set_font("NotoSans", "B", 8)
    pdf.set_text_color(
        120, 53, 15
    ) if report.provenance.is_demo_record else pdf.set_text_color(30, 41, 59)
    pdf.multi_cell(
        pdf.epw,
        4.6,
        banner_text,
        border=1,
        fill=True,
        padding=2.5,
        new_x="LMARGIN",
        new_y="NEXT",
    )
    _ = banner_top
    pdf.ln(3)

    # Redaction transparency summary
    if report.effective_redaction_rules:
        pdf.set_font("NotoSans", "B", 8.5)
        pdf.set_text_color(15, 23, 42)
        pdf.multi_cell(
            pdf.epw,
            4.5,
            "Applied Redaction & Privacy Policy:",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_font("NotoSans", "", 8)
        pdf.set_text_color(51, 65, 85)
        rules_text = " ; ".join(report.effective_redaction_rules)
        pdf.multi_cell(pdf.epw, 4.2, rules_text, new_x="LMARGIN", new_y="NEXT")
        if report.excluded_fields_summary:
            pdf.multi_cell(
                pdf.epw,
                4.2,
                f"Excluded categories/fields: {', '.join(report.excluded_fields_summary)}",
                new_x="LMARGIN",
                new_y="NEXT",
            )
        pdf.ln(2.5)

    # Render structured sections cleanly across multiple pages
    header_style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=(15, 23, 42))
    body_style = FontFace(color=(15, 23, 42))

    for section in report.sections:
        if pdf.get_y() > pdf.h - 42:
            pdf.add_page()

        pdf.set_fill_color(241, 245, 249)  # #F1F5F9
        pdf.set_font("NotoSans", "B", 11)
        pdf.set_text_color(15, 23, 42)
        pdf.multi_cell(
            pdf.epw,
            6.5,
            section.title,
            fill=True,
            padding=(1.5, 2, 1.5, 2),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(1.5)

        if section.key_values:
            pdf.set_font("NotoSans", "", 8.5)
            for kv in section.key_values:
                label = kv.get("label", "")
                val = kv.get("value", "")
                pdf.set_text_color(71, 85, 105)
                pdf.set_font("NotoSans", "B", 8.5)
                pdf.multi_cell(
                    pdf.epw,
                    4.6,
                    f"{label}: {val}",
                    wrapmode="CHAR" if len(val) > 55 and " " not in val else "WORD",
                    new_x="LMARGIN",
                    new_y="NEXT",
                )
            pdf.ln(1.5)

        if section.paragraphs:
            pdf.set_font("NotoSans", "", 9)
            pdf.set_text_color(30, 41, 59)
            for para in section.paragraphs:
                pdf.multi_cell(pdf.epw, 4.8, para, new_x="LMARGIN", new_y="NEXT")
                pdf.ln(1)

        for tbl in section.tables:
            if pdf.get_y() > pdf.h - 45:
                pdf.add_page()
            pdf.set_font("NotoSans", "B", 9)
            pdf.set_text_color(15, 23, 42)
            pdf.multi_cell(pdf.epw, 5, tbl.title, new_x="LMARGIN", new_y="NEXT")
            if not tbl.rows:
                pdf.set_font("NotoSans", "", 8.5)
                pdf.set_text_color(100, 116, 139)
                pdf.multi_cell(
                    pdf.epw,
                    4.6,
                    "No authorized records in this section.",
                    new_x="LMARGIN",
                    new_y="NEXT",
                )
                pdf.ln(2)
                continue

            num_cols = max(1, len(tbl.columns))
            col_widths = tuple([round(pdf.epw / num_cols, 2)] * num_cols)
            pdf.set_font("NotoSans", "", 7.5)
            with pdf.table(
                col_widths=col_widths,
                headings_style=header_style,
                line_height=4.4,
                padding=1.4,
                repeat_headings=1,
                borders_layout="HORIZONTAL_LINES",
                cell_fill_color=(248, 250, 252),
                cell_fill_mode="ROWS",
            ) as table:
                hdr_row = table.row()
                for col_name in tbl.columns:
                    hdr_row.cell(col_name, style=header_style)
                for row_vals in tbl.rows:
                    data_row = table.row()
                    for idx in range(num_cols):
                        cell_val = row_vals[idx] if idx < len(row_vals) else ""
                        # Wrap unbreakable hashes/URLs so narrow cells stay inside bounds
                        if len(cell_val) > 28 and " " not in cell_val:
                            chunks = [
                                cell_val[i : i + 26] for i in range(0, len(cell_val), 26)
                            ]
                            cell_val = "\n".join(chunks)
                        data_row.cell(cell_val, style=body_style)
            pdf.ln(2.5)

        pdf.ln(2)

    return bytes(pdf.output())
