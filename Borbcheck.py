# PDFReportGenerator: Generate PDF reports with tables, charts, and TOC
# Usage: See README.md for details

from borb.pdf.page.page import Page
from borb.pdf.pdf import PDF
from borb.pdf.document.document import Document
from borb.pdf.canvas.layout.page_layout.multi_column_layout import SingleColumnLayout
from borb.pdf.canvas.layout.text.paragraph import Paragraph
from borb.pdf.canvas.layout.layout_element import Alignment
from borb.pdf.canvas.color.color import HexColor
from borb.pdf.canvas.layout.table.table import Table
from borb.pdf.canvas.layout.image.image import Image as BorbImage
from decimal import Decimal
from datetime import datetime
import io
import pandas as pd
import matplotlib.pyplot as plt

class PDFReportGenerator:
    def __init__(self, order_list, content_dict, title, subtitle=None):
        self.order_list = order_list
        self.content_dict = content_dict
        self.title = title
        self.subtitle = subtitle
    def _horizontal_line(self):
        return Paragraph(
            " ", background_color=HexColor("008000"), horizontal_alignment=Alignment.CENTERED, font_size=1,
        )
    def _add_header_footer(self, layout, page_number=None):
        layout.add(self._horizontal_line())
        layout.add(self._horizontal_line())
        if page_number is not None:
            layout.add(Paragraph(" ", font_size=2))
            layout.add(Paragraph(str(page_number), font_size=10, horizontal_alignment=Alignment.CENTERED))
    def _add_front_page(self, layout):
        layout.add(Paragraph(self.title, font_size=24, font="Helvetica-Bold", horizontal_alignment=Alignment.CENTERED))
        if self.subtitle:
            layout.add(Paragraph(self.subtitle, font_size=16, horizontal_alignment=Alignment.CENTERED))
        layout.add(Paragraph(datetime.now().strftime("%B %d, %Y"), font_size=12, horizontal_alignment=Alignment.CENTERED))
    def _add_table_of_contents(self, layout, toc_data):
        layout.add(Paragraph("Table of Contents", font_size=18, font="Helvetica-Bold"))
        table = Table(number_of_rows=len(toc_data), number_of_columns=2)
        for title, page in toc_data:
            table.add(Paragraph(title, background_color=HexColor("D0F0C0")))
            table.add(Paragraph(str(page), horizontal_alignment=Alignment.RIGHT, background_color=HexColor("D0F0C0")))
        layout.add(table)
    def _render_info(self, layout, section):
        for k, v in section["value"].items():
            layout.add(Paragraph(f"{k}: {v}", font_size=12, text_alignment=Alignment.JUSTIFIED))
    def _render_text(self, layout, section):
        layout.add(Paragraph(section.get("title", ""), font="Helvetica-Bold"))
        if "value" in section:
            layout.add(Paragraph(section["value"], text_alignment=Alignment.JUSTIFIED))
    def _render_table(self, layout, section):
        df: pd.DataFrame = section["value"]
        table = Table(number_of_rows=df.shape[0] + 1, number_of_columns=df.shape[1])
        for col in df.columns:
            table.add(Paragraph(str(col), font="Helvetica-Bold", background_color=HexColor("D0F0C0")))
        for i, row in df.iterrows():
            for cell in row:
                bg_color = HexColor("F0FFF0") if i % 2 == 0 else None
                table.add(Paragraph(str(cell), background_color=bg_color))
        layout.add(table)
    def _render_chart(self, layout, section):
        fig = section["value"]
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        buf.seek(0)
        from PIL import Image as PILImage
        img = PILImage.open(buf)
        available_width = getattr(layout, '_width', 466)
        img_width = Decimal(img.width)
        img_height = Decimal(img.height)
        if img_width > available_width:
            scale_factor = available_width / img_width
        else:
            scale_factor = Decimal("1.0")
        new_width = img_width * scale_factor
        new_height = img_height * scale_factor
        layout.add(BorbImage(img, width=new_width, height=new_height))
    def create_pdf(self):
        doc = Document()
        page = Page()
        layout = SingleColumnLayout(page)
        self._add_header_footer(layout)
        self._add_front_page(layout)
        doc.add_page(page)
        toc_page = Page()
        toc_layout = SingleColumnLayout(toc_page)
        self._add_header_footer(toc_layout)
        toc_data = []
        page_number_tracker = 3
        for key in self.order_list:
            section = self.content_dict[key]
            page = Page()
            layout = SingleColumnLayout(page)
            self._add_header_footer(layout, page_number_tracker)
            toc_title = section.get("subtitle") or section.get("title") or key
            toc_data.append((toc_title, page_number_tracker))
            if section["type"] == "info":
                self._render_info(layout, section)
            elif section["type"] == "text":
                self._render_text(layout, section)
            elif section["type"] == "table":
                if section["value"] is not None and isinstance(section["value"], pd.DataFrame) and not section["value"].empty:
                    self._render_table(layout, section)
                else:
                    layout.add(Paragraph("No table data available.", font_size=12))
            elif section["type"] == "chart":
                self._render_chart(layout, section)
            else:
                layout.add(Paragraph(f"Unsupported type: {section['type']}"))
            doc.add_page(page)
            page_number_tracker += 1
        toc_layout.add(Paragraph("\n"))
        self._add_table_of_contents(toc_layout, toc_data)
        doc.add_page(toc_page)
        pdf_bytes = io.BytesIO()
        PDF.dumps(pdf_bytes, doc)
        return pdf_bytes.getvalue()

if __name__ == "__main__":
    # See README.md for usage
    pass
