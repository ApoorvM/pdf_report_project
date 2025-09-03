import matplotlib.pyplot as plt
import random
import io
import pandas as pd
from datetime import datetime
from decimal import Decimal

from borb.pdf.page.page import Page
from borb.pdf.pdf import PDF
from borb.pdf.document.document import Document
from borb.pdf.canvas.layout.text.paragraph import Paragraph
from borb.pdf.canvas.layout.layout_element import Alignment
from borb.pdf.canvas.color.color import HexColor
from borb.pdf.canvas.layout.table.fixed_column_width_table import FixedColumnWidthTable as Table
from borb.pdf.canvas.layout.image.image import Image as BorbImage
from borb.pdf.canvas.geometry.rectangle import Rectangle


class PDFReportGenerator:
    def __init__(self, order_list, content_dict, title, subtitle=None):
        self.order_list = order_list
        self.content_dict = content_dict
        self.title = title
        self.subtitle = subtitle
        self.margin = Decimal(40)
        self.page_number = 1
        self._pending_pages = []  # buffer for pages in pass 1

    # -------------------- Header / Footer --------------------
    def _draw_header_footer(self, page, page_number=None):
        page_width = page.get_page_info().get_width()
        page_height = page.get_page_info().get_height()

        # Header green bar
        header = Table(1, 1)
        header.add(Paragraph(" ", background_color=HexColor("008000")))
        header.paint(page, Rectangle(Decimal(0), page_height - Decimal(15), page_width, Decimal(8)))

        # Footer green bar
        footer = Table(1, 1)
        footer.add(Paragraph(" ", background_color=HexColor("008000")))
        footer.paint(page, Rectangle(Decimal(0), Decimal(20), page_width, Decimal(8)))

        # Page number (skip on cover)
        if page_number is not None and page_number > 1:
            pn_para = Paragraph(str(page_number), font_size=10, horizontal_alignment=Alignment.CENTERED)
            pn_para.paint(page, Rectangle(Decimal(0), Decimal(5), page_width, Decimal(10)))

    def _new_page(self):
        page = Page()
        page_height = page.get_page_info().get_height()
        y_cursor = page_height - self.margin
        return page, y_cursor

    def _paint_toc_entries(self, doc, toc_entries, start_page_num):
        toc_pages = []
        toc_page, y_cursor = self._new_page()
        page_width = toc_page.get_page_info().get_width()

        # TOC header
        Paragraph("Contents", font_size=18, font="Helvetica-Bold").paint(
            toc_page, Rectangle(self.margin, y_cursor - 30, page_width - 2 * self.margin, 30)
        )
        y_cursor -= 70

        current_page_num = start_page_num
        content_width = (page_width - 2 * self.margin) * Decimal("0.8")
        x_start = self.margin
        x_end = x_start + content_width

        for title, page_num, indent in toc_entries:
            row_height = Decimal(18)
            paint_height = max(row_height, Decimal(1))  # ✅ never < 1

            # ✅ Page break BEFORE painting
            if y_cursor - paint_height < self.margin + 20:  
                self._draw_header_footer(toc_page, current_page_num)
                doc.add_page(toc_page)
                toc_pages.append(toc_page)
                current_page_num += 1
                toc_page, y_cursor = self._new_page()
                y_cursor -= 40

            # Font style
            if indent == 0:
                font_size = 12
                font_face = "Helvetica-Bold"
            elif indent == 4:
                font_size = 11
                font_face = "Helvetica"
            else:
                font_size = 10
                font_face = "Helvetica-Oblique"

            indent_width = Decimal(indent * 20)
            line_left = x_start + indent_width
            page_num_width = Decimal(40)
            line_right = x_end - page_num_width
            top_y = y_cursor - paint_height  # ✅ always non-negative because of page-break check

            # ---- Page number ----
            Paragraph(
                str(page_num),
                font="Helvetica",
                font_size=font_size,
                text_alignment=Alignment.RIGHT,
            ).paint(
                toc_page,
                Rectangle(x_end - page_num_width, top_y, page_num_width, paint_height)
            )

            if indent == 0:
                # ---- Title (no dots) ----
                Paragraph(
                    title,
                    font=font_face,
                    font_size=font_size,
                    text_alignment=Alignment.LEFT,
                ).paint(
                    toc_page,
                    Rectangle(line_left, top_y, line_right - line_left, paint_height)
                )

            else:
                # ---- Title ----
                Paragraph(
                    title,
                    font=font_face,
                    font_size=font_size,
                    text_alignment=Alignment.LEFT,
                ).paint(
                    toc_page,
                    Rectangle(line_left, top_y, line_right - line_left, paint_height)
                )

                # ---- Dots ----
                dot_area_left = line_left + (len(title) * Decimal(font_size) * Decimal("0.5"))
                dot_area_width = max(10, line_right - dot_area_left)  # ✅ never negative
                dot_width = Decimal(font_size) * Decimal("0.5")
                num_dots = max(2, int(dot_area_width / dot_width))
                dots = "." * num_dots

                Paragraph(
                    dots,
                    font="Helvetica",
                    font_size=font_size,
                    text_alignment=Alignment.LEFT,
                ).paint(
                    toc_page,
                    Rectangle(dot_area_left, top_y, dot_area_width, paint_height)
                )

            # Move cursor down
            if indent == 0:
                y_cursor -= paint_height + 6
            else:
                y_cursor -= paint_height + 2

        # Finalize
        self._draw_header_footer(toc_page, current_page_num)
        doc.add_page(toc_page)
        toc_pages.append(toc_page)
        return toc_pages

    # -------------------- Content Renderers --------------------
    def _handle_page_break(self, doc, page, y_cursor):
        if doc is not None:
            doc.add_page(page)
            self._draw_header_footer(page, self.page_number)
        else:
            self._pending_pages.append((page, self.page_number))
        page, y_cursor = self._new_page()
        self.page_number += 1
        return page, y_cursor

    def _paint_paragraph(self, doc, page, y_cursor, text, font_size=12, bold=False):
        page_width = page.get_page_info().get_width()
        para = Paragraph(text, font="Helvetica-Bold" if bold else "Helvetica", font_size=font_size)

        height = Decimal(font_size + 6)
        if y_cursor - height < self.margin:
            page, y_cursor = self._handle_page_break(doc, page, y_cursor)

        para.paint(page, Rectangle(self.margin, y_cursor - height, page_width - 2 * self.margin, height))
        y_cursor -= height + 4
        return page, y_cursor

    def _paint_table(self, doc, page, y_cursor, section):
        df: pd.DataFrame = section["value"]
        if df is None or df.empty:
            return self._paint_paragraph(doc, page, y_cursor, "No table data available.", 12)

        page_width = page.get_page_info().get_width()
        fixed_width = (page_width - 2 * self.margin) * Decimal("0.8")
        x_offset = (page_width - fixed_width) / 2

        # Column widths evenly split across all columns
        col_width = fixed_width / df.shape[1]
        column_widths = [col_width for _ in range(df.shape[1])]

        # Optional table title
        if "title" in section:
            page, y_cursor = self._paint_paragraph(doc, page, y_cursor, section["title"], bold=True)

        start = 0
        while start < len(df):
            available_height = y_cursor - self.margin
            if available_height <= 40:
                page, y_cursor = self._handle_page_break(doc, page, y_cursor)
                continue

            rows_left = len(df) - start
            rows = df.iloc[start : start + rows_left]

            table = Table(number_of_rows=len(rows) + 1, number_of_columns=df.shape[1], column_widths=column_widths)

            # Headers (bold, wrapped, left aligned)
            for col in df.columns:
                table.add(
                    Paragraph(
                        str(col),
                        font="Helvetica-Bold",
                        font_size=11,
                        text_alignment=Alignment.LEFT,
                    )
                )

            # Data rows (wrapped, left aligned)
            for _, row in rows.iterrows():
                for cell in row:
                    table.add(
                        Paragraph(
                            str(cell),
                            font="Helvetica",
                            font_size=10,
                            text_alignment=Alignment.LEFT,
                        )
                    )

            # Measure required height
            layout_box = table.get_layout_box(Rectangle(x_offset, self.margin, fixed_width, available_height))
            required_height = layout_box.get_height()

            if required_height > available_height:
                # Reduce rows until it fits
                approx_rows_fit = max(1, int(available_height / 20))
                rows = df.iloc[start : start + approx_rows_fit]

                table = Table(number_of_rows=len(rows) + 1, number_of_columns=df.shape[1], column_widths=column_widths)
                for col in df.columns:
                    table.add(
                        Paragraph(
                            str(col),
                            font="Helvetica-Bold",
                            font_size=11,
                            text_alignment=Alignment.LEFT,
                        )
                    )
                for _, row in rows.iterrows():
                    for cell in row:
                        table.add(
                            Paragraph(
                                str(cell),
                                font="Helvetica",
                                font_size=10,
                                text_alignment=Alignment.LEFT,
                            )
                        )

                layout_box = table.get_layout_box(Rectangle(x_offset, self.margin, fixed_width, available_height))
                required_height = layout_box.get_height()
                end = start + len(rows)
            else:
                end = len(df)

            # Paint table
            table.paint(page, Rectangle(x_offset, y_cursor - required_height, fixed_width, required_height))
            y_cursor -= required_height + 20
            start = end

        return page, y_cursor
    
    def _paint_chart(self, doc, page, y_cursor, section):
        fig = section["value"]
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight")
        plt.close(fig)  # ✅ Prevent too many open figures
        buf.seek(0)

        from PIL import Image as PILImage
        img = PILImage.open(buf).convert("RGB")

        page_width = page.get_page_info().get_width()
        page_height = page.get_page_info().get_height()

        # ✅ Smaller chart size
        fixed_width = (page_width - 2 * self.margin) * Decimal("0.7")
        fixed_height = (page_height - 2 * self.margin) * Decimal("0.25")

        # ✅ Center horizontally
        x_offset = (page_width - fixed_width) / 2

        subtitle_height = Decimal(20) if "subtitle" in section else Decimal(0)
        required_height = fixed_height + subtitle_height + 20

        if y_cursor - required_height < self.margin:
            page, y_cursor = self._handle_page_break(doc, page, y_cursor)

        # Optional title
        if "title" in section:
            page, y_cursor = self._paint_paragraph(doc, page, y_cursor, section["title"], bold=True)

        if "subtitle" in section:
            page, y_cursor = self._paint_paragraph(doc, page, y_cursor, section["subtitle"], bold=True)

        BorbImage(img, width=fixed_width, height=fixed_height).paint(
            page, Rectangle(x_offset, y_cursor - fixed_height, fixed_width, fixed_height)
        )
        y_cursor -= fixed_height + 20
        return page, y_cursor

    # -------------------- Main --------------------
    def create_pdf(self):
        self._pending_pages = []
        toc_entries = []
        self.page_number = 3  # cover=1, TOC=2, content starts at 3

        for key in self.order_list:
            section = self.content_dict[key]
            page, y_cursor = self._new_page()
            toc_entries.append((key, self.page_number, 0))
            page, y_cursor = self._paint_paragraph(None, page, y_cursor, key, font_size=16, bold=True)

            if section["type"] == "tab":
                for child_key, child in section["value"]:
                    toc_entries.append((child.get("subtitle", child_key), self.page_number, 4))
                    if child["type"] == "info":
                        for k, v in child["value"].items():
                            page, y_cursor = self._paint_paragraph(None, page, y_cursor, f"{k}: {v}")
                    elif child["type"] == "text":
                        if "title" in child:
                            page, y_cursor = self._paint_paragraph(None, page, y_cursor, child["title"], bold=True)
                        if "value" in child:
                            page, y_cursor = self._paint_paragraph(None, page, y_cursor, child["value"])
                    elif child["type"] == "table":
                        page, y_cursor = self._paint_table(None, page, y_cursor, child)
                    elif child["type"] == "chart":
                        page, y_cursor = self._paint_chart(None, page, y_cursor, child)
            else:
                toc_entries.append((section.get("subtitle", key), self.page_number, 4))
                if section["type"] == "info":
                    for k, v in section["value"].items():
                        page, y_cursor = self._paint_paragraph(None, page, y_cursor, f"{k}: {v}")
                elif section["type"] == "text":
                    if "title" in section:
                        page, y_cursor = self._paint_paragraph(None, page, y_cursor, section["title"], bold=True)
                    if "value" in section:
                        page, y_cursor = self._paint_paragraph(None, page, y_cursor, section["value"])
                elif section["type"] == "table":
                    page, y_cursor = self._paint_table(None, page, y_cursor, section)
                elif section["type"] == "chart":
                    page, y_cursor = self._paint_chart(None, page, y_cursor, section)

            self._pending_pages.append((page, self.page_number))
            self.page_number += 1

        content_pages = self._pending_pages

        doc = Document()

        # Cover
        cover, y_cursor = self._new_page()
        cover, y_cursor = self._paint_paragraph(doc, cover, y_cursor, self.title, font_size=24, bold=True)
        if self.subtitle:
            cover, y_cursor = self._paint_paragraph(doc, cover, y_cursor, self.subtitle, font_size=16)
        cover, y_cursor = self._paint_paragraph(doc, cover, y_cursor, datetime.now().strftime("%B %d, %Y"), font_size=12)
        doc.add_page(cover)
        self._draw_header_footer(cover, None)

        # TOC
        self._paint_toc_entries(doc, toc_entries, start_page_num=2)

        # Content
        for p, num in content_pages:
            doc.add_page(p)
            self._draw_header_footer(p, num)

        pdf_bytes = io.BytesIO()
        PDF.dumps(pdf_bytes, doc)
        return pdf_bytes.getvalue()


# -------------------- Sample Data Generator --------------------
def make_df(rows=5, cols=3, with_text=False):
    data = {}
    for i in range(cols):
        col_name = f"Col{i+1}"
        col_data = []
        for r in range(rows):
            if with_text and random.random() < 0.3:
                # inject long text
                col_data.append(
                    "This is a long text entry meant to demonstrate how wrapping works inside a PDF table cell. "
                    "It should automatically break into multiple lines rather than stretching endlessly across the page."
                )
            else:
                col_data.append(random.randint(1, 100))
        data[col_name] = col_data
    return pd.DataFrame(data)


def make_line_chart():
    fig, ax = plt.subplots()
    ax.plot(range(1, 11), [random.randint(1, 20) for _ in range(10)])
    return fig


def make_bar_chart():
    fig, ax = plt.subplots()
    ax.bar(range(1, 6), [random.randint(1, 20) for _ in range(5)])
    return fig


def make_scatter_chart():
    fig, ax = plt.subplots()
    x = [random.randint(1, 20) for _ in range(20)]
    y = [random.randint(1, 20) for _ in range(20)]
    ax.scatter(x, y)
    return fig


def make_hist_chart():
    fig, ax = plt.subplots()
    data = [random.gauss(10, 3) for _ in range(100)]
    ax.hist(data, bins=10)
    return fig


def make_pie_chart():
    fig, ax = plt.subplots()
    ax.pie([random.randint(1, 10) for _ in range(5)], labels=[f"Cat{i}" for i in range(5)])
    return fig


def make_area_chart():
    fig, ax = plt.subplots()
    vals = [random.randint(1, 10) for _ in range(10)]
    ax.fill_between(range(10), vals)
    return fig


# -------------------- Demo --------------------
if __name__ == "__main__":
    order = ["Information", "IntroText"] + [f"Tab{i}" for i in range(1, 6)]

    content = {
        "Information": {"value": {"Author": "Test User", "Date": "2025-09-02"}, "type": "info"},
        "IntroText": {
            "title": "Introduction",
            "value": "This report demonstrates tables with wrapped text, and multiple charts.",
            "type": "text",
        },
    }

    for t in range(1, 6):
        tab_content = []
        num_elements = random.randint(3, 6)
        for e in range(1, num_elements + 1):
            choice = random.choice(["table", "line", "bar", "scatter", "hist", "pie", "area", "text"])
            if choice == "table":
                elem = {
                    "value": make_df(rows=random.randint(3, 8), cols=random.randint(2, 4), with_text=True),
                    "title": f"Sample Data Table {e}",   # ✅ Table title
                    "subtitle": f"Generated Table {e}",
                    "type": "table",
                }
                tab_content.append((f"Table{e}", elem))
            elif choice == "line":
                elem = {"value": make_line_chart(), "title": f"Line Chart {e}", "type": "chart"}
                tab_content.append((f"Chart{e}", elem))
            elif choice == "bar":
                elem = {"value": make_bar_chart(), "title": f"Bar Chart {e}", "type": "chart"}
                tab_content.append((f"Chart{e}", elem))
            elif choice == "scatter":
                elem = {"value": make_scatter_chart(), "title": f"Scatter Plot {e}", "type": "chart"}
                tab_content.append((f"Chart{e}", elem))
            elif choice == "hist":
                elem = {"value": make_hist_chart(), "title": f"Histogram {e}", "type": "chart"}
                tab_content.append((f"Chart{e}", elem))
            elif choice == "pie":
                elem = {"value": make_pie_chart(), "title": f"Pie Chart {e}", "type": "chart"}
                tab_content.append((f"Chart{e}", elem))
            elif choice == "area":
                elem = {"value": make_area_chart(), "title": f"Area Chart {e}", "type": "chart"}
                tab_content.append((f"Chart{e}", elem))
            elif choice == "text":
                elem = {
                    "title": f"Note {e}",
                    "value": "This is an auto-generated text block for demonstration.",
                    "type": "text",
                }
                tab_content.append((f"Text{e}", elem))

        content[f"Tab{t}"] = {"type": "tab", "value": tab_content}

    gen = PDFReportGenerator(order, content, "Sample Report", "Demo with Tables and Wrapped Text")
    pdf_bytes = gen.create_pdf()

    with open("sample_report.pdf", "wb") as f:
        f.write(pdf_bytes)
    print("PDF created: sample_report.pdf")