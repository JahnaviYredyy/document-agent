"""OpenCV grid-line cell detection and OCR-box-to-cell table reconstruction."""

from statistics import median

import cv2
import numpy as np
from PIL import Image

from document_agent.documents.ocr_layout import reconstruct_layout_from_boxes


def _to_bgr_array(image) -> np.ndarray:
    """Convert a PIL Image or NumPy array into a BGR uint8 NumPy array."""
    if isinstance(image, Image.Image):
        rgb = np.array(image.convert("RGB"))
        return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    if isinstance(image, np.ndarray):
        if image.ndim == 2:
            return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        if image.shape[2] == 4:
            return cv2.cvtColor(image, cv2.COLOR_RGBA2BGR)
        return image.copy()
    raise TypeError(f"Unsupported image type: {type(image).__name__}")


def _remove_container_cells(cells: list[dict]) -> list[dict]:
    """Drop outer wrapper rectangles that contain two or more smaller cells."""
    if len(cells) <= 1:
        return cells

    keep: list[dict] = []
    for idx, outer in enumerate(cells):
        contained = 0
        for jdx, inner in enumerate(cells):
            if idx == jdx:
                continue
            if (
                inner["x0"] >= outer["x0"] - 4
                and inner["y0"] >= outer["y0"] - 4
                and inner["x1"] <= outer["x1"] + 4
                and inner["y1"] <= outer["y1"] + 4
                and inner["area"] < outer["area"] * 0.85
            ):
                contained += 1
                if contained >= 2:
                    break
        if contained < 2:
            keep.append(outer)
    return keep


def _dedupe_cells(cells: list[dict]) -> list[dict]:
    """Remove near-identical duplicate cell rectangles."""
    sorted_cells = sorted(cells, key=lambda c: c["area"])
    unique: list[dict] = []
    for cand in sorted_cells:
        is_dup = False
        for existing in unique:
            if (
                abs(cand["x0"] - existing["x0"]) <= 6
                and abs(cand["y0"] - existing["y0"]) <= 6
                and abs(cand["x1"] - existing["x1"]) <= 6
                and abs(cand["y1"] - existing["y1"]) <= 6
            ):
                is_dup = True
                break
        if not is_dup:
            unique.append(cand)
    return unique


def detect_table_cells(image) -> list[dict]:
    """
    Detect drawn rectangular cells (including merged cells) in a scanned image.

    Returns list of dicts: {x0, y0, x1, y1, area}.
    Returns [] when no meaningful bordered grid is found.
    """
    bgr = _to_bgr_array(image)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    img_h, img_w = gray.shape[:2]

    # Binary image where dark lines/text become white foreground.
    binary = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY_INV,
        blockSize=15,
        C=10,
    )

    # Extract horizontal and vertical grid lines.
    horiz_len = max(25, img_w // 35)
    vert_len = max(25, img_h // 45)

    horiz_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (horiz_len, 1))
    vert_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, vert_len))

    horiz_lines = cv2.morphologyEx(binary, cv2.MORPH_OPEN, horiz_kernel)
    vert_lines = cv2.morphologyEx(binary, cv2.MORPH_OPEN, vert_kernel)

    # Slightly dilate lines to close tiny gaps from scan noise.
    horiz_lines = cv2.dilate(
        horiz_lines,
        cv2.getStructuringElement(cv2.MORPH_RECT, (5, 2)),
        iterations=1,
    )
    vert_lines = cv2.dilate(
        vert_lines,
        cv2.getStructuringElement(cv2.MORPH_RECT, (2, 5)),
        iterations=1,
    )

    grid = cv2.bitwise_or(horiz_lines, vert_lines)
    inverted_grid = cv2.bitwise_not(grid)

    contours, _ = cv2.findContours(
        inverted_grid,
        cv2.RETR_LIST,
        cv2.CHAIN_APPROX_SIMPLE,
    )

    min_w = max(24, img_w // 60)
    min_h = max(16, img_h // 110)
    max_w = img_w * 0.98
    max_h = img_h * 0.96

    candidates: list[dict] = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if w < min_w or h < min_h:
            continue
        if w > max_w and h > max_h:
            continue
        if w > img_w * 0.99 or h > img_h * 0.95:
            continue
        area = w * h
        if area < 600:
            continue
        # Ensure contour actually fills most of its bounding rectangle (cell-like).
        cnt_area = cv2.contourArea(cnt)
        if cnt_area / max(1.0, area) < 0.70:
            continue
        candidates.append({
            "x0": float(x),
            "y0": float(y),
            "x1": float(x + w),
            "y1": float(y + h),
            "area": float(area),
        })

    cells = _remove_container_cells(_dedupe_cells(candidates))
    # Require at least a small grid (4+ cells) before treating the page as tabular.
    return cells if len(cells) >= 4 else []


def _format_cell_text(ocr_items: list[dict]) -> str:
    """Format all OCR text boxes belonging to a single cell cleanly."""
    if not ocr_items:
        return ""

    heights = [max(1.0, it["y1"] - it["y0"]) for it in ocr_items]
    median_h = median(heights) if heights else 12.0
    y_tol = max(4.0, median_h * 0.6)

    sorted_items = sorted(
        ocr_items,
        key=lambda it: ((it["y0"] + it["y1"]) / 2.0, it["x0"]),
    )
    lines: list[list[dict]] = []
    line_ys: list[float] = []

    for it in sorted_items:
        yc = (it["y0"] + it["y1"]) / 2.0
        if lines and abs(yc - line_ys[-1]) <= y_tol:
            lines[-1].append(it)
            line_ys[-1] = sum(
                (i["y0"] + i["y1"]) / 2.0 for i in lines[-1]
            ) / len(lines[-1])
        else:
            lines.append([it])
            line_ys.append(yc)

    rendered = []
    for line in lines:
        line.sort(key=lambda it: it["x0"])
        joined = " ".join(it["text"].strip() for it in line if it["text"].strip())
        if joined:
            rendered.append(joined)

    if len(rendered) > 1:
        return " / ".join(rendered)
    return rendered[0] if rendered else ""


def _format_cell_multiline(ocr_items: list[dict]) -> list[str]:
    """Return ordered text lines inside a single cell."""
    if not ocr_items:
        return []
    heights = [max(1.0, it["y1"] - it["y0"]) for it in ocr_items]
    median_h = median(heights) if heights else 12.0
    y_tol = max(4.0, median_h * 0.6)

    sorted_items = sorted(
        ocr_items,
        key=lambda it: ((it["y0"] + it["y1"]) / 2.0, it["x0"]),
    )
    lines: list[list[dict]] = []
    line_ys: list[float] = []
    for it in sorted_items:
        yc = (it["y0"] + it["y1"]) / 2.0
        if lines and abs(yc - line_ys[-1]) <= y_tol:
            lines[-1].append(it)
            line_ys[-1] = sum(
                (i["y0"] + i["y1"]) / 2.0 for i in lines[-1]
            ) / len(lines[-1])
        else:
            lines.append([it])
            line_ys.append(yc)

    result = []
    for line in lines:
        line.sort(key=lambda it: it["x0"])
        joined = " ".join(it["text"].strip() for it in line if it["text"].strip())
        if joined:
            result.append(joined)
    return result


def _group_cells_into_rows(cells: list[dict]) -> list[list[dict]]:
    """Group detected cells sharing the same top edge (horizontal row band)."""
    if not cells:
        return []

    heights = [c["y1"] - c["y0"] for c in cells]
    y_tol = max(8.0, min(20.0, median(heights) * 0.45))

    sorted_cells = sorted(cells, key=lambda c: (c["y0"], c["x0"]))
    rows: list[list[dict]] = []
    row_ys: list[float] = []

    for cell in sorted_cells:
        if rows and abs(cell["y0"] - row_ys[-1]) <= y_tol:
            rows[-1].append(cell)
            row_ys[-1] = sum(c["y0"] for c in rows[-1]) / len(rows[-1])
        else:
            rows.append([cell])
            row_ys.append(cell["y0"])

    for row in rows:
        row.sort(key=lambda c: c["x0"])
    return rows


def _cluster_positions(values: list[float], tol: float = 14.0) -> list[float]:
    """Cluster nearby x-coordinates into canonical column boundaries."""
    if not values:
        return []
    sorted_vals = sorted(values)
    clusters: list[list[float]] = [[sorted_vals[0]]]
    for val in sorted_vals[1:]:
        if val - clusters[-1][-1] <= tol:
            clusters[-1].append(val)
        else:
            clusters.append([val])
    return [sum(cluster) / len(cluster) for cluster in clusters]


def _render_grid_table_band(row_group: list[list[dict]]) -> str:
    """
    Render a contiguous group of multi-column rows as a Markdown table,
    preserving empty cells and merging stacked header rows cleanly.
    """
    all_x0 = [c["x0"] for row in row_group for c in row]
    col_x0s = _cluster_positions(all_x0, tol=16.0)
    num_cols = len(col_x0s)
    if num_cols < 2:
        return ""

    def _col_index(x0: float) -> int:
        return min(range(num_cols), key=lambda idx: abs(col_x0s[idx] - x0))

    grid_rows: list[list[str]] = []
    for row in row_group:
        values = [""] * num_cols
        for cell in row:
            c_idx = _col_index(cell["x0"])
            text = _format_cell_text(cell["items"])
            if text:
                values[c_idx] = (
                    f"{values[c_idx]} {text}".strip()
                    if values[c_idx]
                    else text
                )
        if any(values):
            grid_rows.append(values)

    if not grid_rows:
        return ""

    # Merge stacked 2-row headers when row 1 is text-only (e.g. Rate | Amount).
    if len(grid_rows) >= 3:
        first, second = grid_rows[0], grid_rows[1]
        second_nonempty = [c for c in second if c.strip()]
        second_is_subheader = bool(second_nonempty) and not any(
            any(ch.isdigit() for ch in c) for c in second_nonempty
        )
        if second_is_subheader:
            merged_header = list(first)
            last_parent = ""
            for col_idx in range(num_cols):
                parent = first[col_idx].strip()
                sub = second[col_idx].strip()
                if parent:
                    last_parent = parent
                if parent and sub:
                    merged_header[col_idx] = f"{parent} {sub}"
                elif sub:
                    merged_header[col_idx] = (
                        f"{last_parent} {sub}".strip() if last_parent else sub
                    )
            grid_rows = [merged_header] + grid_rows[2:]

    # Format as clean Markdown table (preserving empty cells so columns never shift).
    md_lines = [
        "| " + " | ".join(cell.replace("|", "/") for cell in grid_rows[0]) + " |",
        "| " + " | ".join(["---"] * num_cols) + " |",
    ]
    for row in grid_rows[1:]:
        md_lines.append(
            "| " + " | ".join(cell.replace("|", "/") for cell in row) + " |"
        )
    return "\n".join(md_lines)


def _format_isolated_cell(
    cell: dict,
    preserve_box_boundaries: bool = False,
) -> str:
    """
    Format a standalone form/label cell cleanly.

    Uses coordinate-based layout inside the cell first so borderless sub-columns
    (e.g. 'Invoice No.' and 'e-Way Bill No.' sharing one box) pair accurately
    without ever mixing with neighboring cells.
    """
    items = cell.get("items") or []
    if not items:
        return ""

    if len(items) >= 4:
        sub_layout = reconstruct_layout_from_boxes(
            items,
            preserve_box_boundaries=preserve_box_boundaries,
        )
        if sub_layout:
            return sub_layout

    lines = _format_cell_multiline(items)
    if not lines:
        return ""
    if (
        len(lines) == 2
        and len(lines[0]) <= 35
        and not any(c.isdigit() for c in lines[0])
    ):
        return f"{lines[0]}: {lines[1]}"
    return " | ".join(lines)


def reconstruct_text_with_table_grid(
    image,
    ocr_items: list[dict],
    preserve_box_boundaries: bool = False,
) -> str:
    """
    Reconstruct page text using real OpenCV-detected grid cells when present.

    - Maps each OCR text box into its exact containing cell (no extra OCR pass!).
    - Keeps multi-column table rows aligned with empty placeholders.
    - Isolates form/label boxes so adjacent columns never mix.
    - Falls back to coordinate-based layout reconstruction for non-table areas.
    """
    if not ocr_items:
        return ""

    cells = detect_table_cells(image)
    if not cells:
        return reconstruct_layout_from_boxes(
            ocr_items,
            preserve_box_boundaries=preserve_box_boundaries,
        )

    for cell in cells:
        cell["items"] = []

    unassigned: list[dict] = []
    # Sort smallest-first so each OCR box maps into the tightest containing cell.
    sorted_cells = sorted(cells, key=lambda c: c["area"])

    for item in ocr_items:
        cx = (float(item["x0"]) + float(item["x1"])) / 2.0
        cy = (float(item["y0"]) + float(item["y1"])) / 2.0
        placed = False
        for cell in sorted_cells:
            if (
                cell["x0"] - 3 <= cx <= cell["x1"] + 3
                and cell["y0"] - 3 <= cy <= cell["y1"] + 3
            ):
                cell["items"].append({
                    "text": str(item["text"]).strip(),
                    "x0": float(item["x0"]),
                    "y0": float(item["y0"]),
                    "x1": float(item["x1"]),
                    "y1": float(item["y1"]),
                })
                placed = True
                break
        if not placed:
            unassigned.append(item)

    # Keep non-empty cells that actually captured text.
    active_cells = [c for c in cells if c["items"]]
    if len(active_cells) < 3:
        return reconstruct_layout_from_boxes(
            ocr_items,
            preserve_box_boundaries=preserve_box_boundaries,
        )

    # Render contiguous cell rows, detecting true multi-column data tables (3+ cols).
    rows = _group_cells_into_rows(active_cells)
    blocks: list[tuple[float, str]] = []

    idx = 0
    while idx < len(rows):
        row = rows[idx]
        row_y = min(c["y0"] for c in row)

        # Detect consecutive multi-column rows that share tabular alignment (4+ cols
        # or 3+ cols with short single-line values across >= 2 rows).
        if len(row) >= 4:
            table_rows = [row]
            j = idx + 1
            while j < len(rows):
                next_row = rows[j]
                prev_y1 = max(c["y1"] for c in table_rows[-1])
                next_y0 = min(c["y0"] for c in next_row)
                # Stop merging tables when there is a large vertical gap.
                if next_y0 - prev_y1 > 40:
                    break
                if len(next_row) >= 2:
                    table_rows.append(next_row)
                    j += 1
                else:
                    break

            if len(table_rows) >= 2:
                md_table = _render_grid_table_band(table_rows)
                if md_table:
                    blocks.append((row_y, md_table))
                    idx = j
                    continue

        # Render form/summary cells individually so values stay glued to their label.
        cell_texts = [
            _format_isolated_cell(
                cell,
                preserve_box_boundaries=preserve_box_boundaries,
            )
            for cell in row
        ]
        cell_texts = [t for t in cell_texts if t]
        if cell_texts:
            blocks.append((row_y, "\n".join(cell_texts)))
        idx += 1

    # Add non-table OCR regions (titles, headers, footers) in reading order.
    if unassigned:
        # Group unassigned items by vertical gap so title & footer stay in place.
        heights = [max(1.0, float(it["y1"]) - float(it["y0"])) for it in unassigned]
        gap_break = max(30.0, median(heights) * 2.0)
        sorted_un = sorted(
            unassigned,
            key=lambda it: (float(it["y0"]), float(it["x0"])),
        )
        groups: list[list[dict]] = [[sorted_un[0]]]
        for it in sorted_un[1:]:
            if float(it["y0"]) - max(float(x["y1"]) for x in groups[-1]) > gap_break:
                groups.append([it])
            else:
                groups[-1].append(it)
        for grp in groups:
            grp_text = reconstruct_layout_from_boxes(
                grp,
                preserve_box_boundaries=preserve_box_boundaries,
            )
            if grp_text:
                blocks.append((min(float(x["y0"]) for x in grp), grp_text))

    blocks.sort(key=lambda pair: pair[0])
    return "\n\n".join(text for _, text in blocks if text).strip()
