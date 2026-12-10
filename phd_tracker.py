#!/usr/bin/env python3
"""Main runner for PhD_Position_Tracker."""

import argparse
import csv
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

from collectors import COLLECTOR_MAP
from collectors._common import today_str, parse_date_obj, normalize_date_str

RED_FILL = PatternFill(start_color="FDE2E2", end_color="FDE2E2", fill_type="solid")
RED_FONT = Font(color="991B1B", bold=True)

YELLOW_FILL = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
YELLOW_FONT = Font(color="92400E", bold=True)

GREEN_FILL = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
GREEN_FONT = Font(color="166534", bold=True)

HEADER_FILL = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)


def load_config(config_path: Path) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def setup_logging(logs_dir: Path) -> logging.Logger:
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / f"tracker_{today_str()}.log"

    logger = logging.getLogger("PhD_Position_Tracker")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


def ensure_directories_and_files(config: dict) -> None:
    paths = config["paths"]
    fields = config["information_fields"]

    for key in ["data_dir", "history_dir", "daily_updates_dir", "research_areas_dir", "logs_dir"]:
        Path(paths[key]).mkdir(parents=True, exist_ok=True)

    for cat in config.get("research_categories", []):
        slug = re.sub(r"[^A-Za-z0-9]+", "_", cat).strip("_")
        cat_dir = Path(paths["research_areas_dir"]) / slug
        cat_dir.mkdir(parents=True, exist_ok=True)
        cat_csv = cat_dir / f"{slug}.csv"
        if not cat_csv.exists():
            pd.DataFrame(columns=fields).to_csv(cat_csv, index=False, encoding="utf-8")

    for csv_key in ["master_csv", "new_positions_csv", "expired_positions_csv"]:
        csv_path = Path(paths[csv_key])
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        if not csv_path.exists():
            pd.DataFrame(columns=fields).to_csv(csv_path, index=False, encoding="utf-8")


def make_dedup_key(row: dict) -> tuple:
    url_k = str(row.get("Application_URL", "")).strip().lower().rstrip("/")
    title_k = re.sub(r"\s+", " ", str(row.get("Position_Title", "")).strip().lower())
    inst_k = re.sub(r"\s+", " ", str(row.get("Institution", "")).strip().lower())
    return (url_k, title_k, inst_k)


def write_research_area_archives(master_df: pd.DataFrame, config: dict) -> None:
    fields = config["information_fields"]
    ra_root = Path(config["paths"]["research_areas_dir"])

    for cat in config.get("research_categories", []):
        slug = re.sub(r"[^A-Za-z0-9]+", "_", cat).strip("_")
        cat_dir = ra_root / slug
        cat_dir.mkdir(parents=True, exist_ok=True)
        cat_csv = cat_dir / f"{slug}.csv"

        if master_df.empty:
            pd.DataFrame(columns=fields).to_csv(cat_csv, index=False, encoding="utf-8")
            continue

        mask = master_df["Research_Area"].fillna("").apply(
            lambda val: cat.lower() in [x.strip().lower() for x in str(val).split(";")]
        )
        sub_df = master_df[mask][fields]
        sub_df.to_csv(cat_csv, index=False, encoding="utf-8")


def _populate_positions_sheet(ws, df: pd.DataFrame, fields: list, yellow_days: int, ref_date) -> None:
    ws.append(fields)
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    deadline_col_idx = fields.index("Application_Deadline") + 1 if "Application_Deadline" in fields else None

    for _, r in df.iterrows():
        row_vals = [str(r.get(col, "Not specified")) for col in fields]
        ws.append(row_vals)
        current_row_idx = ws.max_row

        if deadline_col_idx:
            dl_cell = ws.cell(row=current_row_idx, column=deadline_col_idx)
            dl_val = str(dl_cell.value or "")
            d_obj = parse_date_obj(dl_val)
            if d_obj is not None:
                days_left = (d_obj - ref_date).days
                if days_left < 0:
                    dl_cell.fill = RED_FILL
                    dl_cell.font = RED_FONT
                elif days_left <= yellow_days:
                    dl_cell.fill = YELLOW_FILL
                    dl_cell.font = YELLOW_FONT
                else:
                    dl_cell.fill = GREEN_FILL
                    dl_cell.font = GREEN_FONT

    for col in ws.columns:
        col_letter = col[0].column_letter
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 14), 45)


def write_daily_excel_report(
    new_df: pd.DataFrame,
    master_df: pd.DataFrame,
    config: dict,
) -> Path:
    run_date = today_str()
    xlsx_path = Path(config["paths"]["daily_updates_dir"]) / f"{run_date}.xlsx"
    fields = config["information_fields"]
    yellow_days = int(config.get("tracking_settings", {}).get("deadline_yellow_days", 14))
    ref_date = datetime.now(timezone.utc).date()

    wb = Workbook()
    ws_new = wb.active
    ws_new.title = "New Positions"
    _populate_positions_sheet(ws_new, new_df, fields, yellow_days, ref_date)

    ws_all = wb.create_sheet(title="All Positions")
    _populate_positions_sheet(ws_all, master_df, fields, yellow_days, ref_date)

    wb.save(xlsx_path)
    return xlsx_path


def write_daily_report(
    new_df: pd.DataFrame,
    expired_df: pd.DataFrame,
    failed_sources: list,
    total_master: int,
    config: dict,
) -> Path:
    run_date = today_str()
    report_path = Path(config["paths"]["daily_updates_dir"]) / f"{run_date}.txt"

    lines = [
        f"PhD_Position_Tracker Daily Report — {run_date} (UTC)",
        "=" * 60,
        f"Newly detected positions today : {len(new_df)}",
        f"Total positions in master DB   : {total_master}",
        f"Tracked expired/closed entries : {len(expired_df)}",
        f"Failed/errored sources         : {len(failed_sources)}",
        "",
        "--- NEW POSITIONS ---",
    ]

    if new_df.empty:
        lines.append("No new positions detected today.")
    else:
        for idx, (_, r) in enumerate(new_df.iterrows(), start=1):
            lines.append(
                f"{idx}. {r['Position_Title']} | {r['Institution']} | "
                f"Area: {r['Research_Area']} | Score: {r['Relevance_Score']} | "
                f"Deadline: {r['Application_Deadline']} | Source: {r['Source_Website']}"
            )
            lines.append(f"   URL: {r['Application_URL']}")

    lines.append("")
    lines.append("--- SOURCE ERRORS / NOTES ---")
    if not failed_sources:
        lines.append("None.")
    else:
        for item in failed_sources:
            lines.append(f"- {item}")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path


def run_tracker(config_path: Path, dry_run: bool = False) -> None:
    config = load_config(config_path)
    logger = setup_logging(Path(config["paths"]["logs_dir"]))
    ensure_directories_and_files(config)

    fields = config["information_fields"]
    placeholder = config.get("missing_value_placeholder", "Not specified")
    paths = config["paths"]

    master_df = pd.read_csv(paths["master_csv"], dtype=str).fillna(placeholder)
    for col in fields:
        if col not in master_df.columns:
            master_df[col] = placeholder
    master_df = master_df[fields]
    if not master_df.empty:
        master_df["Application_Deadline"] = master_df["Application_Deadline"].apply(
            lambda v: normalize_date_str(v, placeholder)
        )

    existing_keys = {make_dedup_key(row.to_dict()) for _, row in master_df.iterrows()}

    collected_raw = []
    failed_sources = []
    successful_sources = set()

    for section_name, source_list in config.get("sources", {}).items():
        if not isinstance(source_list, list):
            continue
        for src in source_list:
            src_name = src.get("name", "Unknown Source")
            collector_key = src.get("collector", "other_sources")
            collector_fn = COLLECTOR_MAP.get(collector_key)

            if collector_fn is None:
                msg = f"{src_name} ({section_name}): unknown collector '{collector_key}'"
                logger.warning(msg)
                failed_sources.append(msg)
                continue

            try:
                items = collector_fn(src, config, logger)
                successful_sources.add(src_name)
                for item in items:
                    row_aligned = {col: item.get(col, placeholder) or placeholder for col in fields}
                    row_aligned["Application_Deadline"] = normalize_date_str(
                        row_aligned["Application_Deadline"], placeholder
                    )
                    collected_raw.append(row_aligned)
            except Exception as exc:
                msg = f"{src_name} ({src.get('url', '')}): {exc}"
                logger.error(msg)
                failed_sources.append(msg)

    new_rows = []
    batch_keys = set()
    for item in collected_raw:
        key = make_dedup_key(item)
        if key in existing_keys or key in batch_keys:
            continue
        batch_keys.add(key)
        new_rows.append(item)

    new_df = pd.DataFrame(new_rows, columns=fields) if new_rows else pd.DataFrame(columns=fields)

    seen_urls_today = {str(r.get("Application_URL", "")).strip() for r in collected_raw}
    now_date = datetime.now(timezone.utc).date()

    expired_records = []
    updated_master_rows = []

    for _, row in master_df.iterrows():
        r = row.to_dict()
        src_w = r.get("Source_Website", "")
        app_u = str(r.get("Application_URL", "")).strip()
        cur_status = r.get("Position_Status", "Open")
        deadline_str = r.get("Application_Deadline", placeholder)

        d_parsed = parse_date_obj(deadline_str)
        deadline_passed = bool(d_parsed and d_parsed < now_date)

        if deadline_passed and cur_status == "Open":
            r["Position_Status"] = "Expired"
        elif src_w in successful_sources and cur_status == "Open" and app_u and app_u not in seen_urls_today:
            r["Position_Status"] = "Expired"

        if r.get("Position_Status") in {"Expired", "Closed"}:
            expired_records.append(r)

        updated_master_rows.append(r)

    for r in new_rows:
        updated_master_rows.append(r)

    updated_master_df = pd.DataFrame(updated_master_rows, columns=fields) if updated_master_rows else pd.DataFrame(columns=fields)
    if not updated_master_df.empty:
        updated_master_df = updated_master_df.drop_duplicates(subset=["Application_URL", "Position_Title", "Institution"], keep="first")[fields]

    expired_df = pd.DataFrame(expired_records, columns=fields) if expired_records else pd.DataFrame(columns=fields)
    if not expired_df.empty:
        expired_df = expired_df.drop_duplicates(subset=["Application_URL", "Position_Title", "Institution"], keep="last")[fields]

    if dry_run:
        logger.info(f"[DRY RUN] New: {len(new_df)}, Master total: {len(updated_master_df)}, Expired: {len(expired_df)}, Errors: {len(failed_sources)}")
        return

    updated_master_df.to_csv(paths["master_csv"], index=False, encoding="utf-8", quoting=csv.QUOTE_MINIMAL)
    new_df.to_csv(paths["new_positions_csv"], index=False, encoding="utf-8", quoting=csv.QUOTE_MINIMAL)
    expired_df.to_csv(paths["expired_positions_csv"], index=False, encoding="utf-8", quoting=csv.QUOTE_MINIMAL)

    hist_path = Path(paths["history_dir"]) / f"positions_{today_str()}.csv"
    updated_master_df.to_csv(hist_path, index=False, encoding="utf-8", quoting=csv.QUOTE_MINIMAL)

    write_research_area_archives(updated_master_df, config)
    report_path = write_daily_report(new_df, expired_df, failed_sources, len(updated_master_df), config)
    xlsx_path = write_daily_excel_report(new_df, updated_master_df, config)
    logger.info(
        f"Done. New: {len(new_df)} | Master: {len(updated_master_df)} | "
        f"Expired: {len(expired_df)} | Report: {report_path} | Excel: {xlsx_path}"
    )


def main():
    parser = argparse.ArgumentParser(description="PhD_Position_Tracker runner")
    parser.add_argument("--config", default="config.json", help="Path to config.json")
    parser.add_argument("--dry-run", action="store_true", help="Run collectors and report without writing files")
    args = parser.parse_args()
    run_tracker(Path(args.config), dry_run=args.dry_run)


if __name__ == "__main__":
    main()
