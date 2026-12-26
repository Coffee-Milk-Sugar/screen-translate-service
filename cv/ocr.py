import argparse
import json
from dataclasses import asdict, dataclass, field
from statistics import median
from datetime import datetime
from paddleocr import PaddleOCR


@dataclass
class OcrBox:
    text: str
    score: float
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def y_center(self) -> float:
        return (self.y1 + self.y2) / 2.0

    @property
    def height(self) -> float:
        return max(1.0, self.y2 - self.y1)


@dataclass
class ParsedScreenText:
    full_text: str = ""          # Joined in reading order, ready for the SLM
    # Individual rows (debugging purpose)
    lines: list[str] = field(default_factory=list)
    boxes: list[OcrBox] = field(default_factory=list)


def extract_boxes(results, min_score: float = 0.50) -> list[OcrBox]:
    """Deconstruct OCR results into OcrBox list"""
    boxes: list[OcrBox] = []
    for res in results or []:
        texts = res.get("rec_texts", []) if isinstance(
            res, dict) else getattr(res, "rec_texts", [])
        scores = res.get("rec_scores", []) if isinstance(
            res, dict) else getattr(res, "rec_scores", [])
        rec_boxes = res.get("rec_boxes", []) if isinstance(
            res, dict) else getattr(res, "rec_boxes", [])

        if texts is None or scores is None or rec_boxes is None:
            continue

        for text, score, box in zip(texts, scores, rec_boxes):
            clean = str(text).strip()
            conf = float(score)
            if not clean or conf < min_score:
                continue
            x1, y1, x2, y2 = [float(v) for v in box]
            boxes.append(OcrBox(text=clean, score=conf,
                                x1=x1, y1=y1, x2=x2, y2=y2))
    return boxes


def group_boxes_into_rows(boxes: list[OcrBox]) -> list[list[OcrBox]]:
    """Group boxes of similar vertical height into the same row"""
    if not boxes:
        return []

    sorted_boxes = sorted(boxes, key=lambda b: b.y_center)
    y_tolerance = median(b.height for b in sorted_boxes) * 0.55

    rows: list[list[OcrBox]] = []
    current_row: list[OcrBox] = [sorted_boxes[0]]

    for box in sorted_boxes[1:]:
        row_y = sum(b.y_center for b in current_row) / len(current_row)
        if abs(box.y_center - row_y) <= y_tolerance:
            current_row.append(box)
        else:
            rows.append(sorted(current_row, key=lambda b: b.x1))
            current_row = [box]

    rows.append(sorted(current_row, key=lambda b: b.x1))
    return rows


def parse_text(boxes: list[OcrBox]) -> ParsedScreenText:
    rows = group_boxes_into_rows(boxes)
    lines = ["".join(b.text for b in row) for row in rows]

    return ParsedScreenText(
        full_text="\n".join(lines),
        lines=lines,
        boxes=boxes
    )
