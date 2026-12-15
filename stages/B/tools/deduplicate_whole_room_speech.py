#!/usr/bin/env python3
"""
Whole-room duplicate review for merged transcripts.

When several table recorders capture the same whole-room speech (for example a
panel or a presentation), the same words appear in more than one recording.
This program finds these repeated captures and lists them for review. It runs
after transcript merging, which keeps every source row.

Candidate duplicates are identified from:

- same event day and activity;
- different table recorders by default;
- similar position relative to the reviewed activity start;
- exact or high text similarity;
- speaker/role context indicating a facilitator, panel, activity leader,
  shared/whole-room source, or the same utterance appearing on at least three
  table recorders.

Recommended workflow:
1. Run with ``--mode review`` to create candidate groups and a decision sheet.
2. Review every group against the merged transcripts/audio as needed.
3. Enter accept/reject decisions.
4. Run with ``--mode decisions --decisions <reviewed.csv>``.

``--mode conservative`` is available for testing. It removes only groups that
meet the script's strongest automatic criteria and retains all review groups.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from collections import defaultdict, deque
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable, Sequence


WHOLE_ROOM_HINTS = (
    "whole room", "whole-room", "whole group", "panel", "audience",
    "facilitator", "activity leader", "pi-facilitator", "pi/facilitator",
    "teacher activity leader", "sharedspeaker", "shared speaker",
)
CONFIDENCE_RANK = {
    "confirmed": 4,
    "strong": 4,
    "high": 3,
    "provisional": 2,
    "medium": 2,
    "low": 1,
    "unknown": 0,
    "": 0,
}


@dataclass
class Utterance:
    index: int
    row: dict[str, str]
    utterance_id: str
    day: str
    table: str
    source_csv: str
    source_row: int
    activity: str
    relative_seconds: float
    timestamp_seconds: float
    text: str
    normalized_text: str
    word_count: int
    role: str
    case_id: str
    confidence: str
    context_hint: bool


class UnionFind:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))
        self.rank = [0] * size

    def find(self, item: int) -> int:
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, first: int, second: int) -> None:
        root_a = self.find(first)
        root_b = self.find(second)
        if root_a == root_b:
            return
        if self.rank[root_a] < self.rank[root_b]:
            root_a, root_b = root_b, root_a
        self.parent[root_b] = root_a
        if self.rank[root_a] == self.rank[root_b]:
            self.rank[root_a] += 1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Identify and apply reviewed whole-room duplicate decisions.")
    parser.add_argument("input_csv", type=Path, help="canonical_utterances_all_rows.csv from the merge script")
    parser.add_argument("--output-dir", type=Path, default=Path("deduplication_output"))
    parser.add_argument("--mode", choices=("review", "conservative", "decisions"), default="review")
    parser.add_argument("--decisions", type=Path, default=None, help="Reviewed decisions CSV for --mode decisions")
    parser.add_argument("--time-window", type=float, default=20.0, help="Maximum activity-relative separation in seconds")
    parser.add_argument("--similarity", type=float, default=0.90, help="Minimum normalized text similarity")
    parser.add_argument("--exact-time-window", type=float, default=12.0)
    parser.add_argument("--min-words", type=int, default=6)
    parser.add_argument("--min-characters", type=int, default=25)
    parser.add_argument("--include-same-table", action="store_true", help="Also flag cross-source duplicates within one table; never auto-accepted solely for this reason")
    return parser.parse_args()


def clean(value: Any) -> str:
    return "" if value is None else str(value).strip()


def parse_float(value: str) -> float:
    try:
        return float(clean(value))
    except (TypeError, ValueError):
        return float("nan")


def normalize_text(text: str) -> str:
    value = text.lower()
    value = re.sub(r"<\s*(person|location|organization|email|phone)[^>]*>", r"<\1>", value)
    value = value.replace("’", "'").replace("–", "-").replace("—", "-")
    value = re.sub(r"\b(uh+|um+|erm+|mm+|mhm+)\b", " ", value)
    value = re.sub(r"[^a-z0-9<>']+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def broad_context_hint(row: dict[str, str]) -> bool:
    context = " ".join((
        clean(row.get("role", "")),
        clean(row.get("assigned_case_id", "")),
        clean(row.get("role_basis", "")),
        clean(row.get("original_speaker", "")),
    )).lower()
    return any(hint in context for hint in WHOLE_ROOM_HINTS)


def read_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        rows = [{clean(k): clean(v) for k, v in row.items() if k is not None} for row in reader]
    return headers, rows


def write_rows(path: Path, rows: Sequence[dict[str, Any]], fieldnames: Sequence[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def build_utterances(rows: Sequence[dict[str, str]]) -> list[Utterance]:
    utterances: list[Utterance] = []
    for index, row in enumerate(rows):
        text = clean(row.get("text", ""))
        normalized = normalize_text(text)
        relative = parse_float(row.get("activity_relative_seconds", ""))
        timestamp = parse_float(row.get("timestamp_seconds", ""))
        if not math.isfinite(relative):
            activity_start = parse_float(row.get("activity_start_seconds", ""))
            if math.isfinite(timestamp) and math.isfinite(activity_start):
                relative = timestamp - activity_start
        utterances.append(Utterance(
            index=index,
            row=row,
            utterance_id=clean(row.get("utterance_id", "")) or f"ROW{index + 1:08d}",
            day=clean(row.get("day", "")),
            table=clean(row.get("table", "")),
            source_csv=clean(row.get("source_csv", "")),
            source_row=int(float(clean(row.get("source_row", "0")) or 0)),
            activity=clean(row.get("activity", "")),
            relative_seconds=relative,
            timestamp_seconds=timestamp,
            text=text,
            normalized_text=normalized,
            word_count=len(normalized.split()),
            role=clean(row.get("role", "")),
            case_id=clean(row.get("assigned_case_id", "")),
            confidence=clean(row.get("role_confidence", "")),
            context_hint=broad_context_hint(row),
        ))
    return utterances


def text_similarity(first: Utterance, second: Utterance) -> float:
    if first.normalized_text == second.normalized_text:
        return 1.0
    len_a = len(first.normalized_text)
    len_b = len(second.normalized_text)
    if not len_a or not len_b:
        return 0.0
    if min(len_a, len_b) / max(len_a, len_b) < 0.60:
        return 0.0
    return SequenceMatcher(None, first.normalized_text, second.normalized_text, autojunk=False).ratio()


def candidate_eligible(utterance: Utterance, min_words: int, min_characters: int) -> bool:
    if utterance.word_count < min_words or len(utterance.normalized_text) < min_characters:
        return False
    if not utterance.day or not utterance.activity:
        return False
    if utterance.activity.lower().startswith("unmapped"):
        return False
    return math.isfinite(utterance.relative_seconds)


def create_candidate_pairs(
    utterances: Sequence[Utterance],
    time_window: float,
    similarity_threshold: float,
    min_words: int,
    min_characters: int,
    include_same_table: bool,
) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[Utterance]] = defaultdict(list)
    for utterance in utterances:
        if candidate_eligible(utterance, min_words, min_characters):
            grouped[(utterance.day, utterance.activity)].append(utterance)

    pairs: list[dict[str, Any]] = []
    for (day, activity), group in grouped.items():
        group.sort(key=lambda item: item.relative_seconds)
        left = 0
        for right, current in enumerate(group):
            while current.relative_seconds - group[left].relative_seconds > time_window:
                left += 1
            for other_index in range(left, right):
                other = group[other_index]
                different_table = current.table != other.table
                different_source = current.source_csv != other.source_csv
                if not different_table:
                    if not include_same_table or not different_source:
                        continue
                score = text_similarity(current, other)
                if score < similarity_threshold:
                    continue
                exact = current.normalized_text == other.normalized_text
                time_difference = abs(current.relative_seconds - other.relative_seconds)
                pairs.append({
                    "first_index": other.index,
                    "second_index": current.index,
                    "day": day,
                    "activity": activity,
                    "first_id": other.utterance_id,
                    "second_id": current.utterance_id,
                    "first_table": other.table,
                    "second_table": current.table,
                    "first_source": other.source_csv,
                    "second_source": current.source_csv,
                    "time_difference_seconds": round(time_difference, 3),
                    "similarity": round(score, 6),
                    "exact_normalized_text": exact,
                    "first_context_hint": other.context_hint,
                    "second_context_hint": current.context_hint,
                })
    return pairs


def connected_groups(utterances: Sequence[Utterance], pairs: Sequence[dict[str, Any]]) -> list[list[int]]:
    union = UnionFind(len(utterances))
    involved: set[int] = set()
    for pair in pairs:
        first = int(pair["first_index"])
        second = int(pair["second_index"])
        union.union(first, second)
        involved.update((first, second))
    groups: dict[int, list[int]] = defaultdict(list)
    for index in sorted(involved):
        groups[union.find(index)].append(index)
    return sorted(groups.values(), key=lambda group: min(group))


def select_canonical(group: Sequence[Utterance]) -> Utterance:
    def key(item: Utterance) -> tuple[Any, ...]:
        confidence = CONFIDENCE_RANK.get(item.confidence.lower(), 0)
        return (
            1 if item.context_hint else 0,
            confidence,
            len(item.normalized_text),
            -int(item.table) if item.table.isdigit() else 0,
            -int(item.row.get("source_order", "0") or 0),
            -item.source_row,
        )
    return max(group, key=key)


def classify_group(
    group: Sequence[Utterance],
    pair_lookup: dict[frozenset[int], dict[str, Any]],
    exact_time_window: float,
) -> dict[str, Any]:
    similarities: list[float] = []
    time_differences: list[float] = []
    for i, first in enumerate(group):
        for second in group[i + 1:]:
            similarities.append(text_similarity(first, second))
            time_differences.append(abs(first.relative_seconds - second.relative_seconds))
    tables = sorted({item.table for item in group})
    sources = sorted({item.source_csv for item in group})
    min_similarity = min(similarities) if similarities else 0.0
    max_time_difference = max(time_differences) if time_differences else 0.0
    all_same_text = len({item.normalized_text for item in group}) == 1
    context_count = sum(item.context_hint for item in group)
    all_context = context_count == len(group)
    table_count = len(tables)
    one_member_per_table = table_count == len(group)

    auto_accept = False
    rationale = "Requires human review."
    if one_member_per_table and table_count >= 2 and all_same_text and max_time_difference <= exact_time_window:
        auto_accept = True
        rationale = "Exact normalized speech on different table recorders within the strict activity-relative time window."
    elif one_member_per_table and table_count >= 3 and min_similarity >= 0.92 and max_time_difference <= 20.0:
        auto_accept = True
        rationale = "Near-identical speech captured by at least three table recorders at the same activity-relative time."
    elif one_member_per_table and table_count >= 2 and all_context and min_similarity >= 0.95 and max_time_difference <= 20.0:
        auto_accept = True
        rationale = "Near-identical speech with whole-room/facilitator context on different table recorders."

    return {
        "table_count": table_count,
        "one_member_per_table": one_member_per_table,
        "tables": "|".join(tables),
        "source_count": len(sources),
        "sources": "|".join(sources),
        "member_count": len(group),
        "context_hint_count": context_count,
        "all_context_hints": all_context,
        "all_exact_normalized_text": all_same_text,
        "minimum_pair_similarity": round(min_similarity, 6),
        "maximum_time_difference_seconds": round(max_time_difference, 3),
        "recommendation": "auto_accept" if auto_accept else "review",
        "automated_rationale": rationale,
    }


def load_decisions(path: Path | None) -> dict[str, dict[str, str]]:
    if path is None:
        return {}
    _, rows = read_rows(path)
    decisions = {}
    for row in rows:
        group_id = clean(row.get("duplicate_group_id", ""))
        if group_id:
            decisions[group_id] = row
    return decisions


def decision_value(row: dict[str, str] | None) -> str:
    if row is None:
        return ""
    return clean(row.get("decision", "")).lower()


def main() -> int:
    args = parse_args()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    headers, rows = read_rows(args.input_csv.resolve())
    utterances = build_utterances(rows)

    pairs = create_candidate_pairs(
        utterances,
        time_window=args.time_window,
        similarity_threshold=args.similarity,
        min_words=args.min_words,
        min_characters=args.min_characters,
        include_same_table=args.include_same_table,
    )
    pair_lookup = {frozenset((int(pair["first_index"]), int(pair["second_index"]))): pair for pair in pairs}
    raw_groups = connected_groups(utterances, pairs)
    groups: list[dict[str, Any]] = []
    member_rows: list[dict[str, Any]] = []
    decisions_template: list[dict[str, Any]] = []
    row_membership: dict[int, tuple[str, str]] = {}

    for number, member_indices in enumerate(raw_groups, start=1):
        members = [utterances[index] for index in member_indices]
        canonical = select_canonical(members)
        group_id = f"DUP{number:05d}"
        metrics = classify_group(members, pair_lookup, args.exact_time_window)
        group_row = {
            "duplicate_group_id": group_id,
            "day": members[0].day,
            "activity": members[0].activity,
            "canonical_utterance_id": canonical.utterance_id,
            **metrics,
        }
        groups.append(group_row)
        decisions_template.append({
            "duplicate_group_id": group_id,
            "decision": "",
            "canonical_utterance_id": canonical.utterance_id,
            "reviewer": "",
            "review_date": "",
            "notes": "",
            "automated_recommendation": metrics["recommendation"],
            "automated_rationale": metrics["automated_rationale"],
        })
        for member in members:
            status = "canonical_candidate" if member.index == canonical.index else "duplicate_candidate"
            row_membership[member.index] = (group_id, status)
            member_rows.append({
                "duplicate_group_id": group_id,
                "candidate_status": status,
                "canonical_utterance_id": canonical.utterance_id,
                "utterance_id": member.utterance_id,
                "day": member.day,
                "table": member.table,
                "source_csv": member.source_csv,
                "source_row": member.source_row,
                "activity": member.activity,
                "activity_relative_seconds": member.relative_seconds,
                "timestamp_seconds": member.timestamp_seconds,
                "timestamp": member.row.get("timestamp", ""),
                "original_speaker": member.row.get("original_speaker", ""),
                "assigned_case_id": member.case_id,
                "role": member.role,
                "role_confidence": member.confidence,
                "whole_room_context_hint": member.context_hint,
                "text": member.text,
                "normalized_text_sha256": hashlib.sha256(member.normalized_text.encode("utf-8")).hexdigest(),
                "recommendation": metrics["recommendation"],
            })

    write_rows(output_dir / "duplicate_pair_evidence.csv", pairs)
    write_rows(output_dir / "duplicate_groups.csv", groups)
    write_rows(output_dir / "duplicate_group_members.csv", member_rows)
    write_rows(output_dir / "duplicate_decisions_template.csv", decisions_template, [
        "duplicate_group_id", "decision", "canonical_utterance_id", "reviewer", "review_date", "notes",
        "automated_recommendation", "automated_rationale",
    ])

    reviewed_decisions = load_decisions(args.decisions)
    if args.mode == "decisions" and args.decisions is None:
        raise SystemExit("--decisions is required when --mode decisions is used.")

    accepted_groups: set[str] = set()
    rejected_groups: set[str] = set()
    deferred_groups: set[str] = set()
    group_by_id = {row["duplicate_group_id"]: row for row in groups}
    for group_id, group in group_by_id.items():
        if args.mode == "conservative":
            if group["recommendation"] == "auto_accept":
                accepted_groups.add(group_id)
            else:
                deferred_groups.add(group_id)
        elif args.mode == "decisions":
            decision = decision_value(reviewed_decisions.get(group_id))
            if decision in {"accept", "accepted", "duplicate", "remove"}:
                accepted_groups.add(group_id)
            elif decision in {"reject", "rejected", "not duplicate", "keep"}:
                rejected_groups.add(group_id)
            else:
                deferred_groups.add(group_id)
        else:
            deferred_groups.add(group_id)

    canonical_by_group = {row["duplicate_group_id"]: row["canonical_utterance_id"] for row in groups}
    if args.mode == "decisions":
        members_by_group = defaultdict(set)
        for member in member_rows:
            members_by_group[member["duplicate_group_id"]].add(member["utterance_id"])
        for group_id, decision_row in reviewed_decisions.items():
            requested = clean(decision_row.get("canonical_utterance_id", ""))
            if requested and requested in members_by_group.get(group_id, set()):
                canonical_by_group[group_id] = requested
    all_rows_with_status: list[dict[str, Any]] = []
    retained_rows: list[dict[str, Any]] = []
    removed_rows: list[dict[str, Any]] = []

    for index, row in enumerate(rows):
        membership = row_membership.get(index)
        enriched = dict(row)
        if membership is None:
            enriched.update({
                "duplicate_group_id": "", "dedup_status": "not_candidate", "canonical_utterance_id": "",
                "dedup_mode": args.mode,
            })
            retained_rows.append(enriched)
        else:
            group_id, candidate_status = membership
            canonical_id = canonical_by_group[group_id]
            if group_id in accepted_groups:
                if clean(row.get("utterance_id", "")) == canonical_id:
                    status = "retained_canonical"
                    retained_rows.append({**enriched, "duplicate_group_id": group_id, "dedup_status": status,
                                          "canonical_utterance_id": canonical_id, "dedup_mode": args.mode})
                else:
                    status = "removed_duplicate"
                    removed_rows.append({**enriched, "duplicate_group_id": group_id, "dedup_status": status,
                                         "canonical_utterance_id": canonical_id, "dedup_mode": args.mode})
            elif group_id in rejected_groups:
                status = "retained_rejected_candidate"
                retained_rows.append({**enriched, "duplicate_group_id": group_id, "dedup_status": status,
                                      "canonical_utterance_id": canonical_id, "dedup_mode": args.mode})
            else:
                status = "retained_pending_review"
                retained_rows.append({**enriched, "duplicate_group_id": group_id, "dedup_status": status,
                                      "canonical_utterance_id": canonical_id, "dedup_mode": args.mode})
            enriched.update({
                "duplicate_group_id": group_id,
                "dedup_status": status,
                "canonical_utterance_id": canonical_id,
                "dedup_mode": args.mode,
            })
        all_rows_with_status.append(enriched)

    output_fields = list(headers) + [
        field for field in ("duplicate_group_id", "dedup_status", "canonical_utterance_id", "dedup_mode")
        if field not in headers
    ]
    write_rows(output_dir / "canonical_utterances_with_dedup_status.csv", all_rows_with_status, output_fields)
    write_rows(output_dir / "canonical_utterances_deduplicated.csv", retained_rows, output_fields)
    write_rows(output_dir / "removed_duplicate_utterances.csv", removed_rows, output_fields)

    summary = {
        "mode": args.mode,
        "input_rows": len(rows),
        "candidate_pairs": len(pairs),
        "candidate_groups": len(groups),
        "auto_accept_recommendations": sum(1 for row in groups if row["recommendation"] == "auto_accept"),
        "accepted_groups_applied": len(accepted_groups),
        "rejected_groups": len(rejected_groups),
        "pending_review_groups": len(deferred_groups),
        "retained_rows": len(retained_rows),
        "removed_rows": len(removed_rows),
        "parameters": {
            "time_window_seconds": args.time_window,
            "similarity_threshold": args.similarity,
            "exact_time_window_seconds": args.exact_time_window,
            "minimum_words": args.min_words,
            "minimum_characters": args.min_characters,
            "include_same_table": args.include_same_table,
        },
        "interpretation": (
            "Candidate groups are retrieval decisions, not proof of duplicate content. "
            "The decisions mode with human-reviewed decisions is recommended for the final corpus."
        ),
    }
    (output_dir / "deduplication_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
