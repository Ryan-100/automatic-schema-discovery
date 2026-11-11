"""
pipeline/pdf_ingestion.py
Robust, layout-aware scientific PDF ingestion pipeline for materials science literature.
Task 1 - Automatic Schema Discovery from Technical Literature (Fall 2026).
"""

import os
import sys
import re
import json
import logging
import argparse
import statistics
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, TimeoutError

import fitz  # PyMuPDF
import pdfplumber

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("pdf_ingestion")

SCHEMA_VERSION = "0.1"
PAGE_TIMEOUT_SECONDS = 30
MAX_TABLE_BATCH_ROWS = 20
Y_WINDOW_LIMIT = 250.0  # points for borderless table heuristic

# Mathematical symbol set for equation density detection (excluding °, ℃, ~, ∈)
MATH_CHARS = set("=+-−×÷∑∫∂√αβγδεθλπστωΔΩ⁻²³⁄±≈≠≤≥∝∞∇")
MATH_DENSITY_THRESHOLD = 0.12
MATH_TOKEN_LIMIT = 25

# Prose stopwords and auxiliary verbs that disqualify a block from being an equation
PROSE_STOPWORDS_REGEX = re.compile(
    r'\b(is|was|are|were|we|the|used|with|by|for|calculated|computed|obtained|at|and|or|of|from|to|in|on|this|that|which|where|has|have|had|shown|observed|measured)\b',
    re.IGNORECASE
)

# Major Section Headings Regex (excludes sub-headings like '2.1 Materials')
MAJOR_HEADING_REGEX = re.compile(
    r'^(?:(?:\d+\.|\d+)\s+)?(experimental|synthesis|deposition|materials and methods|methods|fabrication|computational details|computational|simulation|results and discussion|results|discussion|characterization|conclusions?|summary|references|bibliography|supporting information|acknowledgements?)\b',
    re.IGNORECASE
)

# Coreference Regex capturing Supplementary, Extended Data, Tab., Fig.
COREFERENCE_REGEX = re.compile(
    r'\b(?:(?:Supplementary|Supp\.|Extended Data)\s+)?(Table|Tab\.?|Figure|Fig\.?)\s*(?:S|SI-)?\d+[a-z]?(?:-\d+[a-z]?)?',
    re.IGNORECASE
)

# Priority mapping
SECTION_PRIORITY = {
    "SYNTHESIS": "HIGH",
    "COMPUTATIONAL": "HIGH",
    "RESULTS": "MED",
    "CHARACTERIZATION": "MED",
    "INTRODUCTION": "LOW",
    "CONCLUSION": "LOW",
    "UNKNOWN": "LOW",
    "DROP": "DROP",
}

# Naive Unicode Subscript Translation Table (Fix 2 & Note A)
SUB_TRANSLATION = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")


def normalize_chemical_subscripts(text: str) -> str:
    """Naive transliteration of unicode subscripts to ASCII (e.g., TiO₂ -> TiO2)."""
    return text.translate(SUB_TRANSLATION)


def normalize_heading_text(heading: str) -> str:
    """Normalize heading string while keeping periods for major numbers."""
    h = heading.lower().strip()
    h = h.replace("&", " and ").replace("/", " ")
    h = re.sub(r'[^a-z0-9\s\.]', ' ', h)
    return " ".join(h.split())


def classify_heading(heading_normalized: str) -> Tuple[str, str]:
    """Map normalized heading string to category and priority."""
    if re.search(r'\b(experimental|synthesis|deposition|materials and methods|methods|fabrication|preparation)\b', heading_normalized):
        sec = "SYNTHESIS"
    elif re.search(r'\b(computational details|computational|simulation|dft|modeling)\b', heading_normalized):
        sec = "COMPUTATIONAL"
    elif re.search(r'\b(characterization|measurement|spectroscopy|microscopy)\b', heading_normalized):
        sec = "CHARACTERIZATION"
    elif re.search(r'\b(results and discussion|results|discussion|properties|performance)\b', heading_normalized):
        sec = "RESULTS"
    elif re.search(r'\b(conclusions?|summary)\b', heading_normalized):
        sec = "CONCLUSION"
    elif re.search(r'\b(introduction|background)\b', heading_normalized):
        sec = "INTRODUCTION"
    elif re.search(r'\b(abstract|references|bibliography|supporting information|acknowledgements?)\b', heading_normalized):
        sec = "DROP"
    else:
        sec = "UNKNOWN"
    return sec, SECTION_PRIORITY.get(sec, "LOW")


def is_equation_block(text: str) -> bool:
    """
    Check if a block represents a mathematical equation.
    Must not contain prose stopwords. Gated by length <= 25 and math density >= 0.12 or display number.
    """
    stripped = text.strip()
    if not stripped:
        return False

    # Real equations do not contain English verbs/stopwords
    if PROSE_STOPWORDS_REGEX.search(stripped):
        return False

    # Display equation pattern ending in e.g. "(1)", "(2b)"
    if re.search(r'\(\d+[a-z]?\)\s*$', stripped):
        return True

    tokens = stripped.split()
    if len(tokens) <= MATH_TOKEN_LIMIT:
        math_count = sum(1 for ch in stripped if ch in MATH_CHARS)
        density = math_count / max(len(stripped), 1)
        if density >= MATH_DENSITY_THRESHOLD:
            return True

    return False


def extract_references_ids(text: str) -> List[str]:
    """Extract Table and Figure references, stripping trailing punctuation and deduplicating."""
    full_matches = [m.group(0) for m in COREFERENCE_REGEX.finditer(text)]
    cleaned_refs = []
    for ref in full_matches:
        c = ref.strip().rstrip(".,;:)").strip()
        if c and c not in cleaned_refs:
            cleaned_refs.append(c)
    return cleaned_refs


def check_is_scanned_pdf(doc: fitz.Document) -> bool:
    """
    Sample pages 1-5 AND midpoint N/2 AND page N.
    If either set has median > 200 chars, treat as born-digital. Otherwise treat as scanned.
    """
    total_pages = len(doc)
    if total_pages == 0:
        return True

    # Set 1: Pages 1 to 5 (0-indexed)
    set1_indices = list(range(min(5, total_pages)))
    chars_set1 = [len(doc[i].get_text("text").strip()) for i in set1_indices]
    med_set1 = statistics.median(chars_set1) if chars_set1 else 0

    # Set 2: Midpoint N/2 and Page N
    set2_indices = [total_pages // 2, total_pages - 1]
    set2_indices = [i for i in set2_indices if i not in set1_indices and i < total_pages]
    if set2_indices:
        chars_set2 = [len(doc[i].get_text("text").strip()) for i in set2_indices]
        med_set2 = statistics.median(chars_set2) if chars_set2 else 0
    else:
        med_set2 = med_set1

    return not (med_set1 > 200 or med_set2 > 200)


def detect_borderless_table_on_page(blocks: List[Tuple[float, float, float, float, str]]) -> bool:
    """
    Check if >= 3 blocks within a 250pt vertical window share aligned numeric x-positions (+-10pt).
    Distinguishes tables from normal 2-column Results prose.
    """
    if len(blocks) < 3:
        return False

    # Extract blocks that contain numeric values
    num_blocks = []
    for b in blocks:
        text = b[4]
        # Check if contains multiple numbers
        digits = re.findall(r'\b\d+(?:\.\d+)?\b', text)
        if len(digits) >= 2:
            num_blocks.append(b)

    if len(num_blocks) < 3:
        return False

    # Sort by vertical position
    num_blocks.sort(key=lambda b: b[1])

    # Check sliding window of 250pt
    for i in range(len(num_blocks)):
        window = [num_blocks[i]]
        y_start = num_blocks[i][1]
        for j in range(i + 1, len(num_blocks)):
            if (num_blocks[j][1] - y_start) <= Y_WINDOW_LIMIT:
                window.append(num_blocks[j])
            else:
                break

        if len(window) >= 3:
            # Check for x-alignment (+-10pt) across blocks in window
            x_coords = [w[0] for w in window]
            for base_x in x_coords:
                aligned = sum(1 for x in x_coords if abs(x - base_x) <= 10.0)
                if aligned >= 3:
                    return True

    return False


def extract_page_tables(
    page: fitz.Page,
    page_num: int,
    pdf_path: str,
    warnings: List[str]
) -> List[Dict[str, Any]]:
    """
    Extract tables using PyMuPDF find_tables() with pdfplumber fallback and dimension sanity checks.
    Batches tables > 20 rows into sub-batches.
    """
    extracted_tables = []

    # 1. Native PyMuPDF find_tables()
    try:
        tabs = page.find_tables()
        for t_idx, tab in enumerate(tabs):
            # Sanity check dimensions (>=2 rows, >=2 cols, <=200 rows)
            if tab.row_count < 2 or tab.col_count < 2 or tab.row_count > 200:
                warnings.append(f"Page {page_num}: skipped table {t_idx} (invalid dimensions: {tab.row_count}x{tab.col_count})")
                continue

            # Extract caption immediately above table bbox
            cap_rect = fitz.Rect(tab.bbox[0], max(0, tab.bbox[1] - 50), tab.bbox[2], tab.bbox[1])
            caption_text = page.get_text("text", clip=cap_rect).strip()
            if not caption_text or not re.search(r'(?i)\btab(le)?\b', caption_text):
                caption_text = f"Table on Page {page_num}"
            else:
                caption_text = caption_text.splitlines()[0]

            full_md = tab.to_markdown()
            md_lines = full_md.strip().splitlines()

            # Batch large tables (> 20 rows)
            data_rows = md_lines[2:] if len(md_lines) > 2 else []
            header_lines = md_lines[:2] if len(md_lines) >= 2 else []

            if len(data_rows) > MAX_TABLE_BATCH_ROWS:
                total_batches = (len(data_rows) + MAX_TABLE_BATCH_ROWS - 1) // MAX_TABLE_BATCH_ROWS
                for b_idx in range(total_batches):
                    batch_slice = data_rows[b_idx * MAX_TABLE_BATCH_ROWS:(b_idx + 1) * MAX_TABLE_BATCH_ROWS]
                    batch_md = "\n".join(header_lines + batch_slice)
                    extracted_tables.append({
                        "table_id": f"T_p{page_num}_{t_idx+1}",
                        "page_num": page_num,
                        "bbox": [round(c, 2) for c in tab.bbox],
                        "caption": caption_text,
                        "markdown": batch_md,
                        "footnotes": [],
                        "rows": len(batch_slice),
                        "cols": tab.col_count,
                        "sub_batch": b_idx + 1,
                        "total_batches": total_batches,
                        "y0": tab.bbox[1]
                    })
            else:
                extracted_tables.append({
                    "table_id": f"T_p{page_num}_{t_idx+1}",
                    "page_num": page_num,
                    "bbox": [round(c, 2) for c in tab.bbox],
                    "caption": caption_text,
                    "markdown": full_md,
                    "footnotes": [],
                    "rows": tab.row_count,
                    "cols": tab.col_count,
                    "sub_batch": 1,
                    "total_batches": 1,
                    "y0": tab.bbox[1]
                })

    except Exception as e:
        warnings.append(f"Page {page_num}: PyMuPDF find_tables() failed: {e}. Trying pdfplumber fallback.")
        try:
            with pdfplumber.open(pdf_path) as plumber_pdf:
                p_page = plumber_pdf.pages[page_num - 1]
                p_tables = p_page.extract_tables()
                for pt_idx, pt in enumerate(p_tables):
                    if len(pt) < 2 or len(pt[0]) < 2 or len(pt) > 200:
                        continue
                    header = [str(c or "").strip() for c in pt[0]]
                    md_rows = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * len(header)) + " |"]
                    for row in pt[1:]:
                        md_rows.append("| " + " | ".join([str(c or "").strip() for c in row]) + " |")

                    extracted_tables.append({
                        "table_id": f"T_plumber_p{page_num}_{pt_idx+1}",
                        "page_num": page_num,
                        "bbox": [0.0, 0.0, float(p_page.width), float(p_page.height)],
                        "caption": f"Table on Page {page_num} (Extracted via pdfplumber)",
                        "markdown": "\n".join(md_rows),
                        "footnotes": [],
                        "rows": len(pt),
                        "cols": len(pt[0]),
                        "sub_batch": 1,
                        "total_batches": 1,
                        "y0": 0.0
                    })
        except Exception as e2:
            warnings.append(f"Page {page_num}: pdfplumber fallback failed: {e2}")

    return extracted_tables


def process_single_page_layout(
    doc: fitz.Document,
    page_num: int,
    warnings: List[str]
) -> Dict[str, Any]:
    """
    Layout and text block processing for a single page:
    - Background image area check (>80% and <10 chars text)
    - Full-width (>60% W) and column split
    - Column-straddling block re-extraction via clip blocks
    - Borderless table heuristic
    """
    page = doc[page_num - 1]
    page_rect = page.rect
    width, height = page_rect.width, page_rect.height
    page_area = width * height
    midpoint = width / 2.0

    # 1. Rendered Image Bounding Boxes via get_image_info(xrefs=True)
    img_bboxes = []
    figure_records = []
    try:
        img_info = page.get_image_info(xrefs=True)
        for i_idx, info in enumerate(img_info):
            if "bbox" in info:
                bbox = info["bbox"]
                w = bbox[2] - bbox[0]
                h = bbox[3] - bbox[1]

                # Skip any image whose bounding box is smaller than 100pt in either width or height
                if w < 100.0 or h < 100.0:
                    continue

                img_area = w * h

                # Check background vs content discrimination (Fix 3)
                if img_area > (0.80 * page_area):
                    clip_text = page.get_text("text", clip=bbox).strip()
                    if len(clip_text) < 10:
                        # Full-page graphical background / scan watermark -> do NOT suppress text
                        continue

                img_bboxes.append(bbox)
                figure_records.append({
                    "fig_id": f"F_p{page_num}_{i_idx+1}",
                    "page_num": page_num,
                    "bbox": [round(c, 2) for c in bbox],
                    "y0": bbox[1]
                })
    except Exception as e:
        warnings.append(f"Page {page_num}: get_image_info() error: {e}")

    # 2. Extract Text Blocks
    raw_blocks = page.get_text("blocks")
    cleaned_blocks = []
    header_footer_margin = height * 0.05

    for b in raw_blocks:
        x0, y0, x1, y1, text, block_no, block_type = b
        if block_type != 0 or not text.strip():
            continue

        # Header / footer margin strip
        if y0 < header_footer_margin or y1 > (height - header_footer_margin):
            if re.match(r'^\s*\d+\s*$', text.strip()) or len(text.strip()) < 30:
                continue

        # Check if inside discrete image bbox
        is_inside_img = any(
            (x0 >= ib[0] - 2 and y0 >= ib[1] - 2 and x1 <= ib[2] + 2 and y1 <= ib[3] + 2)
            for ib in img_bboxes
        )
        if is_inside_img:
            continue

        cleaned_blocks.append((x0, y0, x1, y1, text))

    # Borderless table heuristic
    has_unparsed_table = detect_borderless_table_on_page(cleaned_blocks)
    if has_unparsed_table:
        warnings.append(f"Page {page_num}: unparsed borderless table suspected")

    # 3. Two-Column Partitioning & Straddling Split
    left_column = []
    right_column = []
    full_width_blocks = []

    for b in cleaned_blocks:
        x0, y0, x1, y1, text = b
        block_w = x1 - x0

        if block_w > 0.60 * width:
            full_width_blocks.append(b)
        elif x0 < midpoint and x1 > midpoint:
            # Re-extract blocks within left and right clips (Fix 4)
            left_clip = fitz.Rect(x0, y0, midpoint - 2, y1)
            right_clip = fitz.Rect(midpoint + 2, y0, x1, y1)

            left_sub = page.get_text("blocks", clip=left_clip)
            right_sub = page.get_text("blocks", clip=right_clip)

            for sb in sorted(left_sub, key=lambda s: s[1]):
                if sb[4].strip() and sb[6] == 0:
                    left_column.append((sb[0], sb[1], sb[2], sb[3], sb[4]))
            for sb in sorted(right_sub, key=lambda s: s[1]):
                if sb[4].strip() and sb[6] == 0:
                    right_column.append((sb[0], sb[1], sb[2], sb[3], sb[4]))
        elif x0 < midpoint:
            left_column.append(b)
        else:
            right_column.append(b)

    # Sort blocks
    left_column.sort(key=lambda b: b[1])
    right_column.sort(key=lambda b: b[1])
    full_width_blocks.sort(key=lambda b: b[1])

    # Interleave: Full-width blocks act as horizontal sequence barriers
    merged_stream = []
    curr_l = 0
    curr_r = 0

    for fw in full_width_blocks:
        fw_y = fw[1]
        while curr_l < len(left_column) and left_column[curr_l][1] < fw_y:
            merged_stream.append(left_column[curr_l])
            curr_l += 1
        while curr_r < len(right_column) and right_column[curr_r][1] < fw_y:
            merged_stream.append(right_column[curr_r])
            curr_r += 1
        merged_stream.append(fw)

    while curr_l < len(left_column):
        merged_stream.append(left_column[curr_l])
        curr_l += 1
    while curr_r < len(right_column):
        merged_stream.append(right_column[curr_r])
        curr_r += 1

    return {
        "page_num": page_num,
        "blocks": merged_stream,
        "figures": figure_records,
        "has_unparsed_table": has_unparsed_table,
        "raw_text": page.get_text("text")
    }


def chunk_paragraphs_into_sections(
    doc_blocks_with_page: List[Tuple[int, Tuple[float, float, float, float, str]]],
    warnings: List[str]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Two-pass section segmentation, 4-case stub merging, and chunk generation.
    Returns (clean_sections, chunks, section_header_positions).
    """
    sections = []
    header_positions = []  # List of {section_id, page_num, y0}

    # Initial default section for Page 1 content prior to first header
    current_sec = {
        "section_id": "sec_00",
        "heading": "Abstract / Document Header",
        "section_type": "UNKNOWN",
        "priority": "LOW",
        "start_page": 1,
        "y0": 0.0,
        "raw_paragraphs": []
    }
    header_positions.append({"section_id": "sec_00", "page_num": 1, "y0": 0.0})

    for page_num, block in doc_blocks_with_page:
        text = block[4].strip()
        lines = text.splitlines()
        first_line = lines[0].strip() if lines else ""

        norm_line = normalize_heading_text(first_line)
        # Headings are concise titles, not full narrative sentences
        is_candidate_heading = (len(first_line.split()) <= 10 and len(first_line) <= 80)
        match = MAJOR_HEADING_REGEX.match(norm_line) if is_candidate_heading else None

        if match:
            sec_type, priority = classify_heading(norm_line)

            if sec_type == "DROP":
                # Finish previous section
                if current_sec["raw_paragraphs"]:
                    sections.append(current_sec)
                current_sec = {
                    "section_id": f"sec_{len(sections)+1:02d}",
                    "heading": first_line,
                    "section_type": "DROP",
                    "priority": "DROP",
                    "start_page": page_num,
                    "y0": block[1],
                    "raw_paragraphs": []
                }
                header_positions.append({"section_id": current_sec["section_id"], "page_num": page_num, "y0": block[1]})
                continue

            # Complete active section
            if current_sec["raw_paragraphs"]:
                sections.append(current_sec)

            new_sec_id = f"sec_{len(sections)+1:02d}"
            current_sec = {
                "section_id": new_sec_id,
                "heading": first_line,
                "section_type": sec_type,
                "priority": priority,
                "start_page": page_num,
                "y0": block[1],
                "raw_paragraphs": []
            }
            header_positions.append({"section_id": new_sec_id, "page_num": page_num, "y0": block[1]})

            # Append remainder of block
            rem_text = "\n".join(lines[1:]).strip()
            if rem_text:
                current_sec["raw_paragraphs"].append((page_num, rem_text))
        else:
            if current_sec["section_type"] != "DROP":
                current_sec["raw_paragraphs"].append((page_num, text))

    if current_sec["raw_paragraphs"] and current_sec["section_type"] != "DROP":
        sections.append(current_sec)

    if not sections:
        sections = [{
            "section_id": "sec_00",
            "heading": "Document Body (Fallback)",
            "section_type": "UNKNOWN",
            "priority": "LOW",
            "start_page": 1,
            "y0": 0.0,
            "raw_paragraphs": [(p, b[4]) for p, b in doc_blocks_with_page]
        }]

    # 4-Case Stub Merging (<100 tokens, never pollute SYNTHESIS)
    merged_sections = []
    for i, sec in enumerate(sections):
        total_tokens = sum(len(p[1].split()) for p in sec["raw_paragraphs"])
        if total_tokens < 100:
            prev_sec = merged_sections[-1] if merged_sections else None
            next_sec = sections[i + 1] if i + 1 < len(sections) else None

            # Case 1: prev exists and is not SYNTHESIS -> Merge backward
            if prev_sec and prev_sec["section_type"] != "SYNTHESIS":
                prev_sec["raw_paragraphs"].extend(sec["raw_paragraphs"])
                continue
            # Case 2: prev is SYNTHESIS, but next is not SYNTHESIS -> Merge forward
            elif prev_sec and prev_sec["section_type"] == "SYNTHESIS" and next_sec and next_sec["section_type"] != "SYNTHESIS":
                next_sec["raw_paragraphs"] = sec["raw_paragraphs"] + next_sec["raw_paragraphs"]
                continue
            # Case 3: Trapped between SYNTHESIS -> Keep standalone
            # Case 4: Top of document and next is SYNTHESIS -> Keep standalone
            else:
                merged_sections.append(sec)
        else:
            merged_sections.append(sec)

    # Generate Chunks (300-400 tokens, 0 overlap for pilot)
    all_chunks = []
    chunk_counter = 1

    for sec in merged_sections:
        if not sec["raw_paragraphs"]:
            continue

        buffer_text = []
        buffer_pages = []
        curr_tokens = 0

        for page_num, p_text in sec["raw_paragraphs"]:
            # Naive chemical subscript normalization (TiO₂ -> TiO2)
            norm_p = normalize_chemical_subscripts(p_text)
            p_tokens = len(norm_p.split())

            buffer_text.append(norm_p)
            buffer_pages.append(page_num)
            curr_tokens += p_tokens

            if curr_tokens >= 350:
                full_chunk_text = "\n\n".join(buffer_text)
                all_chunks.append({
                    "chunk_id": f"c_{chunk_counter:03d}",
                    "section_id": sec["section_id"],
                    "section_type": sec["section_type"],
                    "priority": sec["priority"],
                    "page_start": min(buffer_pages),
                    "page_end": max(buffer_pages),
                    "text": full_chunk_text,
                    "is_table": False,
                    "is_equation": is_equation_block(full_chunk_text),
                    "references_ids": extract_references_ids(full_chunk_text)
                })
                chunk_counter += 1
                buffer_text = []
                buffer_pages = []
                curr_tokens = 0

        if buffer_text:
            full_chunk_text = "\n\n".join(buffer_text)
            all_chunks.append({
                "chunk_id": f"c_{chunk_counter:03d}",
                "section_id": sec["section_id"],
                "section_type": sec["section_type"],
                "priority": sec["priority"],
                "page_start": min(buffer_pages),
                "page_end": max(buffer_pages),
                "text": full_chunk_text,
                "is_table": False,
                "is_equation": is_equation_block(full_chunk_text),
                "references_ids": extract_references_ids(full_chunk_text)
            })
            chunk_counter += 1

    # UNKNOWN Section Adaptive Promotion (Fix 8: >= 30%)
    unknown_chunks = [c for c in all_chunks if c["section_type"] == "UNKNOWN"]
    if len(unknown_chunks) / max(len(all_chunks), 1) >= 0.30:
        warnings.append("UNKNOWN section accounts for >=30% of document. Promoted priority to MED.")
        for c in unknown_chunks:
            c["priority"] = "MED"
        for s in merged_sections:
            if s["section_type"] == "UNKNOWN":
                s["priority"] = "MED"

    clean_sections = [{
        "section_id": s["section_id"],
        "heading": s["heading"],
        "section_type": s["section_type"],
        "priority": s["priority"]
    } for s in merged_sections]

    return clean_sections, all_chunks, header_positions


def assign_section_to_elements(
    elements: List[Dict[str, Any]],
    sections: List[Dict[str, Any]],
    header_positions: List[Dict[str, Any]]
):
    """
    Assign section_id and section_type to tables and figures deterministically (Fix 9 + Note B):
    - Nearest preceding page section
    - If same page: use heading y-threshold
    - Fallback to sec_00 / UNKNOWN if appearing prior to first heading
    """
    sec_type_lookup = {s["section_id"]: s["section_type"] for s in sections}
    sec_type_lookup["sec_00"] = "UNKNOWN"

    for elem in elements:
        e_page = elem["page_num"]
        e_y = elem.get("y0", 0.0)

        # Same-page headings
        same_page_headers = [h for h in header_positions if h["page_num"] == e_page]
        assigned_id = None

        if same_page_headers:
            same_page_headers.sort(key=lambda h: h["y0"])
            # Find the latest heading above the element
            above_headers = [h for h in same_page_headers if e_y >= h["y0"]]
            if above_headers:
                assigned_id = above_headers[-1]["section_id"]
            else:
                # Element is above all headings on this page -> assign to last heading on preceding page
                preceding = [h for h in header_positions if h["page_num"] < e_page]
                assigned_id = preceding[-1]["section_id"] if preceding else "sec_00"
        else:
            preceding = [h for h in header_positions if h["page_num"] < e_page]
            assigned_id = preceding[-1]["section_id"] if preceding else "sec_00"

        elem["section_id"] = assigned_id
        elem["section_type"] = sec_type_lookup.get(assigned_id, "UNKNOWN")


def classify_sections_with_llm(doc_text: str) -> List[Dict[str, str]]:
    """
    Sends the extracted text to an LLM using the configured API key in the environment.
    Prompts: "Given the following text from a scientific paper, return a JSON list of sections.
             Each section has a heading and the text that follows it. Preserve order. Do not invent sections."
    Returns a list of dicts: [{"heading": "...", "text": "..."}, ...]
    """
    gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not gemini_key:
        try:
            from dotenv import load_dotenv
            load_dotenv()
            gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        except Exception:
            pass
    if not gemini_key:
        for env_cand in [Path(".env"), Path(__file__).resolve().parent.parent / ".env"]:
            if env_cand.exists():
                try:
                    for line in env_cand.read_text(encoding="utf-8").splitlines():
                        if line.startswith("GEMINI_API_KEY="):
                            gemini_key = line.split("=", 1)[1].strip()
                            break
                except Exception:
                    pass
            if gemini_key:
                break

    openai_key = os.environ.get("OPENAI_API_KEY")
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")

    prompt = (
        "Given the following text from a scientific paper, return a JSON list of sections. "
        "Each section has a heading and the text that follows it. Preserve order. Do not invent sections.\n\n"
        "Rules:\n"
        "- Exclude front-matter (title, authors, affiliations, abstract, keywords, metadata, article info).\n"
        "- Exclude back-matter (funding, acknowledgements, conflict of interest, ORCID, author contributions, data availability, references).\n"
        "- Only include numbered or clearly-titled body sections (Introduction, Related Work, Methods, Results, Discussion, Conclusion, and their subsections).\n\n"
        f"Text:\n{doc_text}"
    )

    # 1. Google Gemini
    if gemini_key:
        try:
            from google import genai
            client = genai.Client(api_key=gemini_key)
            models_to_try = ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-latest"]
            for model_name in models_to_try:
                try:
                    resp = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=dict(response_mime_type="application/json")
                    )
                    raw = resp.text.strip()
                    if raw.startswith("```json"):
                        raw = raw[7:]
                    if raw.startswith("```"):
                        raw = raw[3:]
                    if raw.endswith("```"):
                        raw = raw[:-3]
                    raw = raw.strip()

                    try:
                        data = json.loads(raw)
                    except Exception:
                        data = json.loads(raw, strict=False)

                    if isinstance(data, list):
                        return data
                    elif isinstance(data, dict):
                        for k in ["sections", "data", "result"]:
                            if k in data and isinstance(data[k], list):
                                return data[k]
                except Exception as me:
                    logger.warning(f"[LLM Classifier] Model {model_name} failed: {me}")
                    continue
        except Exception as e:
            logger.warning(f"[LLM Classifier] Gemini API call error: {e}")

    # 2. OpenAI
    elif openai_key:
        try:
            import openai
            client = openai.OpenAI(api_key=openai_key)
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"}
            )
            raw = resp.choices[0].message.content.strip()
            data = json.loads(raw)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict):
                for k in ["sections", "data", "result"]:
                    if k in data and isinstance(data[k], list):
                        return data[k]
                return [data]
        except Exception as e:
            logger.warning(f"[LLM Classifier] OpenAI API call error: {e}")

    # 3. Anthropic
    elif anthropic_key:
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=anthropic_key)
            resp = client.messages.create(
                model="claude-3-5-haiku-20241022",
                max_tokens=4096,
                messages=[{"role": "user", "content": prompt}]
            )
            raw = resp.content[0].text.strip()
            if "```json" in raw:
                raw = raw.split("```json")[1].split("```")[0].strip()
            elif "```" in raw:
                raw = raw.split("```")[1].split("```")[0].strip()
            data = json.loads(raw)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict) and "sections" in data:
                return data["sections"]
        except Exception as e:
            logger.warning(f"[LLM Classifier] Anthropic API call error: {e}")

    else:
        logger.warning("[LLM Classifier] No LLM API key configured in environment (GEMINI_API_KEY, GOOGLE_API_KEY, OPENAI_API_KEY).")

    return []



def apply_llm_sections_to_result(base_result: Dict[str, Any], llm_sections: List[Dict[str, str]]) -> Dict[str, Any]:
    """
    Format LLM-detected sections and generate chunks following schema v0.1.
    Resolves chunk provenance page ranges and remaps table/figure section assignments.
    """
    clean_sections = []
    all_chunks = []
    chunk_counter = 1
    orig_docling_chunks = base_result.get("chunks", [])

    for idx, s in enumerate(llm_sections):
        heading = s.get("heading", f"Section {idx+1}").strip()
        text = s.get("text", "").strip()
        if not heading and not text:
            continue

        sec_id = f"sec_{idx+1:02d}"
        norm_h = normalize_heading_text(heading)
        sec_type, priority = classify_heading(norm_h)

        clean_sections.append({
            "section_id": sec_id,
            "heading": heading,
            "section_type": sec_type,
            "priority": priority
        })

        if sec_type == "DROP":
            continue

        words = text.split()
        if not words:
            continue

        for i in range(0, len(words), 350):
            chunk_slice = words[i:i+350]
            chunk_text = " ".join(chunk_slice)
            norm_chunk_text = normalize_chemical_subscripts(chunk_text)

            # Step 2: Match chunk page range against original Docling chunks
            page_start = None
            page_end = None

            # 1. Check if LLM section text is found as a substring in any Docling chunk
            for dc in orig_docling_chunks:
                dc_text = dc.get("text", "")
                if text and text in dc_text:
                    page_start = dc.get("page_start")
                    page_end = dc.get("page_end")
                    break

            # 2. Check if chunk text (or prefix/normalized) is found in any Docling chunk
            if page_start is None:
                for dc in orig_docling_chunks:
                    dc_text = dc.get("text", "")
                    if norm_chunk_text and norm_chunk_text in dc_text:
                        page_start = dc.get("page_start")
                        page_end = dc.get("page_end")
                        break
                    elif norm_chunk_text and len(norm_chunk_text) >= 40 and norm_chunk_text[:50].strip() in dc_text:
                        page_start = dc.get("page_start")
                        page_end = dc.get("page_end")
                        break
                    elif norm_chunk_text and len(norm_chunk_text) >= 30 and " ".join(norm_chunk_text[:40].split()).lower() in " ".join(dc_text.split()).lower():
                        page_start = dc.get("page_start")
                        page_end = dc.get("page_end")
                        break

            all_chunks.append({
                "chunk_id": f"c_{chunk_counter:03d}",
                "section_id": sec_id,
                "section_type": sec_type,
                "priority": priority,
                "page_start": page_start,
                "page_end": page_end,
                "text": norm_chunk_text,
                "is_table": False,
                "is_equation": is_equation_block(norm_chunk_text),
                "references_ids": extract_references_ids(norm_chunk_text)
            })
            chunk_counter += 1

    # Log chunk page resolution status
    none_count = sum(1 for c in all_chunks if c.get("page_start") is None)
    total_chunks = len(all_chunks)
    none_pct = (none_count / total_chunks * 100.0) if total_chunks > 0 else 0.0
    if none_pct > 30.0:
        logger.warning(f"[Provenance] {none_count}/{total_chunks} ({none_pct:.1f}%) chunks got None page numbers (> 30% threshold).")
    else:
        logger.info(f"[Provenance] Chunk page resolution: {none_count}/{total_chunks} ({none_pct:.1f}%) chunks got None.")

    # Step 3: Re-assign tables and figures after the rewrite
    header_positions = base_result.get("debug", {}).get("header_positions", [])
    old_sections = base_result.get("sections", [])
    old_id_to_heading = {s["section_id"]: s.get("heading", "") for s in old_sections}

    remap_lookup: Dict[str, str] = {}
    dropped_remap_count = 0
    last_matched_new_id = clean_sections[0]["section_id"] if clean_sections else "sec_01"

    for h in header_positions:
        old_id = h.get("section_id")
        h_title = h.get("heading") or old_id_to_heading.get(old_id, "")
        norm_old_title = normalize_heading_text(h_title)

        matched_new_id = None
        if norm_old_title:
            for ns in clean_sections:
                if normalize_heading_text(ns["heading"]) == norm_old_title:
                    matched_new_id = ns["section_id"]
                    break
            if not matched_new_id:
                for ns in clean_sections:
                    ns_norm = normalize_heading_text(ns["heading"])
                    if ns_norm and (norm_old_title in ns_norm or ns_norm in norm_old_title):
                        matched_new_id = ns["section_id"]
                        break

        if matched_new_id:
            remap_lookup[old_id] = matched_new_id
            last_matched_new_id = matched_new_id
        else:
            target_id = last_matched_new_id
            remap_lookup[old_id] = target_id
            dropped_remap_count += 1
            logger.info(f"[dropped_section_remap] Stale header {old_id} ('{h_title}') remapped to {target_id}")

    # Build remapped header positions
    remapped_header_positions = []
    for h in header_positions:
        old_id = h.get("section_id")
        new_id = remap_lookup.get(old_id, clean_sections[0]["section_id"] if clean_sections else "sec_01")
        remapped_header_positions.append({
            "section_id": new_id,
            "page_num": h.get("page_num", 1),
            "y0": h.get("y0", 0.0),
            "heading": h.get("heading", "")
        })

    # Call assign_section_to_elements on tables and figures
    if clean_sections and remapped_header_positions:
        assign_section_to_elements(base_result.get("tables", []), clean_sections, remapped_header_positions)
        assign_section_to_elements(base_result.get("figures", []), clean_sections, remapped_header_positions)

    # Sanity-check fallback so every table/figure has a valid section_id in clean_sections
    valid_sec_ids = {s["section_id"] for s in clean_sections}
    fallback_id = clean_sections[0]["section_id"] if clean_sections else "sec_01"
    fallback_type = clean_sections[0]["section_type"] if clean_sections else "UNKNOWN"
    for elem in base_result.get("tables", []) + base_result.get("figures", []):
        if elem.get("section_id") not in valid_sec_ids:
            elem["section_id"] = fallback_id
            elem["section_type"] = fallback_type

    logger.info(
        f"[Section Remap] Remapped {len(header_positions)} header positions: "
        f"{len(header_positions) - dropped_remap_count} matched, {dropped_remap_count} dropped/fallback."
    )

    base_result["sections"] = clean_sections
    base_result["chunks"] = all_chunks
    base_result["debug"]["sections_matched"] = len(clean_sections)
    base_result["debug"]["classifier_used"] = "llm"

    num_pages = base_result.get("metadata", {}).get("num_pages", 1)
    confidence = 1.0
    if num_pages > 4 and len(clean_sections) < 3:
        confidence -= 0.2
    elif num_pages <= 4 and len(clean_sections) < 1:
        confidence -= 0.1
    if len(all_chunks) < 5:
        confidence -= 0.2
    confidence = max(0.0, min(1.0, round(confidence, 2)))
    base_result["metadata"]["parse_confidence"] = confidence
    base_result["debug"]["parse_confidence"] = confidence

    return base_result


def parse_with_docling(pdf_path: str, debug_enabled: bool = False, output_dir: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """
    Parse a scientific PDF using Docling and return a dict matching schema_version 0.1.
    Returns None if Docling fails or yields zero sections.
    """
    try:
        from docling.document_converter import DocumentConverter
    except ImportError:
        logger.warning("Docling is not installed.")
        return None

    pdf_path_obj = Path(pdf_path)
    paper_stem = pdf_path_obj.stem
    logger.info(f"[Docling] Converting paper: {pdf_path_obj.name}")

    try:
        converter = DocumentConverter()
        res = converter.convert(str(pdf_path))
        doc = res.document
    except Exception as e:
        logger.warning(f"[Docling] Conversion error for {pdf_path_obj.name}: {e}")
        return None

    num_pages = len(doc.pages) if hasattr(doc, "pages") else 1
    warnings: List[str] = []

    # 1. Walk items to build sections and text paragraphs
    sections = []
    header_positions = []
    current_sec = {
        "section_id": "sec_00",
        "heading": "Abstract / Document Header",
        "section_type": "UNKNOWN",
        "priority": "LOW",
        "start_page": 1,
        "y0": 0.0,
        "raw_paragraphs": []
    }
    header_positions.append({"section_id": "sec_00", "page_num": 1, "y0": 0.0, "heading": "Abstract / Document Header"})

    doc_blocks_with_page = []
    for item, _ in doc.iterate_items():
        label_str = str(getattr(item, "label", "")).lower()
        text = getattr(item, "text", "").strip()
        if not text:
            continue

        page_no = 1
        y0 = 0.0
        if hasattr(item, "prov") and item.prov:
            page_no = getattr(item.prov[0], "page_no", 1)
            if hasattr(item.prov[0], "bbox"):
                y0 = getattr(item.prov[0].bbox, "t", 0.0)

        if "section_header" in label_str or "heading" in label_str:
            norm_line = normalize_heading_text(text)
            sec_type, priority = classify_heading(norm_line)

            if sec_type == "DROP":
                if current_sec["raw_paragraphs"]:
                    sections.append(current_sec)
                current_sec = {
                    "section_id": f"sec_{len(sections)+1:02d}",
                    "heading": text,
                    "section_type": "DROP",
                    "priority": "DROP",
                    "start_page": page_no,
                    "y0": y0,
                    "raw_paragraphs": []
                }
                header_positions.append({"section_id": current_sec["section_id"], "page_num": page_no, "y0": y0, "heading": text})
                continue

            if current_sec["raw_paragraphs"]:
                sections.append(current_sec)

            new_sec_id = f"sec_{len(sections)+1:02d}"
            current_sec = {
                "section_id": new_sec_id,
                "heading": text,
                "section_type": sec_type,
                "priority": priority,
                "start_page": page_no,
                "y0": y0,
                "raw_paragraphs": []
            }
            header_positions.append({"section_id": new_sec_id, "page_num": page_no, "y0": y0, "heading": text})
        elif label_str in ("text", "paragraph", "list_item", "caption", "formula"):
            if current_sec["section_type"] != "DROP":
                current_sec["raw_paragraphs"].append((page_no, text))
                doc_blocks_with_page.append((page_no, (0.0, y0, 0.0, 0.0, text)))

    if current_sec["raw_paragraphs"] and current_sec["section_type"] != "DROP":
        sections.append(current_sec)

    if not sections:
        return None

    # 2. Stub merging (<100 tokens, never pollute SYNTHESIS)
    merged_sections = []
    for i, sec in enumerate(sections):
        total_tokens = sum(len(p[1].split()) for p in sec["raw_paragraphs"])
        if total_tokens < 100:
            prev_sec = merged_sections[-1] if merged_sections else None
            next_sec = sections[i + 1] if i + 1 < len(sections) else None

            if prev_sec and prev_sec["section_type"] != "SYNTHESIS":
                prev_sec["raw_paragraphs"].extend(sec["raw_paragraphs"])
                continue
            elif prev_sec and prev_sec["section_type"] == "SYNTHESIS" and next_sec and next_sec["section_type"] != "SYNTHESIS":
                next_sec["raw_paragraphs"] = sec["raw_paragraphs"] + next_sec["raw_paragraphs"]
                continue
            else:
                merged_sections.append(sec)
        else:
            merged_sections.append(sec)

    # 3. Chunking (300-400 tokens, 0 overlap)
    all_chunks = []
    chunk_counter = 1
    for sec in merged_sections:
        if not sec["raw_paragraphs"]:
            continue
        buffer_text = []
        buffer_pages = []
        curr_tokens = 0
        for page_num, p_text in sec["raw_paragraphs"]:
            norm_p = normalize_chemical_subscripts(p_text)
            p_tokens = len(norm_p.split())
            buffer_text.append(norm_p)
            buffer_pages.append(page_num)
            curr_tokens += p_tokens

            if curr_tokens >= 350:
                full_chunk_text = "\n\n".join(buffer_text)
                all_chunks.append({
                    "chunk_id": f"c_{chunk_counter:03d}",
                    "section_id": sec["section_id"],
                    "section_type": sec["section_type"],
                    "priority": sec["priority"],
                    "page_start": min(buffer_pages),
                    "page_end": max(buffer_pages),
                    "text": full_chunk_text,
                    "is_table": False,
                    "is_equation": is_equation_block(full_chunk_text),
                    "references_ids": extract_references_ids(full_chunk_text)
                })
                chunk_counter += 1
                buffer_text = []
                buffer_pages = []
                curr_tokens = 0

        if buffer_text:
            full_chunk_text = "\n\n".join(buffer_text)
            all_chunks.append({
                "chunk_id": f"c_{chunk_counter:03d}",
                "section_id": sec["section_id"],
                "section_type": sec["section_type"],
                "priority": sec["priority"],
                "page_start": min(buffer_pages),
                "page_end": max(buffer_pages),
                "text": full_chunk_text,
                "is_table": False,
                "is_equation": is_equation_block(full_chunk_text),
                "references_ids": extract_references_ids(full_chunk_text)
            })
            chunk_counter += 1

    # 4. UNKNOWN Section Promotion
    unknown_chunks = [c for c in all_chunks if c["section_type"] == "UNKNOWN"]
    if len(unknown_chunks) / max(len(all_chunks), 1) >= 0.30:
        for c in unknown_chunks:
            c["priority"] = "MED"
        for s in merged_sections:
            if s["section_type"] == "UNKNOWN":
                s["priority"] = "MED"

    # 5. Extract tables with sanity checks
    tables_found = []
    if hasattr(doc, "tables"):
        for t_idx, tab in enumerate(doc.tables):
            page_no = tab.prov[0].page_no if tab.prov else 1
            bbox = [round(tab.prov[0].bbox.l, 2), round(tab.prov[0].bbox.t, 2), round(tab.prov[0].bbox.r, 2), round(tab.prov[0].bbox.b, 2)] if (tab.prov and hasattr(tab.prov[0], "bbox")) else [0.0, 0.0, 0.0, 0.0]
            num_rows = tab.data.num_rows if hasattr(tab.data, "num_rows") else (len(tab.data.grid) if hasattr(tab.data, "grid") else 0)
            num_cols = tab.data.num_cols if hasattr(tab.data, "num_cols") else (len(tab.data.grid[0]) if (hasattr(tab.data, "grid") and tab.data.grid) else 0)

            # Table sanity check (keep existing sanity check)
            if num_rows < 2 or num_cols < 2 or num_rows > 200:
                warnings.append(f"Page {page_no}: skipped table {t_idx} (invalid dimensions: {num_rows}x{num_cols})")
                continue

            try:
                md_str = tab.export_to_markdown(doc=doc)
            except Exception:
                md_str = tab.export_to_markdown() if hasattr(tab, "export_to_markdown") else ""

            caption = ""
            if hasattr(tab, "caption_text"):
                try:
                    caption = tab.caption_text(doc)
                except Exception:
                    caption = ""
            if not caption:
                caption = f"Table on Page {page_no}"

            tables_found.append({
                "table_id": f"T_p{page_no}_{t_idx+1}",
                "page_num": page_no,
                "bbox": bbox,
                "caption": caption,
                "markdown": md_str,
                "footnotes": [],
                "rows": num_rows,
                "cols": num_cols,
                "sub_batch": 1,
                "total_batches": 1,
                "y0": bbox[1]
            })

    # 6. Extract figures
    figures_found = []
    pics = getattr(doc, "pictures", getattr(doc, "figures", []))
    for p_idx, pic in enumerate(pics):
        page_no = pic.prov[0].page_no if pic.prov else 1
        bbox = [round(pic.prov[0].bbox.l, 2), round(pic.prov[0].bbox.t, 2), round(pic.prov[0].bbox.r, 2), round(pic.prov[0].bbox.b, 2)] if (pic.prov and hasattr(pic.prov[0], "bbox")) else [0.0, 0.0, 0.0, 0.0]
        figures_found.append({
            "fig_id": f"F_p{page_no}_{p_idx+1}",
            "page_num": page_no,
            "bbox": bbox,
            "y0": bbox[1]
        })

    clean_sections = [{
        "section_id": s["section_id"],
        "heading": s["heading"],
        "section_type": s["section_type"],
        "priority": s["priority"]
    } for s in merged_sections]

    # Assign sections to tables and figures
    assign_section_to_elements(tables_found, clean_sections, header_positions)
    assign_section_to_elements(figures_found, clean_sections, header_positions)

    # 7. Confidence calculation (keep existing formula)
    blocks_extracted = len(doc_blocks_with_page)
    confidence = 1.0
    if num_pages > 4 and len(clean_sections) < 3:
        confidence -= 0.2
    elif num_pages <= 4 and len(clean_sections) < 1:
        confidence -= 0.1
    if blocks_extracted < 20:
        confidence -= 0.2
    confidence = max(0.0, min(1.0, round(confidence, 2)))

    # Title
    doc_title = paper_stem
    if clean_sections and clean_sections[0]["heading"]:
        doc_title = clean_sections[0]["heading"]

    debug_file_path = None
    if debug_enabled and output_dir:
        debug_file_path = output_dir / f"{paper_stem}_debug.txt"
        with open(debug_file_path, "w", encoding="utf-8") as df:
            df.write(doc.export_to_markdown())

    res_dict = {
        "schema_version": SCHEMA_VERSION,
        "paper_id": paper_stem,
        "metadata": {
            "title": doc_title,
            "num_pages": num_pages,
            "is_scanned": False,
            "parse_confidence": confidence
        },
        "sections": clean_sections,
        "chunks": all_chunks,
        "tables": tables_found,
        "figures": figures_found,
        "debug": {
            "parser_used": "docling",
            "blocks_extracted": blocks_extracted,
            "tables_found": len(tables_found),
            "sections_matched": len(clean_sections),
            "has_unparsed_tables": False,
            "parse_confidence": confidence,
            "warnings": warnings,
            "header_positions": header_positions
        }
    }
    if debug_file_path:
        res_dict["debug"]["debug_file"] = str(debug_file_path)

    return res_dict


def parse_pdf_document(pdf_path: str, debug_enabled: bool = False, output_dir: Optional[Path] = None) -> Dict[str, Any]:
    """
    Parse a scientific PDF into structured JSON v0.1 format with full telemetry and error recovery.
    Tries Docling first; if it succeeds and produces non-empty sections, uses its output.
    Otherwise falls back to the existing PyMuPDF path.
    """
    pdf_path_obj = Path(pdf_path)
    paper_stem = pdf_path_obj.stem
    logger.info(f"Processing paper: {pdf_path_obj.name}")

    # 1. Try Docling first
    try:
        docling_result = parse_with_docling(pdf_path, debug_enabled=debug_enabled, output_dir=output_dir)
        if docling_result and docling_result.get("sections"):
            regex_section_count = len(docling_result["sections"])
            logger.info(f"[Docling] Successfully parsed {pdf_path_obj.name} with {regex_section_count} regex sections")

            # Call LLM section classifier after Docling extraction
            full_doc_text = "\n\n".join(c["text"] for c in docling_result.get("chunks", []))
            llm_sections = classify_sections_with_llm(full_doc_text)
            if len(llm_sections) > 2:
                logger.info(f"[LLM Classifier] Using {len(llm_sections)} sections detected by LLM")
                docling_result = apply_llm_sections_to_result(docling_result, llm_sections)
                docling_result["debug"]["sections_before_llm"] = regex_section_count
            else:
                logger.warning(
                    f"[LLM Classifier] LLM returned {len(llm_sections)} sections. "
                    f"Falling back to regex. This is a degraded run."
                )
                docling_result["debug"]["sections_before_llm"] = regex_section_count
                docling_result["debug"]["classifier_used"] = "regex_fallback"
                docling_result["debug"]["llm_failure_reason"] = "empty_or_too_few_sections"

            return docling_result
    except Exception as de:
        logger.warning(f"Docling parsing failed for {pdf_path_obj.name}: {de}. Falling back to PyMuPDF.")

    # 2. Existing PyMuPDF fallback path (kept unchanged)
    warnings: List[str] = []
    tables_found: List[Dict[str, Any]] = []
    figures_found: List[Dict[str, Any]] = []
    doc_blocks_with_page: List[Tuple[int, Tuple[float, float, float, float, str]]] = []
    page_raw_dump: Dict[int, str] = {}

    try:
        doc = fitz.open(pdf_path)
    except Exception as e:
        logger.error(f"Failed to open PDF {pdf_path}: {e}")
        return {
            "schema_version": SCHEMA_VERSION,
            "paper_id": paper_stem,
            "status": "failed_to_open",
            "error": str(e)
        }

    num_pages = len(doc)
    is_scanned = check_is_scanned_pdf(doc)
    if is_scanned:
        warnings.append("Document classified as scanned or lacking embedded digital text.")

    has_any_unparsed_tables = False
    blocks_extracted = 0

    # Threaded per-page processing with 30s timeout
    for doc_page_idx in range(num_pages):
        page_num = doc_page_idx + 1  # Immutable 1-indexed canvas page number

        def worker_page():
            p_layout = process_single_page_layout(doc, page_num, warnings)
            p_tables = extract_page_tables(doc[doc_page_idx], page_num, str(pdf_path), warnings)
            return p_layout, p_tables

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(worker_page)
            try:
                p_layout, p_tables = future.result(timeout=PAGE_TIMEOUT_SECONDS)
                if p_layout["has_unparsed_table"]:
                    has_any_unparsed_tables = True

                for b in p_layout["blocks"]:
                    doc_blocks_with_page.append((page_num, b))
                    blocks_extracted += 1

                for t in p_tables:
                    tables_found.append(t)

                for f in p_layout["figures"]:
                    figures_found.append(f)

                if debug_enabled:
                    page_raw_dump[page_num] = p_layout["raw_text"]

            except TimeoutError:
                warnings.append(f"Page {page_num}: Exceeded {PAGE_TIMEOUT_SECONDS}s timeout. Skipped.")
                logger.warning(f"Page {page_num} timed out. Skipped.")
            except Exception as pe:
                warnings.append(f"Page {page_num}: Exception: {pe}")
                logger.warning(f"Page {page_num} error: {pe}")

    # Chunking and Sectioning
    sections, chunks, header_positions = chunk_paragraphs_into_sections(doc_blocks_with_page, warnings)

    # Assign sections to tables and figures (Fix 9 + Note B)
    assign_section_to_elements(tables_found, sections, header_positions)
    assign_section_to_elements(figures_found, sections, header_positions)

    # Compute Adaptive parse_confidence Score (Fix 1)
    confidence = 1.0
    if is_scanned:
        confidence -= 0.5
    if num_pages > 4 and len(sections) < 3:
        confidence -= 0.2
    elif num_pages <= 4 and len(sections) < 1:
        confidence -= 0.1
    if has_any_unparsed_tables:
        confidence -= 0.1
    if blocks_extracted < 20:
        confidence -= 0.2
    confidence = max(0.0, min(1.0, round(confidence, 2)))

    # Title heuristic
    doc_title = paper_stem
    if doc_blocks_with_page:
        first_lines = doc_blocks_with_page[0][1][4].strip().splitlines()
        if first_lines:
            doc_title = first_lines[0]

    # Handle external debug file dump (Fix 10)
    debug_file_path = None
    if debug_enabled and output_dir:
        debug_file_path = output_dir / f"{paper_stem}_debug.txt"
        with open(debug_file_path, "w", encoding="utf-8") as df:
            for p_num, raw in page_raw_dump.items():
                df.write(f"=== PAGE {p_num} ===\n{raw}\n\n")

    doc.close()

    result = {
        "schema_version": SCHEMA_VERSION,
        "paper_id": paper_stem,
        "metadata": {
            "title": doc_title,
            "num_pages": num_pages,
            "is_scanned": is_scanned,
            "parse_confidence": confidence
        },
        "sections": sections,
        "chunks": chunks,
        "tables": tables_found,
        "figures": figures_found,
        "debug": {
            "blocks_extracted": blocks_extracted,
            "tables_found": len(tables_found),
            "sections_matched": len(sections),
            "has_unparsed_tables": has_any_unparsed_tables,
            "parse_confidence": confidence,
            "warnings": warnings
        }
    }
    if debug_file_path:
        result["debug"]["debug_file"] = str(debug_file_path)

    return result


def main():
    parser = argparse.ArgumentParser(description="PDF Ingestion Pipeline for Materials Science Literature")
    parser.add_argument("input_path", nargs="?", default=r"c:\Users\kyawz\Downloads\Research",
                        help="Path to PDF file or directory of PDFs")
    parser.add_argument("--output_dir", default=r"c:\Users\kyawz\Downloads\Research\output",
                        help="Directory to save output JSON files")
    parser.add_argument("--debug", action="store_true",
                        help="Enable raw page text dumping to separate _debug.txt files")
    args = parser.parse_args()

    # Check env var for debug as well (Fix 10)
    debug_active = args.debug or os.environ.get("PDF_INGEST_DEBUG") == "1"

    input_path = Path(args.input_path)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if input_path.is_file() and input_path.suffix.lower() == ".pdf":
        files_to_process = [input_path]
    elif input_path.is_dir():
        files_to_process = sorted([
            p for p in input_path.glob("*.pdf") if not p.name.startswith("_")
        ])
    else:
        logger.error(f"Invalid input path: {input_path}")
        return

    print(f"\n=======================================================")
    print(f" PDF Ingestion Pipeline (v{SCHEMA_VERSION}) - Processing {len(files_to_process)} file(s)")
    print(f" Output Directory: {out_dir}")
    print(f" Debug Dump: {'ENABLED' if debug_active else 'DISABLED'}")
    print(f"=======================================================\n")

    for idx, pdf_file in enumerate(files_to_process):
        try:
            res = parse_pdf_document(str(pdf_file), debug_enabled=debug_active, output_dir=out_dir)
            out_file = out_dir / f"{res['paper_id']}.json"
            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(res, f, indent=2, ensure_ascii=False)

            conf = res["metadata"]["parse_confidence"]
            sec_count = len(res["sections"])
            chunk_count = len(res["chunks"])
            tab_count = len(res["tables"])
            print(f"[{idx+1}/{len(files_to_process)}] OK: {pdf_file.name[:45]}...")
            print(f"       -> Conf: {conf} | Sections: {sec_count} | Chunks: {chunk_count} | Tables: {tab_count}")
        except Exception as e:
            print(f"[{idx+1}/{len(files_to_process)}] FAILED: {pdf_file.name}: {e}")


if __name__ == "__main__":
    main()
