"""PDF filename -> subject / subcategory / R2 key.

This is the part that changes when the Ministry adds a subject or changes a
filename. Keep the tables flat and add a test fixture for every new pattern.
"""

from __future__ import annotations

from pathlib import Path

# ── Subject mapping ───────────────────────────────────────────────────────────
#
# The first keyword found in the lowercased filename wins, so the order matters.
# Keep the comments: they explain which real filenames each entry covers.

SUBJECT_KEYWORDS: tuple[tuple[str, str], ...] = (
    # E_a_
    ("romana", "romana"),
    # E_c_
    ("matematica", "mate"),
    ("istorie", "istorie"),
    # E_d_
    ("anat_fiz_gen_ec_um", "anat"),
    ("bio_veg_anim", "bio"),
    ("chimie", "chimie"),
    ("economie", "economie"),
    ("filosofie", "filosofie"),
    ("fizica", "fizica"),
    ("geografie", "geo"),
    ("informatica", "info"),
    ("logica", "logica"),
    ("psihologie", "psihologie"),
    ("sociologie", "sociologie"),
)

# Subcategory folders inside a subject's `pages/` branch. Order matters:
# `m_mate-info` must win over `mate-info`-like fragments, and `anorganica`
# before `organica`.
SUBCATEGORY_KEYWORDS: tuple[tuple[str, str], ...] = (
    ("real_tehn", "real"),
    ("uman_ped", "uman"),
    ("m_mate-info", "mate-info"),
    ("m_pedagogic", "pedagogic"),
    ("m_st-nat", "st-nat"),
    ("m_tehnologic", "tehnologic"),
    ("anorganica", "anorganica"),
    ("organica", "organica"),
    ("tehnologic", "tehnologic"),
    ("teoretic_vocational", "teoretic"),
    ("sp_mi_c", "mate-info-c"),
    ("sp_mi_p", "mate-info-pascal"),
    ("sp_sn_c", "st-nat-c"),
    ("sp_sn_p", "st-nat-pascal"),
    ("sp_mi_bar", "mate-info-bareme"),
    ("sp_sn_bar", "st-nat-bareme"),
)

LANGUAGE_SUFFIXES: tuple[str, ...] = (
    "_LRO",
    "_LMA",
    "_LGE",
    "_LSK",
    "_LSR",
    "_LUA",
    "_LIT",
    "_GER",
)

# Markers used by the source site for non-Romanian papers.
NON_LRO_MARKERS: tuple[str, ...] = (
    "_lma",
    "_lge",
    "_lsk",
    "_lsr",
    "_lua",
    "_lit",
    "_ger",
)

BAREME_SUBCATEGORIES = ("mate-info-bareme", "st-nat-bareme")


def extract_subject_from_pdf_name(filename: str) -> str | None:
    """Return the subject folder for a PDF filename, or None if unknown."""
    lower = filename.lower()
    for keyword, folder in SUBJECT_KEYWORDS:
        if keyword in lower:
            return folder
    return None


def extract_subcategory_from_pdf_name(filename: str) -> str:
    """Return the subcategory folder for a PDF filename."""
    lower = filename.lower()
    for keyword, folder in SUBCATEGORY_KEYWORDS:
        if keyword in lower:
            return folder
    return "bac"


def clean_filename(filename: str) -> str:
    """Drop the language suffix so one PDF is stored under a stable name."""
    for suffix in LANGUAGE_SUFFIXES:
        marker = f"{suffix}.pdf"
        if filename.endswith(marker):
            return filename[: -len(marker)] + ".pdf"
    return filename


def is_lro_pdf(filename: str) -> bool:
    """True when a PDF belongs in the Romanian-language archive."""
    lower = filename.lower()
    if "minoritatea" in lower:
        return False
    if "_lro.pdf" in lower:
        return True
    if any(marker in lower for marker in NON_LRO_MARKERS):
        return False
    return lower.endswith(".pdf")


def collect_pascal_subcategories(filenames: list[str]) -> set[str]:
    """Collect the Pascal subcategories present in one archive batch."""
    subcategories = set()
    for filename in filenames:
        subcategory = extract_subcategory_from_pdf_name(filename)
        if "pascal" in subcategory:
            subcategories.add(subcategory)
    return subcategories


def build_r2_key(
    pdf_filename: str, exam_type: str, year: str
) -> tuple[str | None, str | None]:
    """Build the R2 object key for a PDF.

    Returns (key, cleaned_filename), or (None, None) when the subject is not
    recognised. Unknown subjects must stay unseen so a mapping update can pick
    them up on a later run.
    """
    subject = extract_subject_from_pdf_name(pdf_filename)
    if not subject:
        return None, None

    subcategory = extract_subcategory_from_pdf_name(pdf_filename)
    cleaned = clean_filename(pdf_filename)
    key = f"{subject}/pages/{subcategory}/{year}/{exam_type}/{cleaned}"
    return key, cleaned


def build_upload_keys(
    pdf_path: Path,
    exam_type: str,
    year: str,
    pascal_subcats: set[str] | None = None,
) -> list[tuple[Path, str]]:
    """Build all R2 keys for a PDF, including the bareme C/Pascal copies."""
    filename = pdf_path.name
    r2_key, _ = build_r2_key(filename, exam_type, year)
    if not r2_key:
        return []

    subcategory = extract_subcategory_from_pdf_name(filename)

    if subcategory in BAREME_SUBCATEGORIES:
        new_sub = subcategory.replace("bareme", "")
        c_key = r2_key.replace(subcategory, f"{new_sub}c")
        pascal_key = r2_key.replace(subcategory, f"{new_sub}pascal")
        has_pascal = (
            pascal_subcats is not None
            and f"{new_sub}pascal" in pascal_subcats
        )
        entries = [(pdf_path, c_key)]
        if has_pascal:
            entries.append((pdf_path, pascal_key))
        return entries

    return [(pdf_path, r2_key)]
