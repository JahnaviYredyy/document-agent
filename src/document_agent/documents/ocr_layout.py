"""Reconstruct lines, columns, and label-value pairs from word/box coordinates."""

from statistics import median


def _box_center_y(item: dict) -> float:
    return (item["y0"] + item["y1"]) / 2.0


def _box_height(item: dict) -> float:
    return max(1.0, item["y1"] - item["y0"])


def _group_into_lines(items: list[dict]) -> list[list[dict]]:
    """Group OCR/PDF boxes into horizontal reading lines."""
    if not items:
        return []

    heights = [_box_height(item) for item in items]
    median_h = median(heights) if heights else 12.0
    y_tolerance = max(4.0, median_h * 0.6)

    sorted_items = sorted(items, key=lambda it: (_box_center_y(it), it["x0"]))
    lines: list[list[dict]] = []
    line_ys: list[float] = []

    for item in sorted_items:
        yc = _box_center_y(item)
        if lines and abs(yc - line_ys[-1]) <= y_tolerance:
            lines[-1].append(item)
            # Rolling average keeps slightly tilted scans grouped correctly.
            line_ys[-1] = sum(_box_center_y(i) for i in lines[-1]) / len(lines[-1])
        else:
            lines.append([item])
            line_ys.append(yc)

    for line in lines:
        line.sort(key=lambda it: it["x0"])

    return lines


def _split_line_into_segments(
    line: list[dict],
    gap_threshold: float,
    preserve_box_boundaries: bool = False,
) -> list[dict]:
    """
    Build column segments for a line.

    - Word-level engines (Tesseract/PyMuPDF): merge nearby words into segments
      split by horizontal column gaps.
    - Phrase/cell-level engines (RapidOCR): keep each detected box separate so
      tightly spaced table columns (e.g. 'e-Way Bill No.' | 'Dated') never merge.
    """
    if not line:
        return []

    if preserve_box_boundaries:
        return [
            {
                "text": item["text"].strip(),
                "x0": item["x0"],
                "x1": item["x1"],
                "y0": item["y0"],
                "y1": item["y1"],
            }
            for item in line
            if item["text"].strip()
        ]

    segments: list[dict] = []
    current = [line[0]]

    for item in line[1:]:
        gap = item["x0"] - current[-1]["x1"]
        if gap > gap_threshold:
            segments.append({
                "text": " ".join(part["text"] for part in current).strip(),
                "x0": current[0]["x0"],
                "x1": current[-1]["x1"],
                "y0": min(part["y0"] for part in current),
                "y1": max(part["y1"] for part in current),
            })
            current = [item]
        else:
            current.append(item)

    segments.append({
        "text": " ".join(part["text"] for part in current).strip(),
        "x0": current[0]["x0"],
        "x1": current[-1]["x1"],
        "y0": min(part["y0"] for part in current),
        "y1": max(part["y1"] for part in current),
    })
    return [seg for seg in segments if seg["text"]]


def _is_label_segment(text: str) -> bool:
    """True for short text phrases that look like form/table field labels."""
    txt = text.strip()
    if not txt or len(txt) > 35:
        return False
    words = txt.split()
    if len(words) > 5:
        return False
    if any(ch.isdigit() for ch in txt):
        return False
    alpha_count = sum(1 for ch in txt if ch.isalpha())
    return alpha_count >= 2


def _is_value_like(text: str) -> bool:
    """True for codes, numbers, dates, IDs, or short ALL-CAPS values."""
    txt = text.strip()
    if not txt:
        return False
    if any(ch.isdigit() for ch in txt):
        return True
    letters = [ch for ch in txt if ch.isalpha()]
    if letters and len(txt.split()) <= 4 and all(ch.isupper() for ch in letters):
        return True
    return False


def _pair_aligned_columns(
    label_segs: list[dict],
    value_segs: list[dict],
    median_h: float,
) -> tuple[list[str], set[int], set[int]]:
    """
    Pair individual vertically-aligned (label, value) boxes between two adjacent lines.

    Works even when another unrelated column (e.g. a left-side address) shares
    the same horizontal band, and prevents adjacent table columns from merging.
    """
    x_tol = max(18.0, median_h * 0.9)
    pairs: list[str] = []
    used_labels: set[int] = set()
    used_values: set[int] = set()

    for l_idx, lbl in enumerate(label_segs):
        if not _is_label_segment(lbl["text"]):
            continue

        best_v_idx = None
        best_dist = float("inf")
        for v_idx, val in enumerate(value_segs):
            if v_idx in used_values:
                continue
            if not _is_value_like(val["text"]):
                continue
            # Value must sit directly under label (aligned left edge or tight overlap).
            left_diff = abs(val["x0"] - lbl["x0"])
            overlaps = not (val["x1"] < lbl["x0"] - 4 or val["x0"] > lbl["x1"] + 4)
            if not overlaps:
                continue
            if left_diff <= x_tol and left_diff < best_dist:
                best_dist = left_diff
                best_v_idx = v_idx

        if best_v_idx is not None:
            pairs.append(f"{lbl['text']}: {value_segs[best_v_idx]['text']}")
            used_labels.add(l_idx)
            used_values.add(best_v_idx)

    return pairs, used_labels, used_values


def reconstruct_layout_from_boxes(
    items: list[dict],
    preserve_box_boundaries: bool = False,
) -> str:
    """
    Turn word/cell boxes ({text, x0, y0, x1, y1}) into layout-preserving text.

    - Keeps real line breaks and blank lines between paragraphs.
    - Separates distinct columns with ' | '.
    - Pairs vertically-aligned form/table labels with the exact value below them.
    """
    cleaned = [
        {
            "text": str(it["text"]).strip(),
            "x0": float(it["x0"]),
            "y0": float(it["y0"]),
            "x1": float(it["x1"]),
            "y1": float(it["y1"]),
        }
        for it in items
        if str(it.get("text", "")).strip()
    ]
    if not cleaned:
        return ""

    heights = [_box_height(it) for it in cleaned]
    median_h = median(heights) if heights else 12.0
    col_gap = max(14.0, median_h * 1.25)
    para_gap = max(10.0, median_h * 1.1)

    raw_lines = _group_into_lines(cleaned)
    line_segments = [
        _split_line_into_segments(
            line,
            gap_threshold=col_gap,
            preserve_box_boundaries=preserve_box_boundaries,
        )
        for line in raw_lines
    ]

    output_lines: list[str] = []
    consumed_next: set[int] = set()
    prev_y1: float | None = None

    for i, segs in enumerate(line_segments):
        if not segs:
            continue

        # Remove segments already emitted as paired values from the previous line.
        active_segs = [
            seg for idx, seg in enumerate(segs) if (i, idx) not in consumed_next
        ]
        if not active_segs:
            continue

        cur_y0 = min(s["y0"] for s in active_segs)
        if prev_y1 is not None and (cur_y0 - prev_y1) > para_gap:
            if output_lines and output_lines[-1] != "":
                output_lines.append("")

        # Try pairing aligned (label, value) columns with the next line.
        paired_lines: list[str] = []
        used_labels: set[int] = set()
        if i + 1 < len(line_segments):
            next_segs = line_segments[i + 1]
            if next_segs:
                next_y0 = min(s["y0"] for s in next_segs)
                cur_y1 = max(s["y1"] for s in active_segs)
                if (next_y0 - cur_y1) <= max(40.0, median_h * 2.5):
                    paired_lines, used_labels, used_values = _pair_aligned_columns(
                        active_segs,
                        next_segs,
                        median_h=median_h,
                    )
                    if paired_lines:
                        for v_idx in used_values:
                            consumed_next.add((i + 1, v_idx))

        # Emit any unpaired segments on this line (e.g. left-side address) normally.
        leftover_segs = [
            seg["text"]
            for idx, seg in enumerate(active_segs)
            if idx not in used_labels
        ]
        if leftover_segs:
            output_lines.append(" | ".join(leftover_segs))
        if paired_lines:
            output_lines.extend(paired_lines)

        prev_y1 = max(s["y1"] for s in active_segs)

    return "\n".join(output_lines).strip()


def format_pymupdf_table_rows(rows: list[list[str | None]]) -> list[str]:
    """Convert extracted table rows into clean lines, keeping cell boundaries."""
    formatted: list[str] = []
    for row in rows:
        cells = [
            " ".join(str(cell).split()).strip()
            for cell in row
            if cell is not None and str(cell).strip()
        ]
        if not cells:
            continue
        formatted.append(" | ".join(cells))
    return formatted
