#!/usr/bin/env python3
"""
deidentify_transcript_corpus_publication_ready_v3.py

Transcript de-identification with Presidio, table-scoped forced redactions,
transcription corrections, and an allow-list.

Core behavior
-------------
1. Reads the SOURCE input lists directly. No derived UTF-8 corrections file or
   pre-globalized redact list is required.
2. Applies transcription corrections in ONE PASS against the original cell.
   Replacement text is never reprocessed by another correction rule.
3. Detects conflicting correction rules before processing.
4. Converts unambiguous attending-participant aliases with a home table to
   stable global canonical IDs, e.g. T1_MD-1. Participant IDs intentionally
   assigned without a home table (for example mentioned-only people) are kept
   exactly as supplied, e.g. DS-100, and apply globally.
5. Automatically detects shared/ambiguous participant aliases. Ambiguous terms
   with resolvable home tables remain table-specific rather than being forced
   to one global identity.
6. Uses table-scoped custom Presidio recognizers for force-redact terms.
7. Gives force-redact matches priority over allow-list matches and generic
   Presidio detections.
8. Protects allow-listed PHRASES by span: if Presidio detects only part of an
   allowed phrase, that contained detection is suppressed.
9. Preserves LOCATION and NRP entities by not requesting them from Presidio.
10. Produces de-identification, correction, role, provenance, and privacy-audit
    outputs suitable for reproducible research workflows.
11. Performs a post-run generic-PERSON/participant-alias audit and a plaintext
    force-redact leak audit.

IMPORTANT PRIVACY NOTE
----------------------
The source redact list, de-identification review log, generic-PERSON audit files,
and optional sensitive mapping can contain identifying text. They are local
research-control files and should NOT be included in a public repository or
manuscript supplement unless separately reviewed and appropriately redacted.

Expected source input schemas
-----------------------------
Corrections CSV:
    incorrect, correct

Redact CSV:
    term, entity_type, table

For participant rows, entity_type is normally one of:
    HS-<n>, DS-<n>, MD-<n>, Teacher-<n>

Attending participants normally have their home table in `table`; the script
then produces a stable canonical ID such as T1_MD-1. A participant ID that was
intentionally assigned with a blank table (for example a mentioned-only person
who was not seated at an event table) is preserved exactly as supplied and is
used globally, e.g. DS-100 -> <DS-100>. A blank table means universal scope,
not missing participant data.

The default participant role prefixes can be changed with
--participant-role-prefixes.

Nonparticipant force-redact entity types such as School-2 are also preserved as
provided. A blank table applies the term to all tables.

Allow CSV:
    term

Example
-------
python deidentify_transcript_corpus_publication_ready_v2.py \
    raw_transcripts \
    DEIDENTIFIED_OUTPUT \
    --corrections inputs/corrections.csv \
    --force-redact inputs/redact_list.csv \
    --allow-list inputs/allow_list.csv \
    --expected-file-count 42

Dependencies
------------
    pandas
    presidio-analyzer
    spaCy model required by the installed Presidio configuration
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Pattern as RePattern, Sequence, Set, Tuple

import pandas as pd
from presidio_analyzer import (
    AnalyzerEngine,
    Pattern,
    PatternRecognizer,
    RecognizerRegistry,
)


SCRIPT_VERSION = "1.1.0-hs0-overrides"
OUTPUT_ENCODING = "utf-8-sig"
UNIVERSAL_TABLE_KEY = "__ALL_TABLES__"

DEFAULT_TEXT_COLUMN_CANDIDATES = [
    "text",
    "transcript",
    "utterance",
    "content",
    "sentence",
    "speaker_text",
    "transcript_text",
    "display_text",
    "message",
]

# LOCATION and NRP are intentionally omitted/preserved.
BASE_ENTITIES = [
    "PERSON",
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "US_SSN",
    "US_DRIVER_LICENSE",
    "US_PASSPORT",
    "US_BANK_NUMBER",
    "CREDIT_CARD",
    "IP_ADDRESS",
    "URL",
    "MEDICAL_LICENSE",
]

GENERIC_ROLE_CODE_RE = re.compile(r"^[A-Za-z]+-\d+$")
GENERIC_CANONICAL_ROLE_CODE_RE = re.compile(r"^T\d+_[A-Za-z]+-\d+$", re.IGNORECASE)
TABLE_DIR_RE = re.compile(r"Table\s*0*(\d+)", flags=re.IGNORECASE)
DAY_DIR_RE = re.compile(r"Day\s*0*(\d+)", flags=re.IGNORECASE)
TABLE_LETTER_RE = re.compile(r"table\s*0*(\d+)\s*([a-c])?", flags=re.IGNORECASE)
CLIP_KEYWORD_RE = re.compile(r"clip\s*0*(\d+)", flags=re.IGNORECASE)
HYPHEN_CLIP_RE = re.compile(r"table\s*0*\d+\s*-\s*0*(\d+)", flags=re.IGNORECASE)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "De-identify transcript CSVs with single-pass corrections, "
            "global participant IDs, phrase-aware allow-list protection, "
            "and built-in privacy audits."
        )
    )
    parser.add_argument("input_folder", type=Path)
    parser.add_argument("output_folder", type=Path)
    parser.add_argument(
        "--corrections",
        type=Path,
        required=True,
        help="Source transcription-corrections CSV: incorrect, correct.",
    )
    parser.add_argument(
        "--force-redact",
        type=Path,
        required=True,
        help="Source redact CSV: term, entity_type, table.",
    )
    parser.add_argument(
        "--allow-list",
        type=Path,
        required=True,
        help="Source allow-list CSV with required column: term.",
    )
    parser.add_argument(
        "--role-overrides",
        type=Path,
        default=None,
        help=(
            "Optional reviewed row-specific unresolved-role overrides CSV with "
            "columns source_file,row_number_csv,term,entity_type and optional occurrence. "
            "entity_type must be a role-0 code such as HS-0 or Teacher-0."
        ),
    )
    parser.add_argument(
        "--participant-role-prefixes",
        nargs="+",
        default=["HS", "DS", "MD", "Teacher"],
        help=(
            "Entity-type prefixes treated as participant roles and globalized "
            "when unambiguous. Default: HS DS MD Teacher."
        ),
    )
    parser.add_argument(
        "--text-columns",
        nargs="+",
        default=None,
        help="Exact transcript-text column name(s). Auto-detected if omitted.",
    )
    parser.add_argument("--score-threshold", type=float, default=0.45)
    parser.add_argument("--language", type=str, default="en")
    parser.add_argument(
        "--input-encoding",
        type=str,
        default="auto",
        help=(
            "Preferred CSV input encoding. Default 'auto' tries utf-8-sig, "
            "utf-8, cp1252, then latin-1."
        ),
    )
    parser.add_argument("--no-recursive", action="store_true")
    parser.add_argument(
        "--expected-file-count",
        type=int,
        default=None,
        help="Optional preflight check; processing stops if the count differs.",
    )
    parser.add_argument(
        "--fuzzy-threshold",
        type=float,
        default=0.82,
        help="Similarity threshold for post-run participant-alias audit.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Delete and recreate a nonempty output folder.",
    )
    parser.add_argument(
        "--save-sensitive-mapping",
        action="store_true",
        help=(
            "Write SENSITIVE_pseudonym_mapping.csv. Off by default because "
            "the file contains direct identifying text."
        ),
    )
    return parser.parse_args()


def normalize_text(value: object) -> str:
    return " ".join(str(value).strip().casefold().split())


def normalize_table(value: object) -> str:
    text = str(value).strip()
    if not text:
        return ""
    match = re.fullmatch(r"T?0*(\d+)", text, flags=re.IGNORECASE)
    return str(int(match.group(1))) if match else text


def unique_preserve_order(values: Iterable[str]) -> List[str]:
    seen: Set[str] = set()
    out: List[str] = []
    for value in values:
        key = normalize_text(value)
        if key and key not in seen:
            seen.add(key)
            out.append(str(value).strip())
    return out


def candidate_encodings(preferred: str) -> List[str]:
    defaults = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]
    if preferred and preferred.casefold() != "auto":
        return unique_preserve_order([preferred] + defaults)
    return defaults


def safe_read_csv(path: Path, preferred_encoding: str = "auto") -> pd.DataFrame:
    last_error: Optional[Exception] = None
    for encoding in candidate_encodings(preferred_encoding):
        try:
            return pd.read_csv(
                path,
                dtype=str,
                keep_default_na=False,
                encoding=encoding,
                on_bad_lines="warn",
            )
        except UnicodeDecodeError as exc:
            last_error = exc
    raise RuntimeError(f"Could not decode CSV {path}: {last_error}")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def natural_sort_key(path: Path) -> Tuple[object, ...]:
    day_match = re.search(r"Day\s*0*(\d+)", str(path), flags=re.IGNORECASE)
    day_num = int(day_match.group(1)) if day_match else 0

    name = path.name.lower()
    table_match = TABLE_LETTER_RE.search(name)
    table_num = int(table_match.group(1)) if table_match else 0
    session_letter = (table_match.group(2) or "") if table_match else ""

    clip_match = CLIP_KEYWORD_RE.search(name)
    if clip_match:
        clip_num = int(clip_match.group(1))
    else:
        hyphen_match = HYPHEN_CLIP_RE.search(name)
        clip_num = int(hyphen_match.group(1)) if hyphen_match else 0

    return (day_num, table_num, session_letter, clip_num, path.name.casefold())


def build_participant_regexes(
    prefixes: Sequence[str],
) -> Tuple[re.Pattern[str], re.Pattern[str]]:
    clean = [re.escape(prefix.strip()) for prefix in prefixes if prefix.strip()]
    if not clean:
        raise ValueError("At least one participant role prefix is required.")
    joined = "|".join(clean)
    local = re.compile(rf"^(?:{joined})-\d+$", re.IGNORECASE)
    global_ = re.compile(rf"^T(\d+)_((?:{joined})-\d+)$", re.IGNORECASE)
    return local, global_


def load_allow_terms(path: Path, preferred_encoding: str) -> List[str]:
    if not path.exists():
        raise FileNotFoundError(f"Allow-list CSV not found: {path}")
    df = safe_read_csv(path, preferred_encoding)
    if "term" not in df.columns:
        raise ValueError("Allow-list CSV must contain a column named 'term'.")
    return unique_preserve_order(str(value).strip() for value in df["term"])


def load_corrections(
    path: Path,
    preferred_encoding: str,
) -> Tuple[List[Tuple[str, str]], List[Dict[str, object]]]:
    if not path.exists():
        raise FileNotFoundError(f"Corrections CSV not found: {path}")

    df = safe_read_csv(path, preferred_encoding)
    required = {"incorrect", "correct"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(
            "Corrections CSV is missing column(s): " + ", ".join(sorted(missing))
        )

    by_incorrect: Dict[str, Tuple[str, str]] = {}
    conflicts: Dict[str, Set[str]] = defaultdict(set)
    warnings: List[Dict[str, object]] = []

    for row_number, row in df.iterrows():
        incorrect = str(row["incorrect"]).strip()
        correct = str(row["correct"]).strip()
        if not incorrect:
            continue

        key = normalize_text(incorrect)
        conflicts[key].add(correct)

        if key not in by_incorrect:
            by_incorrect[key] = (incorrect, correct)
        elif by_incorrect[key][1] != correct:
            # Error is raised below after all rows are inspected.
            pass

        # This is not necessarily invalid, but it is a useful warning for broad
        # source rules such as X -> X Y. Single-pass matching prevents cascade,
        # but the rule may still be semantically overbroad on already-correct text.
        if key and key in normalize_text(correct) and normalize_text(correct) != key:
            warnings.append(
                {
                    "row_number_csv": row_number + 2,
                    "incorrect": incorrect,
                    "correct": correct,
                    "warning": "incorrect term appears inside its replacement; review for overbreadth",
                }
            )

    conflict_rows = {
        key: values for key, values in conflicts.items() if len(values) > 1
    }
    if conflict_rows:
        raise ValueError(
            f"Corrections CSV contains {len(conflict_rows)} conflicting incorrect term(s): "
            "the same incorrect text maps to more than one replacement."
        )

    corrections = list(by_incorrect.values())
    corrections.sort(key=lambda pair: (-len(pair[0]), pair[0].casefold()))
    return corrections, warnings


def compile_phrase_pattern(terms: Sequence[str]) -> Optional[re.Pattern[str]]:
    cleaned = unique_preserve_order(terms)
    if not cleaned:
        return None
    cleaned.sort(key=lambda value: (-len(value), value.casefold()))
    alternation = "|".join(re.escape(term) for term in cleaned)
    return re.compile(rf"(?<!\w)(?:{alternation})(?!\w)", flags=re.IGNORECASE)


def build_correction_pattern(
    corrections: Sequence[Tuple[str, str]],
) -> Optional[re.Pattern[str]]:
    return compile_phrase_pattern([incorrect for incorrect, _ in corrections])


def normalize_source_file_key(value: object) -> str:
    """Normalize a relative transcript path for row-specific override matching."""
    text = str(value).strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    return text.casefold()


def load_role_overrides(
    path: Optional[Path],
    preferred_encoding: str,
    participant_prefixes: Sequence[str],
) -> Tuple[Dict[Tuple[str, int], List[Dict[str, object]]], pd.DataFrame]:
    """Load reviewed row-specific unresolved-role overrides.

    These overrides are deliberately narrow: they may assign only role-0 labels
    such as HS-0, DS-0, MD-0, or Teacher-0.  They never create an individual
    participant identity.  Scope is an exact source_file + CSV row, with an
    optional 1-based occurrence number when the same term appears more than once
    in a cell.
    """
    columns = [
        "override_id", "source_file", "row_number_csv", "term",
        "entity_type", "occurrence"
    ]
    if path is None:
        return {}, pd.DataFrame(columns=columns)
    if not path.exists():
        raise FileNotFoundError(f"Role-overrides CSV not found: {path}")

    df = safe_read_csv(path, preferred_encoding)
    required = {"source_file", "row_number_csv", "term", "entity_type"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(
            "Role-overrides CSV is missing column(s): "
            + ", ".join(sorted(missing))
            + ". Required: source_file,row_number_csv,term,entity_type."
        )

    local_participant_re, _ = build_participant_regexes(participant_prefixes)
    grouped: Dict[Tuple[str, int], List[Dict[str, object]]] = defaultdict(list)
    snapshot: List[Dict[str, object]] = []

    for i, row in df.iterrows():
        source_file = str(row["source_file"]).strip().replace("\\", "/")
        term = str(row["term"]).strip()
        entity_type = str(row["entity_type"]).strip()
        if not source_file or not term or not entity_type:
            raise ValueError(
                f"Role-overrides CSV row {i + 2}: source_file, term, and entity_type are required."
            )
        try:
            row_number_csv = int(str(row["row_number_csv"]).strip())
        except ValueError as exc:
            raise ValueError(
                f"Role-overrides CSV row {i + 2}: row_number_csv must be an integer."
            ) from exc
        if row_number_csv < 2:
            raise ValueError(
                f"Role-overrides CSV row {i + 2}: row_number_csv must be >= 2."
            )
        if not local_participant_re.fullmatch(entity_type) or not entity_type.endswith("-0"):
            raise ValueError(
                f"Role-overrides CSV row {i + 2}: entity_type must be an unresolved "
                "role-0 participant code such as HS-0, DS-0, MD-0, or Teacher-0."
            )

        occurrence_raw = str(row.get("occurrence", "")).strip()
        occurrence: Optional[int]
        if occurrence_raw:
            try:
                occurrence = int(occurrence_raw)
            except ValueError as exc:
                raise ValueError(
                    f"Role-overrides CSV row {i + 2}: occurrence must be a positive integer or blank."
                ) from exc
            if occurrence < 1:
                raise ValueError(
                    f"Role-overrides CSV row {i + 2}: occurrence must be >= 1 when supplied."
                )
        else:
            occurrence = None

        item = {
            "override_id": i + 2,
            "source_file": source_file,
            "row_number_csv": row_number_csv,
            "term": term,
            "entity_type": entity_type,
            "occurrence": occurrence,
        }
        grouped[(normalize_source_file_key(source_file), row_number_csv)].append(item)
        snapshot.append(item.copy())

    return grouped, pd.DataFrame(snapshot, columns=columns)


def mask_role_overrides(
    text: str,
    overrides: Sequence[Dict[str, object]],
    table: str,
) -> Tuple[str, List[Dict[str, object]], List[str]]:
    """Mask reviewed row-specific terms before Presidio and return fixed role replacements."""
    if not text or not overrides:
        return text, [], []
    if table == "Unknown":
        raise ValueError("Cannot apply a role override when the source table is unknown.")

    selected: List[Dict[str, object]] = []
    for override in overrides:
        term = str(override["term"])
        pattern = compile_phrase_pattern([term])
        matches = list(pattern.finditer(text)) if pattern else []
        requested = override.get("occurrence")
        if requested is None:
            chosen = matches
        else:
            index = int(requested) - 1
            chosen = [matches[index]] if index < len(matches) else []

        for match in chosen:
            selected.append(
                {
                    **override,
                    "start": int(match.start()),
                    "end": int(match.end()),
                    "original_text": match.group(0),
                }
            )

    # Prevent contradictory/overlapping reviewed overrides in one cell.
    selected.sort(key=lambda x: (int(x["start"]), int(x["end"])))
    for previous, current in zip(selected, selected[1:]):
        if int(current["start"]) < int(previous["end"]):
            raise ValueError("Role overrides overlap within the same transcript cell.")

    masked = text
    sentinels: List[str] = []
    for seq, item in enumerate(reversed(selected), start=1):
        canonical_id = canonical_participant_id(str(item["entity_type"]), table)
        sentinel = f"QZXROLEOVERRIDE{int(item['override_id']):06d}{seq:03d}QZX"
        start = int(item["start"])
        end = int(item["end"])
        masked = masked[:start] + sentinel + masked[end:]
        item["canonical_id"] = canonical_id
        item["replacement"] = f"<{canonical_id}>"
        item["sentinel"] = sentinel
        sentinels.append(sentinel)

    # Restore natural left-to-right order for logging.
    selected.sort(key=lambda x: (int(x["start"]), int(x["end"])))
    return masked, selected, sentinels


def apply_transcription_corrections(
    text: str,
    corrections: Sequence[Tuple[str, str]],
    correction_pattern: Optional[re.Pattern[str]],
) -> Tuple[str, List[Dict[str, object]]]:
    """Apply corrections in one regex pass against the ORIGINAL cell.

    Replacement text is never fed back through the correction engine. This
    prevents cascades such as A -> B followed by B -> C from turning original A
    directly into C.
    """
    if not text or not correction_pattern or not corrections:
        return text, []

    lookup = {normalize_text(incorrect): (incorrect, correct) for incorrect, correct in corrections}
    counts: Counter[str] = Counter()

    def replace(match: re.Match[str]) -> str:
        key = normalize_text(match.group(0))
        incorrect, correct = lookup[key]
        counts[key] += 1
        return correct

    corrected = correction_pattern.sub(replace, text)
    applied: List[Dict[str, object]] = []
    for key, count in counts.items():
        incorrect, correct = lookup[key]
        applied.append(
            {
                "incorrect": incorrect,
                "correct": correct,
                "occurrences": int(count),
            }
        )
    applied.sort(key=lambda row: (-int(row["occurrences"]), str(row["incorrect"]).casefold()))
    return corrected, applied


def canonical_participant_id(entity_type: str, table: str) -> str:
    table_num = normalize_table(table)
    if not table_num:
        raise ValueError(f"Participant entity_type '{entity_type}' requires a home table.")
    return f"T{table_num}_{entity_type}"


def split_canonical_participant_id(
    entity_type: str,
    global_participant_re: re.Pattern[str],
) -> Optional[Tuple[str, str]]:
    match = global_participant_re.fullmatch(entity_type.strip())
    if not match:
        return None
    return str(int(match.group(1))), match.group(2)


def normalize_force_redact_terms(
    path: Path,
    preferred_encoding: str,
    participant_prefixes: Sequence[str],
) -> Tuple[
    List[Tuple[str, str, str]],
    Set[str],
    List[Tuple[str, str]],
    pd.DataFrame,
]:
    """Normalize source redact rows and globalize only unambiguous participants.

    Returns:
        normalized force terms: (term, entity_type, table)
        normalized ambiguous participant term keys
        all participant aliases as (normalized term, canonical ID)
        normalized snapshot DataFrame
    """
    if not path.exists():
        raise FileNotFoundError(f"Force-redact CSV not found: {path}")

    df = safe_read_csv(path, preferred_encoding)
    required = {"term", "entity_type", "table"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(
            "Force-redact CSV is missing column(s): "
            + ", ".join(sorted(missing))
            + ". Required columns are: term, entity_type, table."
        )

    local_participant_re, global_participant_re = build_participant_regexes(
        participant_prefixes
    )

    parsed_rows: List[Dict[str, object]] = []
    participant_ids_by_term: Dict[str, Set[str]] = defaultdict(set)

    for row_number, row in df.iterrows():
        term = str(row["term"]).strip()
        entity = str(row["entity_type"]).strip()
        table = normalize_table(row["table"])

        if not term:
            continue
        if not entity:
            raise ValueError(
                f"Force-redact CSV row {row_number + 2}: entity_type is required."
            )

        source_kind = "nonparticipant"
        canonical_id = ""
        local_role = ""
        home_table = ""

        global_parts = split_canonical_participant_id(entity, global_participant_re)
        if global_parts:
            home_table, local_role = global_parts
            canonical_id = f"T{home_table}_{local_role}"
            if table and table != home_table:
                raise ValueError(
                    f"Force-redact CSV row {row_number + 2}: canonical participant ID "
                    f"'{entity}' encodes table {home_table}, but table column contains {table}."
                )
            source_kind = "participant"
        elif local_participant_re.fullmatch(entity):
            local_role = entity
            if table:
                # Attending/table-assigned participant: qualify the supplied role ID
                # with the home table so the same person keeps one canonical ID
                # wherever they are mentioned.
                home_table = table
                canonical_id = canonical_participant_id(entity, table)
            else:
                # Intentionally tableless participant IDs are valid. This is used
                # for mentioned-only people who were assigned a research ID but
                # were not seated at a table. Preserve the assigned ID exactly and
                # make it universal, matching the validated pre-consolidation
                # behavior (e.g. DS-100 -> <DS-100>).
                home_table = ""
                canonical_id = entity
            source_kind = "participant"

        if source_kind == "participant":
            participant_ids_by_term[normalize_text(term)].add(canonical_id)

        parsed_rows.append(
            {
                "source_row_number": row_number + 2,
                "term": term,
                "source_entity_type": entity,
                "source_table": table,
                "source_kind": source_kind,
                "canonical_participant_id": canonical_id,
                "participant_local_role": local_role,
                "participant_home_table": home_table,
            }
        )

    ambiguous_keys = {
        key for key, ids in participant_ids_by_term.items() if len(ids) > 1
    }

    # A shared alias can be resolved by table only if every candidate has a
    # distinct, known home table. A tableless participant ID is universal by
    # design, so a shared alias involving one cannot be safely disambiguated by
    # table; require a more specific alias in the source redact list instead.
    for key in ambiguous_keys:
        candidates = [
            row
            for row in parsed_rows
            if row["source_kind"] == "participant"
            and normalize_text(row["term"]) == key
        ]
        if any(not str(row["participant_home_table"]) for row in candidates):
            raise ValueError(
                "A shared participant alias maps to more than one ID and at least "
                "one of those IDs intentionally has no home table. Because a blank "
                "table is global scope, exact text matching cannot safely choose "
                "between these people. Use a more specific alias (for example a full "
                "name) for the tableless ID."
            )

        ids_by_table: Dict[str, Set[str]] = defaultdict(set)
        for row in candidates:
            ids_by_table[str(row["participant_home_table"])].add(
                str(row["canonical_participant_id"])
            )
        unresolved_tables = [table for table, ids in ids_by_table.items() if len(ids) > 1]
        if unresolved_tables:
            raise ValueError(
                "A shared participant alias maps to multiple participant IDs at the "
                "same home table. Exact text matching cannot safely resolve this alias."
            )

    normalized_terms: List[Tuple[str, str, str]] = []
    participant_aliases: List[Tuple[str, str]] = []
    snapshot_rows: List[Dict[str, object]] = []

    seen_force: Set[Tuple[str, str, str]] = set()
    seen_alias: Set[Tuple[str, str]] = set()

    for row in parsed_rows:
        term = str(row["term"])
        key = normalize_text(term)
        source_kind = str(row["source_kind"])

        if source_kind == "participant":
            canonical_id = str(row["canonical_participant_id"])
            home_table = str(row["participant_home_table"])
            local_role = str(row["participant_local_role"])

            alias_pair = (key, canonical_id)
            if alias_pair not in seen_alias:
                seen_alias.add(alias_pair)
                participant_aliases.append(alias_pair)

            if local_role.endswith("-0") and home_table:
                # Role-0 is reserved for a reviewed unresolved individual.  Keep
                # it table-scoped so it can never become a global identity alias.
                final_entity = local_role
                final_table = home_table
                scope = "table-specific-unresolved-role"
            elif key in ambiguous_keys:
                # Keep shared name table-specific. At the matching home table,
                # build_analyzer_for_table will qualify local_role back to the
                # correct canonical ID. Elsewhere it falls through to generic
                # PERSON rather than risking a wrong student/teacher identity.
                final_entity = local_role
                final_table = home_table
                scope = "table-specific-ambiguous-participant"
            else:
                final_entity = canonical_id
                final_table = ""
                if home_table:
                    scope = "global-unambiguous-participant"
                else:
                    scope = "global-assigned-id-no-home-table"
        else:
            final_entity = str(row["source_entity_type"])
            final_table = str(row["source_table"])
            scope = "nonparticipant-force-redact"

        force_tuple = (term, final_entity, final_table)
        if force_tuple not in seen_force:
            seen_force.add(force_tuple)
            normalized_terms.append(force_tuple)
            snapshot_rows.append(
                {
                    "term": term,
                    "entity_type": final_entity,
                    "table": final_table,
                    "scope_reason": scope,
                    "source_row_number": row["source_row_number"],
                }
            )

    # Validate effective-scope conflicts after normalization.
    grouped = group_force_terms_by_table(normalized_terms)
    table_keys = sorted(k for k in grouped if k != UNIVERSAL_TABLE_KEY)
    conflict_count = 0
    for table_key in table_keys + [UNIVERSAL_TABLE_KEY]:
        scope_rows = list(grouped.get(table_key, []))
        if table_key != UNIVERSAL_TABLE_KEY:
            scope_rows += grouped.get(UNIVERSAL_TABLE_KEY, [])
        seen: Dict[str, str] = {}
        for term, entity in scope_rows:
            key = normalize_text(term)
            if key in seen and seen[key] != entity:
                conflict_count += 1
            else:
                seen[key] = entity
    if conflict_count:
        raise ValueError(
            f"Normalized force-redact rules contain {conflict_count} effective-scope "
            "conflict(s): at least one term resolves to different entity types in "
            "the same table's matching scope."
        )

    snapshot = pd.DataFrame(snapshot_rows)
    return normalized_terms, ambiguous_keys, participant_aliases, snapshot


def qualified_entity_type(entity_type: str, table: str) -> str:
    """Table-qualify local role/code entity types.

    Already canonical global participant IDs have blank table after normalization
    and therefore pass through unchanged.
    """
    return f"T{table}_{entity_type}" if table else entity_type


def group_force_terms_by_table(
    force_terms: Sequence[Tuple[str, str, str]],
) -> Dict[str, List[Tuple[str, str]]]:
    grouped: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    for term, entity_type, table in force_terms:
        key = table if table else UNIVERSAL_TABLE_KEY
        grouped[key].append((term, entity_type))
    return grouped


def active_force_rows_for_table(
    table: str,
    grouped_terms: Dict[str, List[Tuple[str, str]]],
) -> List[Tuple[str, str, str]]:
    active: List[Tuple[str, str, str]] = []
    for term, entity_type in grouped_terms.get(table, []):
        active.append((term, entity_type, table))
    for term, entity_type in grouped_terms.get(UNIVERSAL_TABLE_KEY, []):
        active.append((term, entity_type, ""))
    return active


def build_analyzer_for_table(
    table: str,
    grouped_terms: Dict[str, List[Tuple[str, str]]],
) -> Tuple[AnalyzerEngine, List[str], Set[str], List[str]]:
    registry = RecognizerRegistry()
    registry.load_predefined_recognizers()

    active_terms = active_force_rows_for_table(table, grouped_terms)
    by_qualified_type: Dict[str, List[str]] = defaultdict(list)

    for term, entity_type, term_table in active_terms:
        qualified = qualified_entity_type(entity_type, term_table)
        by_qualified_type[qualified].append(term)

    for qualified_type, terms in by_qualified_type.items():
        patterns: List[Pattern] = []
        for index, term in enumerate(unique_preserve_order(terms)):
            regex = rf"(?i)(?<!\w){re.escape(term)}(?!\w)"
            patterns.append(
                Pattern(
                    name=f"forced_{re.sub(r'[^A-Za-z0-9_]+', '_', qualified_type.lower())}_{index}",
                    regex=regex,
                    score=1.0,
                )
            )
        registry.add_recognizer(
            PatternRecognizer(
                supported_entity=qualified_type,
                patterns=patterns,
                name=f"Forced {qualified_type} recognizer",
                context=[],
            )
        )

    analyzer = AnalyzerEngine(registry=registry)
    forced_entity_types = set(by_qualified_type)
    entities = sorted(set(BASE_ENTITIES) | forced_entity_types)
    active_text_terms = [term for term, _, _ in active_terms]
    return analyzer, entities, forced_entity_types, active_text_terms


def choose_text_columns(
    df: pd.DataFrame,
    requested: Optional[Sequence[str]],
) -> List[str]:
    if requested:
        missing = [name for name in requested if name not in df.columns]
        if missing:
            raise ValueError(
                "Requested text column(s) not found: "
                + ", ".join(missing)
                + ". Available columns: "
                + ", ".join(map(str, df.columns))
            )
        return list(requested)

    lower_to_actual = {
        str(column).strip().lower(): str(column) for column in df.columns
    }
    detected = [
        lower_to_actual[name]
        for name in DEFAULT_TEXT_COLUMN_CANDIDATES
        if name in lower_to_actual
    ]
    if detected:
        return detected

    likely: List[str] = []
    for column in df.columns:
        values = df[column].astype(str)
        nonblank = values[values.str.strip() != ""]
        if nonblank.empty:
            continue
        average_length = nonblank.str.len().mean()
        long_fraction = (nonblank.str.len() >= 20).mean()
        if average_length >= 25 and long_fraction >= 0.25:
            likely.append(str(column))
    return likely


def canonical_key(entity_type: str, original_text: str) -> str:
    normalized = re.sub(r"\s+", " ", original_text.strip()).casefold()
    return f"{entity_type}|{normalized}"


class Pseudonymizer:
    def __init__(self) -> None:
        self.mapping: Dict[str, str] = {}
        self.original_examples: Dict[str, str] = {}
        self.counts: Counter[str] = Counter()

    def get(
        self,
        entity_type: str,
        original_text: str,
        fixed_replacement: Optional[str] = None,
    ) -> str:
        key = canonical_key(entity_type, original_text)
        if key not in self.mapping:
            if fixed_replacement is not None:
                replacement = fixed_replacement
            else:
                self.counts[entity_type] += 1
                replacement = f"<{entity_type}_{self.counts[entity_type]:03d}>"
            self.mapping[key] = replacement
            self.original_examples[key] = original_text
        return self.mapping[key]


def spans_overlap(a: object, b: object) -> bool:
    return int(a.start) < int(b.end) and int(a.end) > int(b.start)


def remove_overlaps(
    results: Sequence[object],
    forced_entity_types: Set[str],
) -> List[object]:
    """Prefer force-redact recognizers, then score, then longer spans."""
    ranked = sorted(
        results,
        key=lambda item: (
            0 if str(item.entity_type) in forced_entity_types else 1,
            -float(item.score),
            -(int(item.end) - int(item.start)),
            int(item.start),
        ),
    )

    accepted: List[object] = []
    for candidate in ranked:
        if not any(spans_overlap(candidate, existing) for existing in accepted):
            accepted.append(candidate)
    return sorted(accepted, key=lambda item: int(item.start))


def phrase_spans(text: str, pattern: Optional[re.Pattern[str]]) -> List[Tuple[int, int]]:
    if not pattern:
        return []
    return [(match.start(), match.end()) for match in pattern.finditer(text)]


def filter_allowed_results(
    text: str,
    results: Sequence[object],
    allow_pattern: Optional[re.Pattern[str]],
    forced_entity_types: Set[str],
    forced_term_keys: Set[str],
) -> List[object]:
    """Suppress generic detections contained within an allowed phrase span.

    Force-redact recognizer results always survive. Exact force-redact text also
    survives even if a conflicting allow-list row exists.
    """
    allowed_spans = phrase_spans(text, allow_pattern)
    filtered: List[object] = []

    for result in results:
        start = int(result.start)
        end = int(result.end)
        entity_type = str(result.entity_type)
        detected_key = normalize_text(text[start:end])

        if entity_type in forced_entity_types or detected_key in forced_term_keys:
            filtered.append(result)
            continue

        contained_in_allow = any(
            start >= allow_start and end <= allow_end
            for allow_start, allow_end in allowed_spans
        )
        if contained_in_allow:
            continue

        filtered.append(result)

    return filtered


def anonymize_text(
    text: str,
    analyzer: AnalyzerEngine,
    pseudonymizer: Pseudonymizer,
    entities: Sequence[str],
    language: str,
    threshold: float,
    allow_pattern: Optional[re.Pattern[str]],
    forced_entity_types: Set[str],
    forced_term_keys: Set[str],
) -> Tuple[str, List[Dict[str, object]]]:
    if not text or not text.strip():
        return text, []

    results = analyzer.analyze(
        text=text,
        language=language,
        entities=list(entities),
        score_threshold=threshold,
    )

    results = filter_allowed_results(
        text=text,
        results=results,
        allow_pattern=allow_pattern,
        forced_entity_types=forced_entity_types,
        forced_term_keys=forced_term_keys,
    )
    results = remove_overlaps(results, forced_entity_types)

    output = text
    replacements: List[Dict[str, object]] = []

    for result in sorted(results, key=lambda item: int(item.start), reverse=True):
        start = int(result.start)
        end = int(result.end)
        original = text[start:end]
        entity_type = str(result.entity_type)

        if entity_type in forced_entity_types:
            replacement = pseudonymizer.get(
                entity_type,
                original,
                fixed_replacement=f"<{entity_type}>",
            )
        else:
            replacement = pseudonymizer.get(entity_type, original)

        output = output[:start] + replacement + output[end:]
        replacements.append(
            {
                "entity_type": entity_type,
                "original_text": original,
                "replacement": replacement,
                "score": round(float(result.score), 4),
                "start": start,
                "end": end,
                "is_force_redact": entity_type in forced_entity_types,
            }
        )

    replacements.reverse()
    return output, replacements


def extract_table_day(relative_path: Path) -> Tuple[str, str]:
    table = "Unknown"
    day = "Unknown"
    for part in relative_path.parts:
        table_match = TABLE_DIR_RE.search(part)
        if table_match:
            table = str(int(table_match.group(1)))
        day_match = DAY_DIR_RE.search(part)
        if day_match:
            day = str(int(day_match.group(1)))
    return table, day


def participant_display_role(
    entity_type: str,
    global_participant_re: re.Pattern[str],
    local_participant_re: re.Pattern[str],
) -> Optional[str]:
    global_parts = split_canonical_participant_id(entity_type, global_participant_re)
    if global_parts:
        _, bare = global_parts
    elif local_participant_re.fullmatch(entity_type):
        bare = entity_type
    else:
        return None

    if re.fullmatch(r"HS-\d+", bare, flags=re.IGNORECASE):
        return "HS Student"
    return bare


def find_force_term_leaks(
    text: str,
    active_force_pattern: Optional[re.Pattern[str]],
) -> List[str]:
    if not text or not active_force_pattern:
        return []
    return [match.group(0) for match in active_force_pattern.finditer(text)]


def build_generic_person_audit(
    review_df: pd.DataFrame,
    participant_aliases: Sequence[Tuple[str, str]],
    ambiguous_keys: Set[str],
    corrections: Sequence[Tuple[str, str]],
    fuzzy_threshold: float,
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    columns = [
        "detected_text",
        "occurrences",
        "classification",
        "closest_participant_alias",
        "expected_participant_id",
        "similarity",
        "uncorrected_alias",
        "correction_target",
    ]

    if review_df.empty or "entity_type" not in review_df.columns:
        return pd.DataFrame(columns=columns), {}

    person = review_df[
        review_df["entity_type"].astype(str).str.strip().str.casefold().eq("person")
    ].copy()
    if person.empty:
        return pd.DataFrame(columns=columns), {}

    person["_detected"] = person["detected_text"].map(normalize_text)

    # Deduplicate alias pairs while preserving source order.
    aliases: List[Tuple[str, str]] = []
    seen_aliases: Set[Tuple[str, str]] = set()
    for alias, canonical_id in participant_aliases:
        pair = (normalize_text(alias), canonical_id)
        if pair[0] and pair not in seen_aliases:
            seen_aliases.add(pair)
            aliases.append(pair)

    alias_terms = {alias for alias, _ in aliases}
    correction_to_participant: List[Tuple[str, str]] = []
    for incorrect, correct in corrections:
        inc = normalize_text(incorrect)
        cor = normalize_text(correct)
        if inc and cor in alias_terms:
            correction_to_participant.append((inc, cor))

    rows: List[Dict[str, object]] = []

    for detected, group in person.groupby("_detected"):
        if not detected:
            continue

        if detected in ambiguous_keys:
            rows.append(
                {
                    "detected_text": group.iloc[0]["detected_text"],
                    "occurrences": len(group),
                    "classification": "AMBIGUOUS_SHARED_NAME",
                    "closest_participant_alias": "",
                    "expected_participant_id": "",
                    "similarity": 0.0,
                    "uncorrected_alias": "",
                    "correction_target": "",
                }
            )
            continue

        relation = "OTHER"
        best_alias = ""
        best_id = ""
        best_score = 0.0

        exact_matches = [(alias, cid) for alias, cid in aliases if detected == alias]
        if exact_matches:
            best_alias, best_id = exact_matches[0]
            best_score = 1.0
            relation = "EXACT_PARTICIPANT_ALIAS"

        if relation == "OTHER":
            for alias, cid in aliases:
                if (
                    len(detected) >= 3
                    and len(alias) >= 3
                    and (detected in alias or alias in detected)
                ):
                    score = SequenceMatcher(None, detected, alias).ratio()
                    if score > best_score:
                        best_alias = alias
                        best_id = cid
                        best_score = score
                        relation = "PARTIAL_PARTICIPANT_ALIAS"

        if relation == "OTHER":
            for alias, cid in aliases:
                score = SequenceMatcher(None, detected, alias).ratio()
                if score >= fuzzy_threshold and score > best_score:
                    best_alias = alias
                    best_id = cid
                    best_score = score
                    relation = "FUZZY_PARTICIPANT_ALIAS"

        uncorrected_alias = ""
        correction_target = ""
        for incorrect, target in correction_to_participant:
            if detected == incorrect:
                uncorrected_alias = incorrect
                correction_target = target
                relation = "UNCORRECTED_PARTICIPANT_ALIAS"
                best_score = 1.0
                break

        rows.append(
            {
                "detected_text": group.iloc[0]["detected_text"],
                "occurrences": len(group),
                "classification": relation,
                "closest_participant_alias": best_alias,
                "expected_participant_id": best_id,
                "similarity": round(best_score, 3),
                "uncorrected_alias": uncorrected_alias,
                "correction_target": correction_target,
            }
        )

    result = pd.DataFrame(rows, columns=columns)
    priority = {
        "EXACT_PARTICIPANT_ALIAS": 1,
        "UNCORRECTED_PARTICIPANT_ALIAS": 2,
        "PARTIAL_PARTICIPANT_ALIAS": 3,
        "FUZZY_PARTICIPANT_ALIAS": 4,
        "AMBIGUOUS_SHARED_NAME": 5,
        "OTHER": 6,
    }
    if not result.empty:
        result["_order"] = result["classification"].map(priority)
        result = result.sort_values(
            ["_order", "occurrences", "detected_text"],
            ascending=[True, False, True],
        ).drop(columns="_order")

    counts: Dict[str, int] = {}
    for label in priority:
        subset = result[result["classification"] == label]
        counts[f"{label}_unique"] = int(len(subset))
        counts[f"{label}_occurrences"] = (
            int(subset["occurrences"].sum()) if len(subset) else 0
        )
    counts["generic_PERSON_occurrences"] = int(len(person))
    counts["generic_PERSON_unique"] = int(person["_detected"].nunique())
    return result, counts


def build_flagged_person_context(
    audit_df: pd.DataFrame,
    review_df: pd.DataFrame,
) -> pd.DataFrame:
    columns = [
        "classification",
        "detected_text",
        "closest_participant_alias",
        "expected_participant_id",
        "similarity",
        "source_file",
        "table",
        "day",
        "row_number_csv",
        "original_cell_text",
        "corrected_cell_text",
        "deidentified_cell_text",
        "decision",
        "notes",
    ]
    if audit_df.empty or review_df.empty:
        return pd.DataFrame(columns=columns)

    flagged_labels = {
        "EXACT_PARTICIPANT_ALIAS",
        "UNCORRECTED_PARTICIPANT_ALIAS",
        "PARTIAL_PARTICIPANT_ALIAS",
        "FUZZY_PARTICIPANT_ALIAS",
    }
    flagged = audit_df[audit_df["classification"].isin(flagged_labels)].copy()
    if flagged.empty:
        return pd.DataFrame(columns=columns)

    person = review_df[
        review_df["entity_type"].astype(str).str.strip().str.casefold().eq("person")
    ].copy()
    person["_key"] = person["detected_text"].map(normalize_text)
    flagged["_key"] = flagged["detected_text"].map(normalize_text)

    rows: List[Dict[str, object]] = []
    for _, audit_row in flagged.iterrows():
        matches = person[person["_key"] == audit_row["_key"]]
        for _, review_row in matches.iterrows():
            rows.append(
                {
                    "classification": audit_row["classification"],
                    "detected_text": audit_row["detected_text"],
                    "closest_participant_alias": audit_row["closest_participant_alias"],
                    "expected_participant_id": audit_row["expected_participant_id"],
                    "similarity": audit_row["similarity"],
                    "source_file": review_row.get("source_file", ""),
                    "table": review_row.get("table", ""),
                    "day": review_row.get("day", ""),
                    "row_number_csv": review_row.get("row_number_csv", ""),
                    "original_cell_text": review_row.get("original_cell_text", ""),
                    "corrected_cell_text": review_row.get("corrected_cell_text", ""),
                    "deidentified_cell_text": review_row.get("deidentified_cell_text", ""),
                    "decision": "",
                    "notes": "",
                }
            )
    return pd.DataFrame(rows, columns=columns)


def main() -> int:
    args = parse_args()

    input_folder = args.input_folder.expanduser().resolve()
    output_folder = args.output_folder.expanduser().resolve()
    corrections_path = args.corrections.expanduser().resolve()
    force_redact_path = args.force_redact.expanduser().resolve()
    allow_path = args.allow_list.expanduser().resolve()
    role_overrides_path = (
        args.role_overrides.expanduser().resolve() if args.role_overrides else None
    )

    if not input_folder.exists() or not input_folder.is_dir():
        print(f"ERROR: Input folder does not exist: {input_folder}", file=sys.stderr)
        return 2
    if input_folder == output_folder:
        print("ERROR: Input and output folders must be different.", file=sys.stderr)
        return 2

    if output_folder.exists() and any(output_folder.iterdir()):
        if not args.overwrite:
            print(
                f"ERROR: Output folder is not empty: {output_folder}\n"
                "Use --overwrite to replace it.",
                file=sys.stderr,
            )
            return 2
        shutil.rmtree(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)

    try:
        corrections, correction_warnings = load_corrections(
            corrections_path, args.input_encoding
        )
        allow_terms = load_allow_terms(allow_path, args.input_encoding)
        role_overrides, normalized_role_overrides = load_role_overrides(
            role_overrides_path,
            args.input_encoding,
            args.participant_role_prefixes,
        )
        (
            force_terms,
            ambiguous_participant_keys,
            participant_aliases,
            normalized_redact_snapshot,
        ) = normalize_force_redact_terms(
            force_redact_path,
            args.input_encoding,
            args.participant_role_prefixes,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    correction_pattern = build_correction_pattern(corrections)
    allow_pattern = compile_phrase_pattern(allow_terms)

    # Input-list conflicts: force-redact wins by policy. Do not print the terms
    # themselves to the terminal because they may be identifying.
    allow_keys = {normalize_text(term) for term in allow_terms}
    force_keys = {normalize_text(term) for term, _, _ in force_terms}
    force_allow_conflict_keys = allow_keys & force_keys

    normalized_corrections_df = pd.DataFrame(
        corrections, columns=["incorrect", "correct"]
    )
    normalized_allow_df = pd.DataFrame({"term": allow_terms})
    normalized_corrections_df.to_csv(
        output_folder / "normalized_corrections_used.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )
    normalized_redact_snapshot.to_csv(
        output_folder / "normalized_redact_list_used.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )
    normalized_allow_df.to_csv(
        output_folder / "normalized_allow_list_used.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )
    normalized_role_overrides.to_csv(
        output_folder / "normalized_role_overrides_used.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )
    pd.DataFrame(correction_warnings).to_csv(
        output_folder / "correction_rule_review_warnings.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )

    grouped_terms = group_force_terms_by_table(force_terms)
    tables_with_specific_terms = sorted(
        key for key in grouped_terms if key != UNIVERSAL_TABLE_KEY
    )

    pattern = "*.csv" if args.no_recursive else "**/*.csv"
    csv_files = sorted(
        (
            path
            for path in input_folder.glob(pattern)
            if path.is_file() and output_folder not in path.parents
        ),
        key=natural_sort_key,
    )

    if not csv_files:
        print(f"ERROR: No CSV files found in {input_folder}", file=sys.stderr)
        return 2

    if args.expected_file_count is not None and len(csv_files) != args.expected_file_count:
        print(
            f"ERROR: Expected {args.expected_file_count} CSV files but found {len(csv_files)}. "
            "No transcripts were processed.",
            file=sys.stderr,
        )
        return 2

    print("=== DE-IDENTIFICATION PREFLIGHT ===")
    print(f"Script version: {SCRIPT_VERSION}")
    print(f"Transcript CSV files found: {len(csv_files)}")
    print(f"Correction rules loaded: {len(corrections)}")
    print(f"Force-redact rows used: {len(force_terms)}")
    print(f"Allow-list terms loaded: {len(allow_terms)}")
    print(f"Row-specific unresolved-role overrides loaded: {len(normalized_role_overrides)}")
    print(f"Automatically detected ambiguous participant aliases: {len(ambiguous_participant_keys)}")
    print(f"Force/allow conflicts (force-redact wins): {len(force_allow_conflict_keys)}")
    print(f"Correction rules flagged for manual breadth review: {len(correction_warnings)}")
    print()
    print("Loading Presidio analyzers as tables are encountered...")

    local_participant_re, global_participant_re = build_participant_regexes(
        args.participant_role_prefixes
    )

    analyzer_cache: Dict[
        str, Tuple[AnalyzerEngine, List[str], Set[str], List[str]]
    ] = {}
    active_force_pattern_cache: Dict[str, Optional[re.Pattern[str]]] = {}

    pseudonymizer = Pseudonymizer()
    review_rows: List[Dict[str, object]] = []
    correction_rows: List[Dict[str, object]] = []
    summary_rows: List[Dict[str, object]] = []
    leak_rows: List[Dict[str, object]] = []
    role_counts: Dict[Tuple[str, str, str], int] = defaultdict(int)
    errors: List[Dict[str, str]] = []
    unknown_table_day_files: List[str] = []
    role_override_rows: List[Dict[str, object]] = []
    role_override_hits: Set[int] = set()

    for file_number, source_path in enumerate(csv_files, start=1):
        relative_path = source_path.relative_to(input_folder)
        destination_path = output_folder / relative_path
        destination_path.parent.mkdir(parents=True, exist_ok=True)

        table, day = extract_table_day(relative_path)
        if table == "Unknown" or day == "Unknown":
            unknown_table_day_files.append(str(relative_path))

        print(
            f"[{file_number}/{len(csv_files)}] Processing {relative_path} "
            f"(table={table}, day={day})"
        )

        if table not in analyzer_cache:
            analyzer_cache[table] = build_analyzer_for_table(table, grouped_terms)
            active_force_pattern_cache[table] = compile_phrase_pattern(
                analyzer_cache[table][3]
            )

        analyzer, entities, forced_entity_types, active_force_terms = analyzer_cache[table]
        forced_term_keys = {normalize_text(term) for term in active_force_terms}
        active_force_pattern = active_force_pattern_cache[table]

        try:
            df = safe_read_csv(source_path, args.input_encoding)
            text_columns = choose_text_columns(df, args.text_columns)
            if not text_columns:
                raise ValueError(
                    "No likely transcript column was detected. Use --text-columns "
                    "with the exact column name."
                )

            rows_with_detections: Set[int] = set()
            file_detection_count = 0
            file_correction_count = 0

            for column in text_columns:
                processed_values: List[str] = []

                for row_index, raw_value in enumerate(df[column].astype(str)):
                    corrected_value, applied = apply_transcription_corrections(
                        raw_value,
                        corrections,
                        correction_pattern,
                    )

                    for item in applied:
                        occurrences = int(item["occurrences"])
                        file_correction_count += occurrences
                        correction_rows.append(
                            {
                                "source_file": str(relative_path),
                                "row_number_csv": row_index + 2,
                                "dataframe_index": row_index,
                                "column": column,
                                "incorrect": item["incorrect"],
                                "correct": item["correct"],
                                "occurrences": occurrences,
                                "original_cell_text": raw_value,
                                "corrected_cell_text": corrected_value,
                            }
                        )

                    override_key = (
                        normalize_source_file_key(str(relative_path)),
                        row_index + 2,
                    )
                    row_overrides = role_overrides.get(override_key, [])
                    masked_value, applied_overrides, override_sentinels = mask_role_overrides(
                        corrected_value,
                        row_overrides,
                        table,
                    )
                    row_allow_pattern = (
                        compile_phrase_pattern(allow_terms + override_sentinels)
                        if override_sentinels
                        else allow_pattern
                    )

                    cleaned, replacements = anonymize_text(
                        text=masked_value,
                        analyzer=analyzer,
                        pseudonymizer=pseudonymizer,
                        entities=entities,
                        language=args.language,
                        threshold=args.score_threshold,
                        allow_pattern=row_allow_pattern,
                        forced_entity_types=forced_entity_types,
                        forced_term_keys=forced_term_keys,
                    )

                    for override in applied_overrides:
                        cleaned = cleaned.replace(
                            str(override["sentinel"]),
                            str(override["replacement"]),
                        )
                        role_override_hits.add(int(override["override_id"]))
                        role_override_rows.append(
                            {
                                "override_id": override["override_id"],
                                "source_file": str(relative_path),
                                "row_number_csv": row_index + 2,
                                "column": column,
                                "table": table,
                                "day": day,
                                "term": override["term"],
                                "entity_type": override["canonical_id"],
                                "replacement": override["replacement"],
                                "character_start": override["start"],
                                "character_end": override["end"],
                                "original_cell_text": raw_value,
                                "corrected_cell_text": corrected_value,
                                "deidentified_cell_text": cleaned,
                            }
                        )
                        role_label = participant_display_role(
                            str(override["canonical_id"]),
                            global_participant_re,
                            local_participant_re,
                        )
                        if role_label:
                            role_counts[(table, day, role_label)] += 1

                    processed_values.append(cleaned)

                    if applied_overrides:
                        rows_with_detections.add(row_index)
                        for override in applied_overrides:
                            file_detection_count += 1
                            review_rows.append(
                                {
                                    "source_file": str(relative_path),
                                    "row_number_csv": row_index + 2,
                                    "dataframe_index": row_index,
                                    "column": column,
                                    "table": table,
                                    "day": day,
                                    "entity_type": override["canonical_id"],
                                    "detected_text": override["original_text"],
                                    "replacement": override["replacement"],
                                    "confidence_score": 1.0,
                                    "character_start": override["start"],
                                    "character_end": override["end"],
                                    "is_force_redact": True,
                                    "original_cell_text": raw_value,
                                    "corrected_cell_text": corrected_value,
                                    "deidentified_cell_text": cleaned,
                                }
                            )

                    leaks = find_force_term_leaks(cleaned, active_force_pattern)
                    for leaked_text in leaks:
                        leak_rows.append(
                            {
                                "source_file": str(relative_path),
                                "row_number_csv": row_index + 2,
                                "column": column,
                                "table": table,
                                "day": day,
                                "detected_plaintext_force_term": leaked_text,
                                "deidentified_cell_text": cleaned,
                            }
                        )

                    if replacements:
                        rows_with_detections.add(row_index)

                    for item in replacements:
                        file_detection_count += 1
                        review_rows.append(
                            {
                                "source_file": str(relative_path),
                                "row_number_csv": row_index + 2,
                                "dataframe_index": row_index,
                                "column": column,
                                "table": table,
                                "day": day,
                                "entity_type": item["entity_type"],
                                "detected_text": item["original_text"],
                                "replacement": item["replacement"],
                                "confidence_score": item["score"],
                                "character_start": item["start"],
                                "character_end": item["end"],
                                "is_force_redact": item["is_force_redact"],
                                "original_cell_text": raw_value,
                                "corrected_cell_text": corrected_value,
                                "deidentified_cell_text": cleaned,
                            }
                        )

                        role_label = participant_display_role(
                            str(item["entity_type"]),
                            global_participant_re,
                            local_participant_re,
                        )
                        if bool(item["is_force_redact"]) and role_label:
                            role_counts[(table, day, role_label)] += 1

                df[column] = processed_values

            df.to_csv(destination_path, index=False, encoding=OUTPUT_ENCODING)
            summary_rows.append(
                {
                    "source_file": str(relative_path),
                    "output_file": str(destination_path.relative_to(output_folder)),
                    "table": table,
                    "day": day,
                    "rows": len(df),
                    "columns_processed": " | ".join(text_columns),
                    "transcription_corrections": file_correction_count,
                    "rows_with_detections": len(rows_with_detections),
                    "total_detections": file_detection_count,
                    "status": "completed",
                }
            )

        except Exception as exc:
            errors.append(
                {
                    "source_file": str(relative_path),
                    "error_type": type(exc).__name__,
                    "error_message": str(exc),
                }
            )
            summary_rows.append(
                {
                    "source_file": str(relative_path),
                    "output_file": "",
                    "table": table,
                    "day": day,
                    "rows": "",
                    "columns_processed": "",
                    "transcription_corrections": "",
                    "rows_with_detections": "",
                    "total_detections": "",
                    "status": f"ERROR: {exc}",
                }
            )
            print(f"  ERROR: {exc}", file=sys.stderr)

    review_df = pd.DataFrame(review_rows)
    correction_df = pd.DataFrame(correction_rows)
    summary_df = pd.DataFrame(summary_rows)
    leak_df = pd.DataFrame(leak_rows)

    review_df.to_csv(
        output_folder / "deidentification_review_log.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )
    correction_df.to_csv(
        output_folder / "transcription_correction_log.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )
    summary_df.to_csv(
        output_folder / "processing_summary.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )
    leak_df.to_csv(
        output_folder / "force_redact_plaintext_leak_audit.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )

    if errors:
        pd.DataFrame(errors).to_csv(
            output_folder / "processing_errors.csv",
            index=False,
            encoding=OUTPUT_ENCODING,
        )

    pd.DataFrame(
        [
            {"entity_type": entity_type, "unique_pseudonyms": count}
            for entity_type, count in sorted(pseudonymizer.counts.items())
        ]
    ).to_csv(
        output_folder / "entity_count_summary.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )

    pd.DataFrame(role_override_rows).to_csv(
        output_folder / "role_override_log.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )

    pd.DataFrame(
        [
            {
                "table": table,
                "day": day,
                "role": role_label,
                "occurrences": count,
            }
            for (table, day, role_label), count in sorted(role_counts.items())
        ]
    ).to_csv(
        output_folder / "identified_roles_by_table_day.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )

    if args.save_sensitive_mapping:
        mapping_rows: List[Dict[str, str]] = []
        for key, replacement in sorted(
            pseudonymizer.mapping.items(), key=lambda item: item[1]
        ):
            entity_type = key.split("|", 1)[0]
            mapping_rows.append(
                {
                    "entity_type": entity_type,
                    "original_text": pseudonymizer.original_examples[key],
                    "replacement": replacement,
                }
            )
        pd.DataFrame(mapping_rows).to_csv(
            output_folder / "SENSITIVE_pseudonym_mapping.csv",
            index=False,
            encoding=OUTPUT_ENCODING,
        )

    # --------------------------------------------------------
    # Built-in generic PERSON / participant identity audit
    # --------------------------------------------------------
    person_audit_df, person_audit_counts = build_generic_person_audit(
        review_df=review_df,
        participant_aliases=participant_aliases,
        ambiguous_keys=ambiguous_participant_keys,
        corrections=corrections,
        fuzzy_threshold=args.fuzzy_threshold,
    )
    person_audit_df.to_csv(
        output_folder / "generic_person_participant_identity_audit.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )

    context_df = build_flagged_person_context(person_audit_df, review_df)
    context_df.to_csv(
        output_folder / "generic_person_flagged_context_review.csv",
        index=False,
        encoding=OUTPUT_ENCODING,
    )

    serious_identity_flags = sum(
        person_audit_counts.get(key, 0)
        for key in [
            "EXACT_PARTICIPANT_ALIAS_unique",
            "UNCORRECTED_PARTICIPANT_ALIAS_unique",
        ]
    )
    review_identity_flags = sum(
        person_audit_counts.get(key, 0)
        for key in [
            "PARTIAL_PARTICIPANT_ALIAS_unique",
            "FUZZY_PARTICIPANT_ALIAS_unique",
        ]
    )

    configured_override_ids = set(
        int(v) for v in normalized_role_overrides.get("override_id", pd.Series(dtype=int)).tolist()
    )
    missing_role_override_ids = sorted(configured_override_ids - role_override_hits)

    completed_count = int(
        sum(row.get("status") == "completed" for row in summary_rows)
    )
    correction_count = int(
        sum(int(row["occurrences"]) for row in correction_rows)
    )

    if errors or leak_rows or serious_identity_flags or missing_role_override_ids:
        overall_audit_status = "FAIL"
    elif review_identity_flags:
        overall_audit_status = "REVIEW_REQUIRED"
    else:
        overall_audit_status = "PASS"

    privacy_audit_summary = {
        "overall_status": overall_audit_status,
        "files_completed": completed_count,
        "files_with_errors": len(errors),
        "force_redact_plaintext_leaks": len(leak_rows),
        "generic_person_identity_audit": person_audit_counts,
        "participant_aliases_requiring_partial_or_fuzzy_review": review_identity_flags,
        "automatically_detected_ambiguous_participant_alias_terms": len(
            ambiguous_participant_keys
        ),
        "row_specific_role_overrides_configured": len(configured_override_ids),
        "row_specific_role_overrides_applied": len(role_override_hits),
        "row_specific_role_overrides_missing": missing_role_override_ids,
        "notes": (
            "AMBIGUOUS_SHARED_NAME is an intentional safety category and does not "
            "by itself fail the audit. Partial/fuzzy matches require human review."
        ),
    }
    (output_folder / "privacy_audit_summary.json").write_text(
        json.dumps(privacy_audit_summary, indent=2), encoding="utf-8"
    )

    # --------------------------------------------------------
    # Reproducibility manifest
    # --------------------------------------------------------
    script_path = Path(__file__).resolve()
    manifest = {
        "script_version": SCRIPT_VERSION,
        "script_path": str(script_path),
        "script_sha256": sha256_file(script_path),
        "input_folder": str(input_folder),
        "output_folder": str(output_folder),
        "files_found": len(csv_files),
        "expected_file_count": args.expected_file_count,
        "language": args.language,
        "score_threshold": args.score_threshold,
        "fuzzy_threshold": args.fuzzy_threshold,
        "participant_role_prefixes": args.participant_role_prefixes,
        "location_entities_preserved": True,
        "nrp_entities_preserved": True,
        "corrections_csv": str(corrections_path),
        "corrections_sha256": sha256_file(corrections_path),
        "force_redact_csv": str(force_redact_path),
        "force_redact_sha256": sha256_file(force_redact_path),
        "allow_list_csv": str(allow_path),
        "allow_list_sha256": sha256_file(allow_path),
        "role_overrides_csv": str(role_overrides_path) if role_overrides_path else None,
        "role_overrides_sha256": (
            sha256_file(role_overrides_path) if role_overrides_path else None
        ),
        "role_override_count": len(configured_override_ids),
        "role_override_missing_ids": missing_role_override_ids,
        "correction_rule_count": len(corrections),
        "force_redact_count_after_normalization": len(force_terms),
        "allow_list_count": len(allow_terms),
        "ambiguous_participant_alias_term_count": len(ambiguous_participant_keys),
        "force_allow_conflict_count_force_wins": len(force_allow_conflict_keys),
        "tables_with_table_specific_force_redact_terms": tables_with_specific_terms,
        "files_with_unrecognized_table_or_day": unknown_table_day_files,
        "privacy_audit_status": overall_audit_status,
    }
    (output_folder / "run_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    print()
    print("=== FINISHED ===")
    print(f"Output folder: {output_folder}")
    print(f"Files completed: {completed_count}")
    print(f"Files with errors: {len(errors)}")
    print(f"Total corrections applied: {correction_count}")
    print(f"Total detections: {len(review_rows)}")
    print(
        "Row-specific role overrides: "
        f"{len(role_override_hits)}/{len(configured_override_ids)} applied"
    )
    print("LOCATION and NRP entities were preserved.")
    print()
    print("=== BUILT-IN PRIVACY AUDIT ===")
    print(f"Force-redact plaintext leaks: {len(leak_rows)}")
    print(
        "Generic PERSON detections: "
        f"{person_audit_counts.get('generic_PERSON_occurrences', 0)}"
    )
    print(
        "Unique generic PERSON strings: "
        f"{person_audit_counts.get('generic_PERSON_unique', 0)}"
    )
    print(
        "Exact participant aliases left generic: "
        f"{person_audit_counts.get('EXACT_PARTICIPANT_ALIAS_unique', 0)}"
    )
    print(
        "Uncorrected participant aliases left generic: "
        f"{person_audit_counts.get('UNCORRECTED_PARTICIPANT_ALIAS_unique', 0)}"
    )
    print(
        "Partial/fuzzy participant candidates needing review: "
        f"{review_identity_flags}"
    )
    print(
        "Ambiguous shared participant names reported separately: "
        f"{person_audit_counts.get('AMBIGUOUS_SHARED_NAME_unique', 0)}"
    )
    print(f"FINAL DE-ID AUDIT STATUS: {overall_audit_status}")
    print()
    print("Review before analysis or quotation:")
    print("- privacy_audit_summary.json")
    print("- generic_person_participant_identity_audit.csv")
    print("- generic_person_flagged_context_review.csv")
    print("- force_redact_plaintext_leak_audit.csv")
    print("- transcription_correction_log.csv")
    print("- deidentification_review_log.csv")
    print("- identified_roles_by_table_day.csv")
    print("- run_manifest.json")

    if unknown_table_day_files:
        print()
        print(
            f"WARNING: {len(unknown_table_day_files)} file(s) had unrecognized "
            "table/day metadata. See run_manifest.json."
        )

    if errors or leak_rows or serious_identity_flags:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
