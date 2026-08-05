class ParserRegistry:
    def __init__(self, preview_generator):
        self.registry = {
            ".pdf": preview_generator.pdf_to_webp,
            ".docx": preview_generator.docs_to_webp,
            ".jpg": preview_generator.image_to_webp,
            ".png": preview_generator.image_to_webp,
            ".jpeg": preview_generator.image_to_webp
        }

    def get_parser(self, extension):
        return self.registry.get(extension)
    