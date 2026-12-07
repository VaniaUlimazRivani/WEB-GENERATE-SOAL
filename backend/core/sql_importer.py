"""Parser aman untuk berkas dump SQL bank soal (puzzles.sql) menjadi daftar jawaban eksisting."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from backend.core.normalizer import normalize_answer_display, normalize_for_comparison

_INSERT_PUZZLES_RE = re.compile(
    r"INSERT\s+INTO\s+[`\"']?puzzles[`\"']?\s*\(([^)]+)\)\s*VALUES\s*",
    re.IGNORECASE,
)


def parse_puzzles_sql_rows(sql_text: str) -> list[dict[str, Any]]:
    """Parse seluruh baris INSERT INTO `puzzles` (...) VALUES (...) dari dump phpMyAdmin/MySQL."""
    rows: list[dict[str, Any]] = []
    n = len(sql_text)

    for match in _INSERT_PUZZLES_RE.finditer(sql_text):
        cols = [c.strip().strip("`\"' ") for c in match.group(1).split(",")]
        i = match.end()

        while i < n:
            while i < n and sql_text[i] in " \t\r\n,":
                i += 1
            if i >= n or sql_text[i] == ";":
                break
            if sql_text[i] != "(":
                break
            i += 1
            vals: list[str | None] = []

            while i < n:
                while i < n and sql_text[i] in " \t\r\n":
                    i += 1
                if i < n and sql_text[i] == "'":
                    i += 1
                    buf: list[str] = []
                    while i < n:
                        ch = sql_text[i]
                        if ch == "\\" and i + 1 < n:
                            nxt = sql_text[i + 1]
                            buf.append(
                                {"n": "\n", "r": "\r", "t": "\t", "0": "\0"}.get(
                                    nxt, nxt
                                )
                            )
                            i += 2
                        elif ch == "'":
                            if i + 1 < n and sql_text[i + 1] == "'":
                                buf.append("'")
                                i += 2
                            else:
                                i += 1
                                break
                        else:
                            buf.append(ch)
                            i += 1
                    vals.append("".join(buf))
                else:
                    start = i
                    while i < n and sql_text[i] not in ",)":
                        i += 1
                    raw = sql_text[start:i].strip()
                    vals.append(None if raw.upper() == "NULL" else raw)

                while i < n and sql_text[i] in " \t\r\n":
                    i += 1
                if i < n and sql_text[i] == ",":
                    i += 1
                elif i < n and sql_text[i] == ")":
                    i += 1
                    break

            if len(vals) == len(cols):
                rows.append(dict(zip(cols, vals)))

    return rows


def extract_answers_from_puzzles_sql(
    sql_text: str,
    *,
    include_accepted_variants: bool = True,
    include_deleted: bool = True,
) -> list[dict[str, str]]:
    """Ekstrak daftar unik jawaban dari dump puzzles.sql.

    Mengembalikan list dict: [{"jawaban": "BUAH HATI", "jawaban_norm": "BUAHHATI", "sumber": "puzzles_sql"}]
    """
    rows = parse_puzzles_sql_rows(sql_text)
    seen_norms: set[str] = set()
    extracted: list[dict[str, str]] = []

    def _add_candidate(raw_answer: str) -> None:
        cleaned = normalize_answer_display(str(raw_answer or ""))
        norm = normalize_for_comparison(cleaned)
        if not norm or len(norm) < 2 or norm in seen_norms:
            return
        seen_norms.add(norm)
        extracted.append(
            {
                "jawaban": cleaned,
                "jawaban_norm": norm,
                "sumber": "puzzles_sql",
            }
        )

    for row in rows:
        if not include_deleted and row.get("deleted_at") is not None:
            continue

        primary = row.get("primary_answer")
        if primary:
            _add_candidate(str(primary))

        if include_accepted_variants and row.get("accepted_answers"):
            raw_acc = str(row["accepted_answers"]).strip()
            try:
                parsed = json.loads(raw_acc)
                if isinstance(parsed, list):
                    for variant in parsed:
                        if isinstance(variant, str) and variant.strip():
                            _add_candidate(variant)
            except (json.JSONDecodeError, TypeError):
                pass

    return extracted


def extract_answers_from_sql_file(sql_path: Path | str) -> list[dict[str, str]]:
    path = Path(sql_path)
    if not path.exists():
        return []
    return extract_answers_from_puzzles_sql(
        path.read_text(encoding="utf-8", errors="replace")
    )
