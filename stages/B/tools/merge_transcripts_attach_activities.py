#!/usr/bin/env python3
"""
Transcript merge and activity attachment.

The program:
1. Locates the de-identified per-clip transcript CSVs listed in the
   transcript inventory.
2. Retains every source row and the original clip-relative timestamp and
   speaker label.
3. Attaches the reviewed activity boundary, assigned case ID, broad role,
   confidence, and mapping basis.
4. Writes one canonical utterance-level CSV.
5. Writes one complete merged Word transcript for every day-by-table group.
6. Writes detailed audit files for missing files, row-count mismatches,
   unmapped timestamps, and unmapped speakers.

Duplicate removal is not performed here; the merged transcripts keep all
whole-room speech. Use ``deduplicate_whole_room_speech.py`` as a separate
downstream step.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

try:
    from docx import Document
    from docx.shared import Pt
except ImportError as exc:  # pragma: no cover - dependency check
    raise SystemExit(
        "python-docx is required. Install with: python -m pip install python-docx"
    ) from exc


TEXT_COLUMN_CANDIDATES = (
    "text", "transcript", "utterance", "content", "sentence",
    "speaker_text", "transcript_text", "display_text", "message",
)
TIME_COLUMN_CANDIDATES = (
    "timestamp", "start", "start_time", "starttime", "offset", "begin",
    "begin_time", "begintime", "start_timestamp", "starttimestamp",
)
SPEAKER_COLUMN_CANDIDATES = (
    "speaker", "speaker_id", "speakerid", "speaker_label", "speakerlabel",
    "participant", "channel",
)
END_COLUMN_CANDIDATES = (
    "end", "end_time", "endtime", "stop", "stop_time", "end_timestamp",
)


@dataclass(frozen=True)
class InventoryRecord:
    day: int
    table: int
    source_csv: str
    expected_rows: int
    first_timestamp: str
    last_timestamp: str
    activities: str
    source_order: int


@dataclass(frozen=True)
class BoundaryRecord:
    day: int
    table: int
    source_csv: str
    segment: int
    start_text: str
    end_text: str
    start_seconds: float
    end_seconds: float
    activity: str
    scheduled_slot: str
    confidence: str
    boundary_basis: str
    representative_cue: str
    notes: str


@dataclass(frozen=True)
class SpeakerRecord:
    day: int
    table: int
    source_csv: str
    original_speaker: str
    assigned_case_id: str
    role: str
    confidence: str
    basis: str
    turns: str
    words: str


def parse_args() -> argparse.Namespace:
    script_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Merge deidentified transcript CSVs and attach reviewed activities and roles."
    )
    parser.add_argument("input_dir", type=Path, nargs="?", help="Folder containing deidentified transcript CSVs.")
    parser.add_argument("--config-dir", type=Path, default=script_dir / "config")
    parser.add_argument("--output-dir", type=Path, default=Path("merged_transcript_output"))
    parser.add_argument("--timestamp-column", default=None)
    parser.add_argument("--speaker-column", default=None)
    parser.add_argument("--text-column", default=None)
    parser.add_argument("--end-column", default=None)
    parser.add_argument(
        "--numeric-time-unit",
        choices=("auto", "seconds", "milliseconds", "ticks"),
        default="auto",
        help="Interpretation for numeric timestamp columns. Azure ticks are 10,000,000 per second.",
    )
    parser.add_argument("--no-docx", action="store_true", help="Skip merged Word transcript generation.")
    parser.add_argument("--strict", action="store_true", help="Fail on missing files, row-count mismatch, or unmapped rows.")
    parser.add_argument("--validate-config-only", action="store_true")
    return parser.parse_args()


def clean(value: Any) -> str:
    return "" if value is None else str(value).strip()


def normalized_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def normalized_source_name(value: str) -> str:
    stem = Path(value).stem.lower()
    stem = re.sub(r"\b(day|dy)[-_ ]?\d+\b", "", stem)
    stem = re.sub(r"\b\d{8,14}\b", "", stem)
    return re.sub(r"[^a-z0-9]", "", stem)


def timestamp_to_seconds(value: str) -> float:
    text = clean(value).replace(",", ".")
    if not text:
        raise ValueError("empty timestamp")
    parts = text.split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        return float(text)
    except ValueError as exc:
        raise ValueError(f"Unrecognized timestamp: {value!r}") from exc


def seconds_to_timestamp(seconds: float, always_hours: bool = False) -> str:
    if not math.isfinite(seconds):
        return ""
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    if always_hours or hours:
        return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"
    total_minutes = hours * 60 + minutes
    return f"{total_minutes:02d}:{secs:06.3f}"


def read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]], str]:
    encodings = ("utf-8-sig", "utf-8", "latin-1")
    last_error: Exception | None = None
    for encoding in encodings:
        try:
            with path.open("r", newline="", encoding=encoding) as handle:
                sample = handle.read(16384)
                handle.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
                except csv.Error:
                    dialect = csv.excel
                reader = csv.DictReader(handle, dialect=dialect)
                headers = [clean(h) for h in (reader.fieldnames or [])]
                rows: list[dict[str, str]] = []
                for row in reader:
                    rows.append({clean(k): clean(v) for k, v in row.items() if k is not None})
                return headers, rows, encoding
        except UnicodeDecodeError as exc:
            last_error = exc
    raise RuntimeError(f"Could not decode {path}: {last_error}")


def read_config_csv(path: Path) -> list[dict[str, str]]:
    _, rows, _ = read_csv_rows(path)
    return rows


def choose_column(headers: Sequence[str], explicit: str | None, candidates: Sequence[str], purpose: str) -> str:
    if explicit:
        if explicit not in headers:
            raise ValueError(f"Requested {purpose} column {explicit!r} not found. Headers: {headers}")
        return explicit
    lookup = {normalized_header(h): h for h in headers}
    for candidate in candidates:
        hit = lookup.get(normalized_header(candidate))
        if hit:
            return hit
    raise ValueError(f"Could not identify {purpose} column. Headers: {headers}")


def optional_column(headers: Sequence[str], explicit: str | None, candidates: Sequence[str]) -> str | None:
    if explicit:
        if explicit not in headers:
            raise ValueError(f"Requested column {explicit!r} not found. Headers: {headers}")
        return explicit
    lookup = {normalized_header(h): h for h in headers}
    for candidate in candidates:
        hit = lookup.get(normalized_header(candidate))
        if hit:
            return hit
    return None


def speaker_display(value: str) -> str:
    text = clean(value)
    if not text:
        return "Speaker Unknown"
    if re.match(r"^speaker\s+", text, flags=re.I):
        number = re.sub(r"^speaker\s+", "", text, flags=re.I).strip()
        if re.fullmatch(r"\d+", number):
            number = str(int(number))
        return f"Speaker {number}"
    if re.fullmatch(r"\d+", text):
        return f"Speaker {int(text)}"
    return text


def infer_numeric_scale(values: Sequence[str], expected_last_seconds: float, requested: str) -> float:
    if requested == "seconds":
        return 1.0
    if requested == "milliseconds":
        return 0.001
    if requested == "ticks":
        return 1.0 / 10_000_000.0
    numeric: list[float] = []
    for value in values:
        try:
            numeric.append(float(clean(value)))
        except ValueError:
            continue
    if not numeric:
        return 1.0
    observed = max(numeric)
    candidates = (1.0, 0.001, 1.0 / 10_000_000.0)
    if expected_last_seconds <= 0:
        if observed > 1e8:
            return 1.0 / 10_000_000.0
        if observed > 100_000:
            return 0.001
        return 1.0
    return min(candidates, key=lambda scale: abs(observed * scale - expected_last_seconds))


def parse_row_seconds(value: str, numeric_scale: float) -> float:
    text = clean(value)
    if ":" in text:
        return timestamp_to_seconds(text)
    return float(text) * numeric_scale


def load_inventory(config_dir: Path) -> list[InventoryRecord]:
    rows = read_config_csv(config_dir / "transcript_inventory.csv")
    records: list[InventoryRecord] = []
    for index, row in enumerate(rows, start=1):
        records.append(InventoryRecord(
            day=int(row["Day"]), table=int(row["Table"]), source_csv=row["Source CSV"],
            expected_rows=int(float(row["Rows"] or 0)), first_timestamp=row["First timestamp"],
            last_timestamp=row["Last timestamp"], activities=row["Activities"], source_order=index,
        ))
    return records


def load_aliases(config_dir: Path) -> dict[str, str]:
    path = config_dir / "source_aliases.csv"
    if not path.exists():
        return {}
    aliases = {}
    for row in read_config_csv(path):
        aliases[row["Config Source CSV"]] = row["Canonical Source CSV"]
    return aliases


def canonical_source(value: str, aliases: dict[str, str]) -> str:
    return aliases.get(value, value)


def load_boundaries(config_dir: Path, aliases: dict[str, str]) -> dict[tuple[int, int, str], list[BoundaryRecord]]:
    groups: dict[tuple[int, int, str], list[BoundaryRecord]] = defaultdict(list)
    for row in read_config_csv(config_dir / "activity_boundaries.csv"):
        source = canonical_source(row["Source CSV"], aliases)
        record = BoundaryRecord(
            day=int(row["Day"]), table=int(row["Table"]), source_csv=source,
            segment=int(float(row["Segment"])), start_text=row["Start"], end_text=row["End"],
            start_seconds=timestamp_to_seconds(row["Start"]), end_seconds=timestamp_to_seconds(row["End"]),
            activity=row["Activity"], scheduled_slot=row["Scheduled Slot"], confidence=row["Confidence"],
            boundary_basis=row["Boundary Basis"], representative_cue=row["Representative Cue"], notes=row["Notes"],
        )
        groups[(record.day, record.table, record.source_csv)].append(record)
    for records in groups.values():
        records.sort(key=lambda record: (record.start_seconds, record.segment))
    return groups


def load_speakers(config_dir: Path, aliases: dict[str, str]) -> dict[tuple[int, int, str, str], SpeakerRecord]:
    mapping: dict[tuple[int, int, str, str], SpeakerRecord] = {}
    for row in read_config_csv(config_dir / "speaker_role_map.csv"):
        source = canonical_source(row["Source CSV"], aliases)
        record = SpeakerRecord(
            day=int(row["Day"]), table=int(row["Table"]), source_csv=source,
            original_speaker=speaker_display(row["Original Speaker"]), assigned_case_id=row["Assigned Case ID"],
            role=row["Role"], confidence=row["Confidence"], basis=row["Basis"],
            turns=row["Turns"], words=row["Words"],
        )
        mapping[(record.day, record.table, record.source_csv, record.original_speaker.lower())] = record
    return mapping


def validate_config(
    inventory: Sequence[InventoryRecord],
    boundaries: dict[tuple[int, int, str], list[BoundaryRecord]],
    speakers: dict[tuple[int, int, str, str], SpeakerRecord],
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    inventory_keys = {(r.day, r.table, r.source_csv) for r in inventory}
    for key in sorted(inventory_keys):
        records = boundaries.get(key, [])
        if not records:
            issues.append({"severity": "error", "type": "missing_boundaries", "key": key})
            continue
        previous_end = records[0].start_seconds
        for record in records:
            if record.start_seconds < previous_end - 1e-6:
                issues.append({"severity": "error", "type": "boundary_overlap", "key": key, "segment": record.segment})
            elif record.start_seconds > previous_end + 1e-6:
                issues.append({"severity": "warning", "type": "boundary_gap", "key": key, "gap_seconds": record.start_seconds - previous_end})
            if record.end_seconds <= record.start_seconds:
                issues.append({"severity": "error", "type": "invalid_boundary", "key": key, "segment": record.segment})
            previous_end = record.end_seconds
    boundary_extra = sorted(set(boundaries) - inventory_keys)
    if boundary_extra:
        issues.append({"severity": "warning", "type": "extra_boundary_sources", "keys": boundary_extra})
    speaker_sources = {(d, t, s) for d, t, s, _ in speakers}
    for key in sorted(inventory_keys - speaker_sources):
        issues.append({"severity": "warning", "type": "missing_speaker_map_source", "key": key})
    return {
        "inventory_sources": len(inventory),
        "boundary_segments": sum(len(v) for v in boundaries.values()),
        "speaker_mappings": len(speakers),
        "issues": issues,
        "error_count": sum(1 for item in issues if item["severity"] == "error"),
        "warning_count": sum(1 for item in issues if item["severity"] == "warning"),
    }


def discover_files(input_dir: Path) -> tuple[dict[str, list[Path]], dict[str, list[Path]]]:
    by_lower: dict[str, list[Path]] = defaultdict(list)
    by_normalized: dict[str, list[Path]] = defaultdict(list)
    for path in input_dir.rglob("*.csv"):
        by_lower[path.name.lower()].append(path)
        by_normalized[normalized_source_name(path.name)].append(path)
    return by_lower, by_normalized


def locate_source(source_name: str, by_lower: dict[str, list[Path]], by_normalized: dict[str, list[Path]]) -> tuple[Path | None, str]:
    exact = by_lower.get(source_name.lower(), [])
    if len(exact) == 1:
        return exact[0], "exact"
    if len(exact) > 1:
        raise RuntimeError(f"Multiple files match {source_name!r}: {exact}")
    fuzzy = by_normalized.get(normalized_source_name(source_name), [])
    if len(fuzzy) == 1:
        return fuzzy[0], "normalized-name"
    if len(fuzzy) > 1:
        raise RuntimeError(f"Multiple normalized files match {source_name!r}: {fuzzy}")
    return None, "missing"


def find_boundary(records: Sequence[BoundaryRecord], seconds: float) -> BoundaryRecord | None:
    for index, record in enumerate(records):
        final = index == len(records) - 1
        if record.start_seconds <= seconds < record.end_seconds or (final and math.isclose(seconds, record.end_seconds, abs_tol=0.001)):
            return record
    return None


def write_csv(path: Path, rows: Sequence[dict[str, Any]], fieldnames: Sequence[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def add_doc_paragraph(document: Document, text: str, bold: bool = False, italic: bool = False) -> None:
    paragraph = document.add_paragraph()
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.name = "Aptos"
    run.font.size = Pt(9.5)


def write_merged_documents(output_dir: Path, canonical_rows: Sequence[dict[str, Any]], inventory: Sequence[InventoryRecord]) -> list[dict[str, Any]]:
    rows_by_group: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    inventory_by_group: dict[tuple[int, int], list[InventoryRecord]] = defaultdict(list)
    for row in canonical_rows:
        rows_by_group[(int(row["day"]), int(row["table"]))].append(row)
    for record in inventory:
        inventory_by_group[(record.day, record.table)].append(record)

    manifest: list[dict[str, Any]] = []
    doc_dir = output_dir / "merged_word_transcripts"
    doc_dir.mkdir(parents=True, exist_ok=True)

    for (day, table), source_records in sorted(inventory_by_group.items()):
        day_dir = doc_dir / f"Day {day}"
        day_dir.mkdir(parents=True, exist_ok=True)
        document = Document()
        title = document.add_heading(f"Day {day}, Table {table}: Complete Merged Transcript", level=0)
        title.runs[0].font.name = "Aptos Display"
        add_doc_paragraph(
            document,
            "Merged from de-identified per-clip CSV transcripts. Timestamps restart with each source recording. "
            "All source rows are retained; repeated whole-room speech has not been deduplicated in this document.",
            italic=True,
        )
        group_rows = rows_by_group.get((day, table), [])
        by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in group_rows:
            by_source[row["source_csv"]].append(row)

        total_sources = len(source_records)
        for source_number, source_record in enumerate(source_records, start=1):
            add_doc_paragraph(
                document,
                f"BEGINNING OF RECORDING {source_number} OF {total_sources}: {source_record.source_csv}",
                bold=True,
            )
            current_activity = None
            source_rows = sorted(by_source.get(source_record.source_csv, []), key=lambda row: int(row["source_row"]))
            if not source_rows:
                add_doc_paragraph(document, "[SOURCE FILE NOT AVAILABLE OR CONTAINED NO DATA ROWS]", italic=True)
            for row in source_rows:
                if row["activity"] != current_activity:
                    current_activity = row["activity"]
                    add_doc_paragraph(document, f">>> ACTIVITY START: {current_activity}", bold=True)
                    add_doc_paragraph(
                        document,
                        f">>> ACTIVITY BOUNDARY: {row['activity_start']} to {row['activity_end']} | "
                        f"confidence: {row['boundary_confidence']} | basis: {row['boundary_basis']}",
                        italic=True,
                    )
                label = row["assigned_case_id"] or row["role"] or "Unmapped"
                confidence = row["role_confidence"] or "Unknown"
                line = f"{row['timestamp']} {row['original_speaker']} [{label}; {confidence}] {row['text']}"
                add_doc_paragraph(document, line)
            add_doc_paragraph(document, f"END OF RECORDING {source_number} OF {total_sources}: {source_record.source_csv}", bold=True)

        filename = f"Day{day}_Table{table:02d}_Full_Merged_All_Instructions.docx"
        path = day_dir / filename
        document.save(path)
        manifest.append({"day": day, "table": table, "file": str(path), "sources": total_sources, "utterances": len(group_rows)})
    return manifest


def main() -> int:
    args = parse_args()
    config_dir = args.config_dir.resolve()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    aliases = load_aliases(config_dir)
    inventory = load_inventory(config_dir)
    boundaries = load_boundaries(config_dir, aliases)
    speakers = load_speakers(config_dir, aliases)
    config_report = validate_config(inventory, boundaries, speakers)
    (output_dir / "config_validation.json").write_text(json.dumps(config_report, indent=2, default=str), encoding="utf-8")

    if args.validate_config_only:
        print(json.dumps(config_report, indent=2, default=str))
        return 1 if config_report["error_count"] else 0

    if args.input_dir is None:
        raise SystemExit("input_dir is required unless --validate-config-only is used.")
    input_dir = args.input_dir.resolve()
    if not input_dir.exists():
        raise FileNotFoundError(input_dir)

    by_lower, by_normalized = discover_files(input_dir)
    canonical_rows: list[dict[str, Any]] = []
    source_audit: list[dict[str, Any]] = []
    unmapped_rows: list[dict[str, Any]] = []
    utterance_counter = 0

    for inventory_record in inventory:
        source = inventory_record.source_csv
        key = (inventory_record.day, inventory_record.table, source)
        source_path, match_method = locate_source(source, by_lower, by_normalized)
        if source_path is None:
            source_audit.append({
                "day": inventory_record.day, "table": inventory_record.table, "source_csv": source,
                "status": "missing", "match_method": match_method, "expected_rows": inventory_record.expected_rows,
                "actual_rows": 0, "row_difference": -inventory_record.expected_rows,
                "activity_unmapped": 0, "speaker_unmapped": 0, "encoding": "", "path": "",
            })
            if args.strict:
                raise FileNotFoundError(f"Expected transcript CSV not found: {source}")
            continue

        headers, rows, encoding = read_csv_rows(source_path)
        timestamp_col = choose_column(headers, args.timestamp_column, TIME_COLUMN_CANDIDATES, "timestamp")
        speaker_col = choose_column(headers, args.speaker_column, SPEAKER_COLUMN_CANDIDATES, "speaker")
        text_col = choose_column(headers, args.text_column, TEXT_COLUMN_CANDIDATES, "text")
        end_col = optional_column(headers, args.end_column, END_COLUMN_CANDIDATES)
        expected_last_seconds = timestamp_to_seconds(inventory_record.last_timestamp)
        numeric_scale = infer_numeric_scale([row.get(timestamp_col, "") for row in rows], expected_last_seconds, args.numeric_time_unit)
        boundary_records = boundaries.get(key, [])
        activity_unmapped = 0
        speaker_unmapped = 0
        actual_seconds: list[float] = []

        for source_row_number, row in enumerate(rows, start=1):
            utterance_counter += 1
            raw_timestamp = row.get(timestamp_col, "")
            try:
                seconds = parse_row_seconds(raw_timestamp, numeric_scale)
                timestamp = seconds_to_timestamp(seconds)
                actual_seconds.append(seconds)
            except Exception as exc:
                seconds = float("nan")
                timestamp = clean(raw_timestamp)
                boundary = None
                activity_unmapped += 1
                unmapped_rows.append({
                    "utterance_id": f"U{utterance_counter:08d}", "day": inventory_record.day,
                    "table": inventory_record.table, "source_csv": source, "source_row": source_row_number,
                    "issue": "timestamp_parse_error", "detail": str(exc), "raw_timestamp": raw_timestamp,
                })
            else:
                boundary = find_boundary(boundary_records, seconds)
                if boundary is None:
                    activity_unmapped += 1
                    unmapped_rows.append({
                        "utterance_id": f"U{utterance_counter:08d}", "day": inventory_record.day,
                        "table": inventory_record.table, "source_csv": source, "source_row": source_row_number,
                        "issue": "activity_unmapped", "detail": "No boundary contained timestamp", "raw_timestamp": raw_timestamp,
                    })

            original_speaker = speaker_display(row.get(speaker_col, ""))
            speaker_record = speakers.get((inventory_record.day, inventory_record.table, source, original_speaker.lower()))
            if speaker_record is None:
                speaker_unmapped += 1
                unmapped_rows.append({
                    "utterance_id": f"U{utterance_counter:08d}", "day": inventory_record.day,
                    "table": inventory_record.table, "source_csv": source, "source_row": source_row_number,
                    "issue": "speaker_unmapped", "detail": original_speaker, "raw_timestamp": raw_timestamp,
                })

            end_seconds = ""
            end_timestamp = ""
            if end_col and clean(row.get(end_col, "")):
                try:
                    end_numeric = parse_row_seconds(row[end_col], numeric_scale)
                    end_seconds = f"{end_numeric:.3f}"
                    end_timestamp = seconds_to_timestamp(end_numeric)
                except Exception:
                    end_timestamp = clean(row.get(end_col, ""))

            canonical_rows.append({
                "utterance_id": f"U{utterance_counter:08d}",
                "day": inventory_record.day,
                "table": inventory_record.table,
                "source_order": inventory_record.source_order,
                "source_csv": source,
                "source_path": str(source_path),
                "source_row": source_row_number,
                "timestamp": timestamp,
                "timestamp_seconds": "" if not math.isfinite(seconds) else f"{seconds:.3f}",
                "end_timestamp": end_timestamp,
                "end_seconds": end_seconds,
                "original_speaker": original_speaker,
                "assigned_case_id": speaker_record.assigned_case_id if speaker_record else "Unmapped",
                "role": speaker_record.role if speaker_record else "Unknown",
                "role_confidence": speaker_record.confidence if speaker_record else "Unknown",
                "role_basis": speaker_record.basis if speaker_record else "No source-specific mapping found",
                "activity_segment": boundary.segment if boundary else "",
                "activity": boundary.activity if boundary else "Unmapped / Review Required",
                "activity_start": boundary.start_text if boundary else "",
                "activity_end": boundary.end_text if boundary else "",
                "activity_start_seconds": f"{boundary.start_seconds:.3f}" if boundary else "",
                "activity_end_seconds": f"{boundary.end_seconds:.3f}" if boundary else "",
                "activity_relative_seconds": f"{seconds - boundary.start_seconds:.3f}" if boundary and math.isfinite(seconds) else "",
                "scheduled_slot": boundary.scheduled_slot if boundary else "",
                "boundary_confidence": boundary.confidence if boundary else "Unknown",
                "boundary_basis": boundary.boundary_basis if boundary else "No matching boundary",
                "boundary_notes": boundary.notes if boundary else "",
                "text": clean(row.get(text_col, "")),
                "raw_row_json": json.dumps(row, ensure_ascii=False, sort_keys=True),
            })

        actual_rows = len(rows)
        row_difference = actual_rows - inventory_record.expected_rows
        source_audit.append({
            "day": inventory_record.day, "table": inventory_record.table, "source_csv": source,
            "status": "found", "match_method": match_method, "expected_rows": inventory_record.expected_rows,
            "actual_rows": actual_rows, "row_difference": row_difference,
            "expected_first_timestamp": inventory_record.first_timestamp,
            "actual_first_timestamp": seconds_to_timestamp(min(actual_seconds)) if actual_seconds else "",
            "expected_last_timestamp": inventory_record.last_timestamp,
            "actual_last_timestamp": seconds_to_timestamp(max(actual_seconds)) if actual_seconds else "",
            "activity_unmapped": activity_unmapped, "speaker_unmapped": speaker_unmapped,
            "encoding": encoding, "timestamp_column": timestamp_col, "speaker_column": speaker_col,
            "text_column": text_col, "end_column": end_col or "", "numeric_time_scale": numeric_scale,
            "path": str(source_path),
        })
        if args.strict and row_difference != 0:
            raise RuntimeError(f"Row-count mismatch for {source}: expected {inventory_record.expected_rows}, found {actual_rows}")
        if args.strict and (activity_unmapped or speaker_unmapped):
            raise RuntimeError(f"Unmapped rows in {source}: activity={activity_unmapped}, speaker={speaker_unmapped}")

    canonical_fields = [
        "utterance_id", "day", "table", "source_order", "source_csv", "source_path", "source_row",
        "timestamp", "timestamp_seconds", "end_timestamp", "end_seconds", "original_speaker",
        "assigned_case_id", "role", "role_confidence", "role_basis", "activity_segment", "activity",
        "activity_start", "activity_end", "activity_start_seconds", "activity_end_seconds",
        "activity_relative_seconds", "scheduled_slot", "boundary_confidence", "boundary_basis",
        "boundary_notes", "text", "raw_row_json",
    ]
    write_csv(output_dir / "canonical_utterances_all_rows.csv", canonical_rows, canonical_fields)
    write_csv(output_dir / "source_merge_audit.csv", source_audit)
    write_csv(output_dir / "unmapped_or_review_rows.csv", unmapped_rows, [
        "utterance_id", "day", "table", "source_csv", "source_row", "issue", "detail", "raw_timestamp"
    ])

    document_manifest: list[dict[str, Any]] = []
    if not args.no_docx:
        document_manifest = write_merged_documents(output_dir, canonical_rows, inventory)
        write_csv(output_dir / "merged_document_manifest.csv", document_manifest)

    summary = {
        "input_dir": str(input_dir),
        "config_dir": str(config_dir),
        "output_dir": str(output_dir),
        "inventory_sources": len(inventory),
        "sources_found": sum(1 for row in source_audit if row["status"] == "found"),
        "sources_missing": sum(1 for row in source_audit if row["status"] == "missing"),
        "expected_source_rows": sum(record.expected_rows for record in inventory),
        "canonical_rows_written": len(canonical_rows),
        "row_count_mismatch_sources": sum(1 for row in source_audit if row.get("row_difference") not in (0, "0")),
        "activity_unmapped_rows": sum(int(row.get("activity_unmapped", 0)) for row in source_audit),
        "speaker_unmapped_rows": sum(int(row.get("speaker_unmapped", 0)) for row in source_audit),
        "merged_documents_written": len(document_manifest),
        "deduplication_performed": False,
        "config_validation": config_report,
    }
    (output_dir / "merge_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    print(json.dumps(summary, indent=2, default=str))

    if args.strict and (summary["sources_missing"] or summary["row_count_mismatch_sources"] or summary["activity_unmapped_rows"] or summary["speaker_unmapped_rows"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
