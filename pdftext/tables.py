from typing import List
import numpy as np

from pdftext.postprocessing import sort_blocks
from pdftext.schema import Page, Bbox, Tables


def get_dynamic_gap_thresh(page: Page, img_size: list, default_thresh=.01, min_chars=100):
    space_dists = []
    for block in page["blocks"]:
        for line in block["lines"]:
            for span in line["spans"]:
                for i in range(1, len(span["chars"])):
                    char1 = span["chars"][i + 1]
                    char2 = span["chars"][i]
                    if page["rotation"] == 90:
                        space_dists.append((char2["bbox"][0] + char1["bbox"][2]) / img_size[0])
                    elif page["rotation"] == 180:
                        space_dists.append((char2["bbox"][1] - char1["bbox"][3]) / img_size[1])
                    elif page["rotation"] == 270:
                        space_dists.append((char1["bbox"][0] - char2["bbox"][2]) / img_size[0])
                    else:
                        space_dists.append((char1["bbox"][1] - char2["bbox"][3]) / img_size[1])
    cell_gap_thresh = np.percentile(space_dists, 80) if len(space_dists) > min_chars else default_thresh
    return cell_gap_thresh


def is_same_span(bbox, curr_box, img_size, space_thresh, rotation):
    def normalized_diff(a, b, dimension, mult=1, use_abs=True):
        func = abs if use_abs else lambda x: x
        return func(a - b) / img_size[dimension] < space_thresh * mult

    if rotation == 90:
        return all([
            normalized_diff(bbox[0], curr_box[0], 0, use_abs=False),
            normalized_diff(bbox[1], curr_box[3], 1),
            normalized_diff(bbox[0], curr_box[0], 0, mult=5)
        ])
    elif rotation == 180:
        return all([
            normalized_diff(bbox[2], curr_box[0], 0, use_abs=False),
            normalized_diff(bbox[1], curr_box[1], 1),
            normalized_diff(bbox[2], curr_box[0], 1, mult=5)
        ])
    elif rotation == 270:
        return all([
            normalized_diff(bbox[0], curr_box[0], 0, use_abs=False),
            normalized_diff(bbox[3], curr_box[1], 1),
            normalized_diff(bbox[0], curr_box[0], 1, mult=5)
        ])
    else:  # 0 or default case
        return all([
            normalized_diff(bbox[0], curr_box[2], 0, use_abs=False),
            normalized_diff(bbox[1], curr_box[1], 1),
            normalized_diff(bbox[0], curr_box[2], 1, mult=5)
        ])


def table_cell_text(tables: List[List[int]], page: Page, img_size: list,
    table_thresh=0.8, space_thresh=0.01) -> Tables:
    """TODO: Implement this function"""
    result = []
    rotation = page.get("rotation", 0)
    
    for table in tables:
        cell_texts = []
        for cell in table:
            cell_bbox = cell  # [x0, y0, x1, y1]
            cell_chars = []
            
            # Find all characters within this cell
            for block in page.get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        for char in span.get("chars", []):
                            char_bbox = char.get("bbox", [])
                            if char_bbox:
                                # Check if character is within cell bbox
                                if (char_bbox[0] >= cell_bbox[0] and char_bbox[1] >= cell_bbox[1] and
                                    char_bbox[2] <= cell_bbox[2] and char_bbox[3] <= cell_bbox[3]):
                                    cell_chars.append(char)
            
            # Sort characters by position
            if rotation == 90:
                cell_chars.sort(key=lambda c: (c["bbox"][1], -c["bbox"][2]))
            elif rotation == 180:
                cell_chars.sort(key=lambda c: (-c["bbox"][0], -c["bbox"][2]))
            elif rotation == 270:
                cell_chars.sort(key=lambda c: (-c["bbox"][1], c["bbox"][2]))
            else:
                cell_chars.sort(key=lambda c: (c["bbox"][0], c["bbox"][1]))
            
            # Group characters into spans
            span_groups = []
            if cell_chars:
                current_group = [cell_chars[0]]
                for i in range(1, len(cell_chars)):
                    prev_char = cell_chars[i - 1]["bbox"]
                    curr_char = cell_chars[i]["bbox"]
                    if is_same_span(prev_char, curr_char, img_size, space_thresh, rotation):
                        current_group.append(cell_chars[i])
                    else:
                        span_groups.append(current_group)
                        current_group = [cell_chars[i]]
                span_groups.append(current_group)
            
            # Extract text from each span group
            cell_text = ""
            for span_group in span_groups:
                span_text = "".join(char.get("text", "") or char.get("char", "") for char in span_group)
                cell_text += span_text + " "
            
            cell_texts.append(cell_text.strip())
        
        result.append(cell_texts)
    
    return result