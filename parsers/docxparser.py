import logging
import zipfile
import xml.etree.ElementTree as ET
import io
from PIL import Image, ImageDraw, ImageFont

log = logging.getLogger(__name__)


class DocxParser:
    def __init__(self, file_path):
        self.file_path = file_path
        # OOXML Namespaces
        self.ns = {
            'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
            'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
            'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
            'rel': 'http://schemas.openxmlformats.org/package/2006/relationships'
        }

    def _get_image_mapping(self, docx_zip):
        """Maps relationship IDs to internal image paths."""
        mapping = {}
        try:
            rels_xml = docx_zip.read('word/_rels/document.xml.rels')
            tree = ET.fromstring(rels_xml)
            for rel in tree.findall('.//rel:Relationship', self.ns):
                if 'image' in rel.get('Type', ''):
                    mapping[rel.get('Id')] = 'word/' + rel.get('Target')
        except KeyError:
            pass # No images or rels file missing
        return mapping

    def _load_fonts(self):
        """Attempts to load TTF fonts for structure rendering, falls back to default."""
        fonts = {}
        try:
            # Try to load a standard system font to show size/weight differences
            fonts['regular'] = ImageFont.truetype("arial.ttf", 14)
            fonts['bold'] = ImageFont.truetype("arialbd.ttf", 14)
            fonts['heading'] = ImageFont.truetype("arialbd.ttf", 22)
        except IOError:
            # Fallback if TTF isn't found in the environment
            default = ImageFont.load_default()
            fonts['regular'] = default
            fonts['bold'] = default
            fonts['heading'] = default
        return fonts

    def generate_webp_preview(self, output_path, width=530, height=530):
        img = Image.new('RGB', (width, height), color='white')
        draw = ImageDraw.Draw(img)
        fonts = self._load_fonts()

        margin = max(20, int(width * 0.05))
        max_x = width - margin
        cursor_x = margin
        cursor_y = margin

        with zipfile.ZipFile(self.file_path, 'r') as docx_zip:
            img_mapping = self._get_image_mapping(docx_zip)
            xml_content = docx_zip.read('word/document.xml')
            tree = ET.fromstring(xml_content)

            # Iterate through paragraphs
            for para in tree.findall('.//w:p', self.ns):
                if cursor_y > height - margin:
                    break # Stop parsing if we hit the bottom of the preview page

                cursor_x = margin
                is_heading = False
                is_list = para.find('.//w:numPr', self.ns) is not None
                
                # Check for structural styles (Headings)
                p_style = para.find('.//w:pStyle', self.ns)
                if p_style is not None:
                    style_val = p_style.get(f"{{{self.ns['w']}}}val", "").lower()
                    if 'heading' in style_val or 'title' in style_val:
                        is_heading = True

                if is_list:
                    # Draw bullet point
                    draw.text((cursor_x, cursor_y), "• ", font=fonts['bold'], fill='black')
                    cursor_x += 20

                line_height = 22 if is_heading else 14
                max_y_in_line = line_height

                # Iterate through runs (chunks of text/images with the same formatting)
                for run in para.findall('.//w:r', self.ns):
                    # 1. Handle Images inside the run
                    drawing = run.find('.//w:drawing', self.ns)
                    if drawing is not None:
                        blip = drawing.find('.//a:blip', self.ns)
                        if blip is not None:
                            r_id = blip.get(f"{{{self.ns['r']}}}embed")
                            if r_id in img_mapping:
                                try:
                                    img_data = docx_zip.read(img_mapping[r_id])
                                    p_img = Image.open(io.BytesIO(img_data))
                                    
                                    # Scale image down to fit the preview width
                                    p_img.thumbnail((max_x - margin, max(80, int(height * 0.25))))
                                    
                                    # Move cursor down to place image on a new line
                                    cursor_y += line_height 
                                    img.paste(p_img, (margin, cursor_y))
                                    cursor_y += p_img.height + 10
                                    cursor_x = margin
                                except Exception:
                                    log.exception(
                                        "Failed to render embedded image %s in %s",
                                        r_id,
                                        self.file_path,
                                    )

                    # 2. Handle Text inside the run
                    t_node = run.find('./w:t', self.ns)
                    if t_node is not None and t_node.text:
                        text = t_node.text
                        is_bold = run.find('.//w:b', self.ns) is not None
                        
                        # Determine structural font
                        if is_heading:
                            current_font = fonts['heading']
                        elif is_bold:
                            current_font = fonts['bold']
                        else:
                            current_font = fonts['regular']

                        # Text-wrap engine
                        words = text.replace('\n', ' ').split(' ')
                        for i, word in enumerate(words):
                            if not word:
                                continue
                            
                            # Add space back if not the last word
                            word_to_draw = word + " " if i < len(words) - 1 else word
                            word_width = draw.textlength(word_to_draw, font=current_font)

                            # Wrap to next line if it exceeds max width
                            if cursor_x + word_width > max_x and cursor_x > margin:
                                cursor_y += max_y_in_line
                                cursor_x = margin + (20 if is_list else 0)

                            draw.text((cursor_x, cursor_y), word_to_draw, font=current_font, fill='black')
                            cursor_x += word_width

                # Paragraph spacing
                cursor_y += max_y_in_line + 10

        # Save as optimized WEBP
        img.save(output_path, format='WEBP', quality=75)
        return output_path

