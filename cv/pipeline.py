from cv import ocr
from io import BytesIO
from paddleocr import PaddleOCR
import numpy as np
from PIL import Image


class ScreenTextParser:
    def __init__(self):
        self.ocr = PaddleOCR(
            text_detection_model_name="PP-OCRv6_medium_det",
            text_recognition_model_name="PP-OCRv6_medium_rec",
            device="gpu:0",
            lang="japan",
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )

    def get_ocr(self):
        return self.ocr

    def parse_bytes(self, data: bytes) -> ocr.ParsedScreenText:

        if not data:
            raise ValueError("No data provided for parsing.")

        image = Image.open(BytesIO(data)).convert("RGB")
        img_np = np.array(image)[:, :, ::-1]

        results = self.ocr.predict(img_np)
        boxes = ocr.extract_boxes(results)
        return ocr.parse_text(boxes)
