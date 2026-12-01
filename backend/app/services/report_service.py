"""Phase 10 Consolidated PDF Operator Report generator backed by PostgreSQL."""
from __future__ import annotations

from datetime import date, datetime, timezone
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.pipeline import (
    IngestionJob,
    QualityException,
    RawChemicalUsage,
    RawLabResult,
    RawSensorReading,
)
from app.services.review_service import (
    _date_bounds,
    get_review_findings,
    get_review_summary,
    get_review_time_periods,
)

TEAL_DARK = colors.HexColor("#0f766e")
SLATE_DARK = colors.HexColor("#0f172a")
SLATE_MUTED = colors.HexColor("#475569")
SLATE_BORDER = colors.HexColor("#cbd5e1")
BG_LIGHT = colors.HexColor("#f8fafc")
BG_TEAL_SOFT = colors.HexColor("#f0fdfa")
AMBER_SOFT = colors.HexColor("#fffbeb")


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    safe = escape("" if text is None else str(text))
    return Paragraph(safe, style)


def _fmt_val(val: Any, unit: str | None) -> str:
    if val is None:
        return "NULL"
    u = f" {unit}" if unit else ""
    return f"{val}{u}"


def _styled_table(
    rows: list[list[Any]],
    col_widths: list[float],
    header_bg: colors.Color = SLATE_DARK,
) -> Table:
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_bg),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("TOPPADDING", (0, 1), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("GRID", (0, 0), (-1, -1), 0.4, SLATE_BORDER),
            ]
        )
    )
    return t


def generate_operator_report_pdf(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    parameter: str | None = None,
) -> bytes:
    """Build a multi-section consolidated Operator Report PDF from PostgreSQL."""
    summary_data = get_review_summary(
        db, start_date=start_date, end_date=end_date, parameter=parameter
    )
    overview = summary_data["overview"]
    counts = overview["review_counts"]
    measures = overview["summary_measures"]
    align_bd = overview.get("alignment_breakdown", {})

    periods_data = get_review_time_periods(
        db, start_date=start_date, end_date=end_date, parameter=parameter
    )
    findings_high = get_review_findings(
        db,
        start_date=start_date,
        end_date=end_date,
        parameter=parameter,
        sort_by="severity",
        sort_dir="desc",
        limit=20,
        offset=0,
    )

    latest_job = (
        db.execute(
            select(IngestionJob)
            .where(IngestionJob.status == "COMPLETED")
            .order_by(IngestionJob.completed_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    job_metrics = latest_job.metrics_json if latest_job and latest_job.metrics_json else {}
    ds_stats: dict[str, Any] = job_metrics.get("datasets", {})

    # Unit conversion counts from PostgreSQL
    sensor_conv = int(
        db.execute(
            select(func.count())
            .select_from(RawSensorReading)
            .where(RawSensorReading.raw_unit.is_not(None))
            .where(RawSensorReading.normalized_unit.is_not(None))
            .where(RawSensorReading.raw_unit != RawSensorReading.normalized_unit)
        ).scalar_one()
    )
    lab_conv = int(
        db.execute(
            select(func.count())
            .select_from(RawLabResult)
            .where(RawLabResult.raw_unit.is_not(None))
            .where(RawLabResult.normalized_unit.is_not(None))
            .where(RawLabResult.raw_unit != RawLabResult.normalized_unit)
        ).scalar_one()
    )
    chem_conv = int(
        db.execute(
            select(func.count())
            .select_from(RawChemicalUsage)
            .where(RawChemicalUsage.raw_unit.is_not(None))
            .where(RawChemicalUsage.normalized_unit.is_not(None))
            .where(RawChemicalUsage.raw_unit != RawChemicalUsage.normalized_unit)
        ).scalar_one()
    )

    # Parameter-wise threshold breakdown in scope
    start_dt, end_dt = _date_bounds(start_date, end_date)
    thresh_stmt = select(
        QualityException.parameter,
        QualityException.unit,
        QualityException.applicable_threshold,
        func.count().label("cnt"),
        func.min(QualityException.observed_value).label("min_v"),
        func.max(QualityException.observed_value).label("max_v"),
    ).where(QualityException.exception_category == "PROCESS_THRESHOLD")
    if start_dt is not None:
        thresh_stmt = thresh_stmt.where(QualityException.timestamp_utc >= start_dt)
    if end_dt is not None:
        thresh_stmt = thresh_stmt.where(QualityException.timestamp_utc <= end_dt)
    if parameter and parameter != "ALL":
        thresh_stmt = thresh_stmt.where(QualityException.parameter == parameter)
    thresh_rows = db.execute(
        thresh_stmt.group_by(
            QualityException.parameter,
            QualityException.unit,
            QualityException.applicable_threshold,
        ).order_by(func.count().desc())
    ).all()

    # Severity counts across all findings in scope
    all_findings_for_sev = get_review_findings(
        db,
        start_date=start_date,
        end_date=end_date,
        parameter=parameter,
        limit=10000,
        offset=0,
    )["items"]
    sev_counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for f in all_findings_for_sev:
        sev_counts[f["severity"]] = sev_counts.get(f["severity"], 0) + 1

    # Styles
    base_styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AquaTitle",
        parent=base_styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=21,
        textColor=SLATE_DARK,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "AquaSubtitle",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=TEAL_DARK,
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "AquaH2",
        parent=base_styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=TEAL_DARK,
        spaceBefore=12,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "AquaBody",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=SLATE_DARK,
        spaceAfter=5,
    )
    cell_style = ParagraphStyle(
        "AquaCell",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=10.5,
        textColor=SLATE_DARK,
    )
    cell_bold = ParagraphStyle(
        "AquaCellBold",
        parent=cell_style,
        fontName="Helvetica-Bold",
    )
    note_style = ParagraphStyle(
        "AquaNote",
        parent=base_styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=8.2,
        leading=11.5,
        textColor=SLATE_MUTED,
        spaceAfter=6,
    )

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    period_label = (
        f"{start_date.isoformat() if start_date else (overview['date_range']['available_min_date'] or 'N/A')} "
        f"to {end_date.isoformat() if end_date else (overview['date_range']['available_max_date'] or 'N/A')}"
    )
    param_label = overview.get("active_parameter_filter", "ALL")

    def _draw_chrome(canvas: Any, doc: Any) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(SLATE_MUTED)
        canvas.drawString(
            doc.leftMargin,
            0.48 * inch,
            f"AquaMonitor | WTP-01 Operator Report | Generated: {generated_at}",
        )
        canvas.drawRightString(
            letter[0] - doc.rightMargin,
            0.48 * inch,
            f"Page {doc.page}",
        )
        canvas.restoreState()

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.72 * inch,
        title="AquaMonitor Operator Review Report",
        author="AquaMonitor",
    )

    story: list[Any] = []

    # =========================================================================
    # PAGE 1 — EXECUTIVE SUMMARY
    # =========================================================================
    story.append(Paragraph("AquaMonitor — Consolidated Operator Report", title_style))
    story.append(
        Paragraph(
            "Water Treatment Process Monitoring & Quality Intelligence | Facility: WTP-01 (Sector 4, 45.0 MLD)",
            subtitle_style,
        )
    )

    meta_rows = [
        [_p("Report Metadata", cell_bold), _p("Value", cell_bold)],
        [_p("Facility Identification", cell_style), _p("WTP-01 — AquaMonitor Central Water Treatment Plant", cell_style)],
        [_p("Reporting Period", cell_style), _p(period_label, cell_style)],
        [_p("Active Parameter Scope", cell_style), _p(param_label, cell_style)],
        [_p("Report Generated At", cell_style), _p(generated_at, cell_style)],
        [_p("Latest Ingestion Job ID", cell_style), _p(latest_job.job_id if latest_job else "Not run", cell_style)],
    ]
    story.append(_styled_table(meta_rows, [2.1 * inch, 5.2 * inch], header_bg=TEAL_DARK))
    story.append(Spacer(1, 10))

    # Empty / insufficient data path
    is_empty = counts["total_findings"] == 0 and measures["valid_sensor_readings_in_scope"] == 0
    if is_empty:
        story.append(Paragraph("Executive Summary — Insufficient Data", h2_style))
        story.append(Paragraph(escape(summary_data["interpretation"]), body_style))
        story.append(
            Paragraph(
                "No persisted records or review findings match the selected scope. "
                "Metrics have not been fabricated. Run the Phase 02 ingestion pipeline or widen filters.",
                note_style,
            )
        )
        doc.build(story, onFirstPage=_draw_chrome, onLaterPages=_draw_chrome)
        return buf.getvalue()

    story.append(Paragraph("Executive KPI Summary", h2_style))
    kpi_rows = [
        [
            _p("Measure", cell_bold),
            _p("Value", cell_bold),
            _p("Scope / Basis", cell_bold),
        ],
        [
            _p("Total Review Findings", cell_style),
            _p(f"{counts['total_findings']:,}", cell_bold),
            _p(
                f"{counts['high_priority_findings']:,} HIGH priority; {counts['review_required_records']:,} distinct records",
                cell_style,
            ),
        ],
        [
            _p("Data Completeness (Primary / Cell)", cell_style),
            _p(
                f"{measures.get('data_completeness_pct') or 'N/A'}% / {measures.get('cell_completeness_pct') or 'N/A'}%",
                cell_bold,
            ),
            _p("Missing values preserved as NULL (never zero-filled)", cell_style),
        ],
        [
            _p("Sensor–Lab Alignment", cell_style),
            _p(f"{measures['sensor_lab_alignment_pct']}%", cell_bold),
            _p(
                f"{measures['sensor_lab_matched_count']:,} of {measures['sensor_lab_total_count']:,} lab samples matched (+/-60m same-unit)",
                cell_style,
            ),
        ],
        [
            _p("Threshold Exception Rate", cell_style),
            _p(f"{measures['threshold_exception_rate_pct']}%", cell_bold),
            _p(
                f"{measures['threshold_exception_count']:,} / {measures['valid_sensor_readings_in_scope']:,} valid readings (non-statutory limits)",
                cell_style,
            ),
        ],
        [
            _p("Operator Review Periods (6h)", cell_style),
            _p(f"{counts['affected_time_periods']:,}", cell_bold),
            _p(f"{counts['repeated_violation_periods']:,} repeated-exception windows", cell_style),
        ],
    ]
    story.append(_styled_table(kpi_rows, [2.2 * inch, 1.5 * inch, 3.6 * inch]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Executive Interpretation", h2_style))
    story.append(Paragraph(escape(summary_data["interpretation"]), body_style))
    story.append(PageBreak())

    # =========================================================================
    # SECTION 2 — DATASET & PROCESSING SUMMARY
    # =========================================================================
    is_filtered = bool(start_date or end_date or (parameter and parameter != "ALL"))
    story.append(Paragraph("2. Dataset & Processing Summary", h2_style))
    if is_filtered:
        story.append(
            Paragraph(
                "Scope Note: Sections 2 and 3 report plant-wide, unfiltered statistics from the latest "
                "completed ingestion job, whereas Sections 1, 4, 5, 6, 7, and 8 reflect the active date/parameter filter.",
                note_style,
            )
        )
    story.append(
        Paragraph(
            f"Ingested {job_metrics.get('total_records_ingested', 0):,} raw CSV rows across 5 datasets into "
            f"{job_metrics.get('total_canonical_records', 0):,} canonical PostgreSQL rows "
            f"({job_metrics.get('duplicate_record_count', 0)} exact duplicates consolidated). "
            f"Documented unit conversions applied: {sensor_conv + lab_conv + chem_conv:,} records "
            f"({sensor_conv:,} sensor F->C / L/s->m3/h, {lab_conv:,} lab F->C, {chem_conv:,} chemical g->kg).",
            body_style,
        )
    )
    ds_rows = [
        [
            _p("Dataset", cell_bold),
            _p("Raw Rows", cell_bold),
            _p("Canonical", cell_bold),
            _p("Duplicates", cell_bold),
            _p("Missing", cell_bold),
            _p("Invalid", cell_bold),
            _p("Thresholds", cell_bold),
        ]
    ]
    for ds_name in [
        "sensor_readings.csv",
        "lab_results.csv",
        "chemical_usage.csv",
        "equipment_alarms.csv",
        "maintenance_logs.csv",
    ]:
        st = ds_stats.get(ds_name, {})
        ds_rows.append(
            [
                _p(ds_name, cell_style),
                _p(f"{st.get('total_rows_read', 0):,}", cell_style),
                _p(f"{st.get('canonical_rows', 0):,}", cell_style),
                _p(f"{st.get('exact_duplicates_removed_from_canonical', 0):,}", cell_style),
                _p(f"{st.get('missing_values', 0):,}", cell_style),
                _p(f"{st.get('invalid_measurements', 0):,}", cell_style),
                _p(f"{st.get('threshold_violations', 0):,}", cell_style),
            ]
        )
    story.append(
        _styled_table(
            ds_rows,
            [1.75 * inch, 0.9 * inch, 0.9 * inch, 0.9 * inch, 0.9 * inch, 0.9 * inch, 1.05 * inch],
        )
    )

    # =========================================================================
    # SECTION 3 — DATA QUALITY
    # =========================================================================
    story.append(Paragraph("3. Data Quality", h2_style))
    if is_filtered:
        story.append(
            Paragraph(
                "Scope Note: Data completeness and missing/invalid counts below reflect plant-wide "
                "unfiltered ingestion-job totals.",
                note_style,
            )
        )
    dq_rows = [
        [_p("Data Quality Indicator", cell_bold), _p("Value", cell_bold), _p("Policy", cell_bold)],
        [
            _p("Primary-Value Completeness", cell_style),
            _p(f"{measures.get('data_completeness_pct') or 'N/A'}%", cell_style),
            _p("Canonical non-missing primary observations / total canonical rows", cell_style),
        ],
        [
            _p("Cell-Level Completeness", cell_style),
            _p(f"{measures.get('cell_completeness_pct') or 'N/A'}%", cell_style),
            _p(f"Across {job_metrics.get('total_canonical_cells', 0):,} canonical cells", cell_style),
        ],
        [
            _p("Missing Values Preserved (NULL)", cell_style),
            _p(f"{job_metrics.get('total_missing_values', 0):,}", cell_style),
            _p("Never zero-filled; excluded from parametric averages", cell_style),
        ],
        [
            _p("Physically Invalid Measurements", cell_style),
            _p(f"{job_metrics.get('invalid_and_rejected_count', 0):,}", cell_style),
            _p("Outside physical domain bounds; flagged & excluded from averages", cell_style),
        ],
    ]
    story.append(_styled_table(dq_rows, [2.3 * inch, 1.2 * inch, 3.8 * inch]))

    # =========================================================================
    # SECTION 4 — SENSOR-LAB ALIGNMENT
    # =========================================================================
    story.append(Paragraph("4. Sensor–Lab Alignment", h2_style))
    story.append(
        Paragraph(
            "Laboratory samples are paired to valid process sensor readings within a +/-60-minute "
            "same-parameter, same-unit window. Optical turbidity scales (NTU vs. FNU) are never cross-converted.",
            body_style,
        )
    )
    al_rows = [
        [_p("Alignment Status", cell_bold), _p("Count", cell_bold), _p("Interpretation", cell_bold)],
        [_p("MATCHED", cell_style), _p(f"{align_bd.get('MATCHED', 0):,}", cell_style), _p("Paired within +/-60 min same-unit window", cell_style)],
        [_p("UNMATCHED_SAMPLE", cell_style), _p(f"{align_bd.get('UNMATCHED_SAMPLE', 0):,}", cell_style), _p("Sample ID flagged unmatched; not a treatment failure", cell_style)],
        [_p("SKIPPED_INVALID_LAB", cell_style), _p(f"{align_bd.get('SKIPPED_INVALID_LAB', 0):,}", cell_style), _p("Missing or physically invalid lab observation", cell_style)],
        [_p("UNIT_MISMATCH", cell_style), _p(f"{align_bd.get('UNIT_MISMATCH', 0):,}", cell_style), _p("Different optical unit in window (e.g., NTU vs. FNU)", cell_style)],
        [_p("NO_WINDOW_MATCH", cell_style), _p(f"{align_bd.get('NO_WINDOW_MATCH', 0):,}", cell_style), _p("No same-unit sensor reading within +/-60 min", cell_style)],
        [_p("Total / Alignment Rate", cell_bold), _p(f"{measures['sensor_lab_total_count']:,} ({measures['sensor_lab_alignment_pct']}%)", cell_bold), _p("Matched / total lab observations in scope", cell_style)],
    ]
    story.append(_styled_table(al_rows, [2.0 * inch, 1.5 * inch, 3.8 * inch]))

    # =========================================================================
    # SECTION 5 — THRESHOLD EXCEPTIONS
    # =========================================================================
    story.append(Paragraph("5. Threshold Exceptions (Non-Statutory Demonstration Limits)", h2_style))
    story.append(
        Paragraph(
            f"Process-threshold exceptions: {measures['threshold_exception_count']:,} out of "
            f"{measures['valid_sensor_readings_in_scope']:,} valid readings in scope "
            f"({measures['threshold_exception_rate_pct']}%). "
            f"Overall finding severity distribution in scope: HIGH={sev_counts['HIGH']:,}, "
            f"MEDIUM={sev_counts['MEDIUM']:,}, LOW={sev_counts['LOW']:,}.",
            body_style,
        )
    )
    if thresh_rows:
        th_table = [
            [
                _p("Parameter", cell_bold),
                _p("Unit", cell_bold),
                _p("Demonstration Limit", cell_bold),
                _p("Count", cell_bold),
                _p("Observed Min–Max", cell_bold),
            ]
        ]
        for r in thresh_rows:
            min_s = f"{round(float(r.min_v), 3)}" if r.min_v is not None else "—"
            max_s = f"{round(float(r.max_v), 3)}" if r.max_v is not None else "—"
            th_table.append(
                [
                    _p(r.parameter, cell_style),
                    _p(r.unit or "—", cell_style),
                    _p(f"{r.applicable_threshold or ''} (non-statutory)", cell_style),
                    _p(f"{int(r.cnt):,}", cell_style),
                    _p(f"{min_s} to {max_s}", cell_style),
                ]
            )
        story.append(_styled_table(th_table, [1.3 * inch, 0.7 * inch, 2.7 * inch, 0.8 * inch, 1.8 * inch]))

    # =========================================================================
    # SECTION 6 — OPERATOR REVIEW PERIODS
    # =========================================================================
    story.append(Paragraph("6. Operator Review Periods (6-Hour Windows)", h2_style))
    periods = periods_data["items"]
    story.append(
        Paragraph(
            f"Total affected 6-hour windows: {periods_data['total_periods']:,} "
            f"({counts['repeated_violation_periods']:,} repeated-exception windows). "
            f"Showing top {min(12, len(periods))} windows by flagged record count.",
            body_style,
        )
    )
    if periods:
        tp_rows = [
            [
                _p("Period ID", cell_bold),
                _p("Parameter", cell_bold),
                _p("Window (UTC)", cell_bold),
                _p("Pattern", cell_bold),
                _p("Counts", cell_bold),
            ]
        ]
        for tp in periods[:12]:
            st_s = (tp["start_time"] or "")[:16].replace("T", " ")
            en_s = (tp["end_time"] or "")[:16].replace("T", " ")
            tp_rows.append(
                [
                    _p(tp["period_id"], cell_style),
                    _p(tp["parameter"], cell_style),
                    _p(f"{st_s} to {en_s}", cell_style),
                    _p(tp["pattern_type"], cell_style),
                    _p(
                        f"Total {tp['total_records']} ({tp['threshold_violations']} thresh, {tp['data_quality_issues']} DQ)",
                        cell_style,
                    ),
                ]
            )
        story.append(_styled_table(tp_rows, [1.35 * inch, 1.1 * inch, 2.15 * inch, 1.3 * inch, 1.4 * inch]))

    # =========================================================================
    # SECTION 7 — EVIDENCE-BACKED FINDINGS (REPRESENTATIVE SUBSET)
    # =========================================================================
    story.append(Paragraph("7. Evidence-Backed Findings (Representative Subset)", h2_style))
    rep_items = findings_high["items"]
    story.append(
        Paragraph(
            f"Showing {len(rep_items)} representative findings (prioritized by severity and recency) "
            f"out of {findings_high['total']:,} total findings in scope. This subset is not an exhaustive list.",
            note_style,
        )
    )
    if rep_items:
        f_rows = [
            [
                _p("Finding / Record", cell_bold),
                _p("Dataset & Time (UTC)", cell_bold),
                _p("Parameter", cell_bold),
                _p("Observed / Limit", cell_bold),
                _p("Severity & Recommended Investigation", cell_bold),
            ]
        ]
        for f in rep_items:
            ts_s = (f["first_observed_at"] or "—")[:19].replace("T", " ")
            rec_s = ", ".join(f["supporting_record_ids"])
            obs_s = _fmt_val(f["observed_values"][0] if f["observed_values"] else None, f["unit"])
            f_rows.append(
                [
                    _p(f"{f['finding_id']}\n({rec_s})", cell_style),
                    _p(f"{f['source_dataset']}\n{ts_s}", cell_style),
                    _p(f["parameter"], cell_style),
                    _p(f"Obs: {obs_s}\nLimit: {f['configured_threshold'] or 'N/A'}", cell_style),
                    _p(f"[{f['severity']}] {f['recommended_investigation']}", cell_style),
                ]
            )
        story.append(_styled_table(f_rows, [1.2 * inch, 1.45 * inch, 0.9 * inch, 1.55 * inch, 2.2 * inch]))

    # =========================================================================
    # SECTION 8 — INTERPRETATION & LIMITATIONS
    # =========================================================================
    story.append(Paragraph("8. Interpretation & Limitations", h2_style))
    for heading, items in [
        ("Observed Facts", summary_data["observations"]),
        ("Possible Explanations", summary_data["possible_explanations"]),
        ("Data Scope, Synthetic Disclosure & Limitations", summary_data["data_limitations"]),
    ]:
        story.append(Paragraph(f"<b>{heading}</b>", body_style))
        for item in items:
            story.append(Paragraph(f"• {escape(item)}", body_style))

    story.append(
        Paragraph(
            "• Synthetic Dataset Disclosure: Underlying WTP-01 telemetry and lab records are deterministic "
            "synthetic datasets (random seed 42, 2026-09-01 to 2026-09-30) generated for process-monitoring demonstration, "
            "not live SCADA feeds.",
            body_style,
        )
    )

    doc.build(story, onFirstPage=_draw_chrome, onLaterPages=_draw_chrome)
    return buf.getvalue()
