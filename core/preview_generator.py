import sys
from pathlib import Path

import fitz
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from parsers.docxparser import DocxParser
from core.file_record import FileRecord
from core.errors import *
from core.registry import ParserRegistry

class PreviewGenerator:
    def __init__(self):
        self._PATH = Path(__file__).resolve().parent
        self._output_path = self._PATH / "previews" 
        self._preview_size = 530
        self.registry = ParserRegistry(self)

    def _save_preview(self, image, out_file):
        if image.mode != "RGB":
            image = image.convert("RGB")

        out_file.parent.mkdir(parents=True, exist_ok=True)

        canvas = Image.new("RGB", (self._preview_size, self._preview_size), "white")
        preview = ImageOps.contain(image, (self._preview_size, self._preview_size))
        offset = ((self._preview_size - preview.width) // 2, (self._preview_size - preview.height) // 2)
        canvas.paste(preview, offset)
        canvas.save(out_file, "WEBP", quality=75)
        return canvas

    def pdf_to_webp(self, pdf_path, UUID):
        # Open the PDF
        doc = fitz.open(pdf_path)

        # Grab the first page (index 0)
        page = doc.load_page(0) 

        # Render the page to a pixmap and downscale it to fit a small preview canvas
        pix = page.get_pixmap(dpi=140)
        pil_image = pix.pil_image()

        self._output_path.mkdir(parents=True, exist_ok=True)
        out_file = self._output_path / "pdfs" / f"{UUID}.webp"
        self._save_preview(pil_image, out_file)
        doc.close()
        return out_file
    
    def image_to_webp(self, img_path, UUID):
        with Image.open(img_path) as image:
            if image.mode in ("RGBA", "P"):
                image = image.convert("RGBA")

            image = image.convert("RGB")

            out_dir = self._output_path / "images"
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / f"{UUID}.webp"
            self._save_preview(image, out_file)

        return out_file

    def docs_to_webp(self, docs_path, UUID):
        out_dir = self._output_path / "docs"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"{UUID}.webp"

        parser = DocxParser(docs_path)
        parser.generate_webp_preview(out_file, width=self._preview_size, height=self._preview_size)

        return out_file
    
    def generate(self, record: FileRecord):
        parser = self.registry.get_parser(record.extension)

        if not parser:
            raise UnsupportFileError(record.extension)

        return parser(record.path, record.uuid)
        