"""Core PDF report rendering primitives."""

from __future__ import annotations

import io
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable, Mapping

import pandas as pd
from borb.pdf.canvas.color.color import HexColor
from borb.pdf.canvas.geometry.rectangle import Rectangle
from borb.pdf.canvas.layout.image.image import Image as BorbImage
from borb.pdf.canvas.layout.layout_element import Alignment
from borb.pdf.canvas.layout.table.fixed_column_width_table import FixedColumnWidthTable as Table
from borb.pdf.canvas.layout.text.paragraph import Paragraph
from borb.pdf.document.document import Document
from borb.pdf.page.page import Page
from borb.pdf.pdf import PDF


class ReportContentError(ValueError):
    """Raised when report content is missing or malformed."""


class PDFReportGenerator:
    """Generate a PDF report from ordered section definitions.

    The expected content format is intentionally simple:

    - ``info``: ``{"type": "info", "value": {"Label": "Value"}}``
    - ``text``: ``{"type": "text", "title": "...", "value": "..."}``
    - ``table``: ``{"type": "table", "value": pandas.DataFrame}``
    - ``chart``: ``{"type": "chart", "value": matplotlib Figure, PIL Image, or path}``
    - ``tab``: ``{"type": "tab", "value": [(child_name, child_section), ...]}``
    """

    SUPPORTED_SECTION_TYPES = {"info", "text", "table", "chart", "tab"}

    def __init__(
        self,
        section_order: Iterable[str],
        sections: Mapping[str, Mapping[str, Any]],
        title: str,
        subtitle: str | None = None,
        accent_color: str = "008000",
    ) -> None:
        self.section_order = list(section_order)
        self.sections = dict(sections)
        self.title = title
        self.subtitle = subtitle
        self.accent_color = accent_color
        self.margin = Decimal(40)
        self.page_number = 1
        self._pending_pages: list[tuple[Page, int]] = []
        self._validate_report_content()

    @property
    def order_list(self) -> list[str]:
        """Backward-compatible alias for older callers."""

        return self.section_order

    @property
    def content_dict(self) -> dict[str, Mapping[str, Any]]:
        """Backward-compatible alias for older callers."""

        return self.sections

    def _validate_report_content(self) -> None:
        if not self.title:
            raise ReportContentError("Report title is required.")
        if not self.section_order:
            raise ReportContentError("At least one section is required.")

        missing_sections = [key for key in self.section_order if key not in self.sections]
        if missing_sections:
            joined = ", ".join(missing_sections)
            raise ReportContentError(f"Section order references missing content: {joined}")

        for section_name in self.section_order:
            self._validate_section(section_name, self.sections[section_name])

    def _validate_section(self, section_name: str, section: Mapping[str, Any]) -> None:
        section_type = section.get("type")
        if section_type not in self.SUPPORTED_SECTION_TYPES:
            supported = ", ".join(sorted(self.SUPPORTED_SECTION_TYPES))
            raise ReportContentError(
                f"Section '{section_name}' has unsupported type '{section_type}'. "
                f"Supported types: {supported}."
            )

        if section_type == "tab":
            children = section.get("value")
            if not isinstance(children, list):
                raise ReportContentError(f"Tab section '{section_name}' must contain a list of child sections.")
            for child_index, child_entry in enumerate(children, start=1):
                if not isinstance(child_entry, (list, tuple)) or len(child_entry) != 2:
                    raise ReportContentError(
                        f"Tab section '{section_name}' child #{child_index} must be a name/section pair."
                    )
                child_name, child_section = child_entry
                self._validate_section(str(child_name), child_section)
            return

        if "value" not in section:
            raise ReportContentError(f"Section '{section_name}' is missing a value.")

    def _draw_header_footer(self, page: Page, page_number: int | None = None) -> None:
        page_width = page.get_page_info().get_width()
        page_height = page.get_page_info().get_height()

        header = Table(1, 1)
        header.add(Paragraph(" ", background_color=HexColor(self.accent_color)))
        header.paint(page, Rectangle(Decimal(0), page_height - Decimal(15), page_width, Decimal(8)))

        footer = Table(1, 1)
        footer.add(Paragraph(" ", background_color=HexColor(self.accent_color)))
        footer.paint(page, Rectangle(Decimal(0), Decimal(20), page_width, Decimal(8)))

        if page_number is not None and page_number > 1:
            page_number_text = Paragraph(str(page_number), font_size=10, horizontal_alignment=Alignment.CENTERED)
            page_number_text.paint(page, Rectangle(Decimal(0), Decimal(5), page_width, Decimal(10)))

    def _new_page(self) -> tuple[Page, Decimal]:
        page = Page()
        page_height = page.get_page_info().get_height()
        return page, page_height - self.margin

    def _paint_toc_entries(
        self,
        document: Document,
        toc_entries: list[tuple[str, int, int]],
        start_page_number: int,
    ) -> list[Page]:
        toc_pages = []
        toc_page, y_cursor = self._new_page()
        page_width = toc_page.get_page_info().get_width()

        Paragraph("Contents", font_size=18, font="Helvetica-Bold").paint(
            toc_page, Rectangle(self.margin, y_cursor - 30, page_width - 2 * self.margin, 30)
        )
        y_cursor -= 70

        current_page_number = start_page_number
        content_width = (page_width - 2 * self.margin) * Decimal("0.8")
        x_start = self.margin
        x_end = x_start + content_width

        for entry_title, entry_page_number, indent_level in toc_entries:
            row_height = Decimal(18)
            paint_height = max(row_height, Decimal(1))

            if y_cursor - paint_height < self.margin + 20:
                self._draw_header_footer(toc_page, current_page_number)
                document.add_page(toc_page)
                toc_pages.append(toc_page)
                current_page_number += 1
                toc_page, y_cursor = self._new_page()
                y_cursor -= 40

            if indent_level == 0:
                font_size = 12
                font_face = "Helvetica-Bold"
            elif indent_level == 4:
                font_size = 11
                font_face = "Helvetica"
            else:
                font_size = 10
                font_face = "Helvetica-Oblique"

            indent_width = Decimal(indent_level * 20)
            line_left = x_start + indent_width
            page_number_width = Decimal(40)
            line_right = x_end - page_number_width
            top_y = y_cursor - paint_height

            Paragraph(
                str(entry_page_number),
                font="Helvetica",
                font_size=font_size,
                text_alignment=Alignment.RIGHT,
            ).paint(toc_page, Rectangle(x_end - page_number_width, top_y, page_number_width, paint_height))

            Paragraph(
                entry_title,
                font=font_face,
                font_size=font_size,
                text_alignment=Alignment.LEFT,
            ).paint(toc_page, Rectangle(line_left, top_y, line_right - line_left, paint_height))

            if indent_level != 0:
                dot_area_left = line_left + (len(entry_title) * Decimal(font_size) * Decimal("0.5"))
                dot_area_width = max(Decimal(10), line_right - dot_area_left)
                dot_width = Decimal(font_size) * Decimal("0.5")
                dot_count = max(2, int(dot_area_width / dot_width))
                Paragraph(
                    "." * dot_count,
                    font="Helvetica",
                    font_size=font_size,
                    text_alignment=Alignment.LEFT,
                ).paint(toc_page, Rectangle(dot_area_left, top_y, dot_area_width, paint_height))

            y_cursor -= paint_height + (6 if indent_level == 0 else 2)

        self._draw_header_footer(toc_page, current_page_number)
        document.add_page(toc_page)
        toc_pages.append(toc_page)
        return toc_pages

    def _handle_page_break(
        self,
        document: Document | None,
        page: Page,
        y_cursor: Decimal,
    ) -> tuple[Page, Decimal]:
        if document is not None:
            document.add_page(page)
            self._draw_header_footer(page, self.page_number)
        else:
            self._pending_pages.append((page, self.page_number))
        new_page, new_y_cursor = self._new_page()
        self.page_number += 1
        return new_page, new_y_cursor

    def _paint_paragraph(
        self,
        document: Document | None,
        page: Page,
        y_cursor: Decimal,
        text: Any,
        font_size: int = 12,
        bold: bool = False,
    ) -> tuple[Page, Decimal]:
        page_width = page.get_page_info().get_width()
        paragraph = Paragraph(str(text), font="Helvetica-Bold" if bold else "Helvetica", font_size=font_size)

        height = Decimal(font_size + 6)
        if y_cursor - height < self.margin:
            page, y_cursor = self._handle_page_break(document, page, y_cursor)

        paragraph.paint(page, Rectangle(self.margin, y_cursor - height, page_width - 2 * self.margin, height))
        y_cursor -= height + 4
        return page, y_cursor

    def _paint_table(
        self,
        document: Document | None,
        page: Page,
        y_cursor: Decimal,
        section: Mapping[str, Any],
    ) -> tuple[Page, Decimal]:
        dataframe = section["value"]
        if dataframe is None:
            return self._paint_paragraph(document, page, y_cursor, "No table data available.", 12)
        if not isinstance(dataframe, pd.DataFrame):
            dataframe = pd.DataFrame(dataframe)
        if dataframe.empty:
            return self._paint_paragraph(document, page, y_cursor, "No table data available.", 12)

        page_width = page.get_page_info().get_width()
        fixed_width = (page_width - 2 * self.margin) * Decimal("0.8")
        x_offset = (page_width - fixed_width) / 2
        column_widths = [fixed_width / dataframe.shape[1] for _ in range(dataframe.shape[1])]

        if "title" in section:
            page, y_cursor = self._paint_paragraph(document, page, y_cursor, section["title"], bold=True)

        start_row = 0
        while start_row < len(dataframe):
            available_height = y_cursor - self.margin
            if available_height <= 40:
                page, y_cursor = self._handle_page_break(document, page, y_cursor)
                continue

            rows_left = len(dataframe) - start_row
            visible_rows = dataframe.iloc[start_row : start_row + rows_left]
            table = self._build_table(dataframe, visible_rows, column_widths)
            layout_box = table.get_layout_box(Rectangle(x_offset, self.margin, fixed_width, available_height))
            required_height = layout_box.get_height()

            if required_height > available_height:
                row_count = max(1, int(available_height / 20))
                visible_rows = dataframe.iloc[start_row : start_row + row_count]
                table = self._build_table(dataframe, visible_rows, column_widths)
                layout_box = table.get_layout_box(Rectangle(x_offset, self.margin, fixed_width, available_height))
                required_height = min(layout_box.get_height(), available_height)

            table.paint(page, Rectangle(x_offset, y_cursor - required_height, fixed_width, required_height))
            y_cursor -= required_height + 20
            start_row += len(visible_rows)

        return page, y_cursor

    def _build_table(self, dataframe: pd.DataFrame, rows: pd.DataFrame, column_widths: list[Decimal]) -> Table:
        table = Table(number_of_rows=len(rows) + 1, number_of_columns=dataframe.shape[1], column_widths=column_widths)
        for column_name in dataframe.columns:
            table.add(
                Paragraph(
                    str(column_name),
                    font="Helvetica-Bold",
                    font_size=11,
                    text_alignment=Alignment.LEFT,
                )
            )
        for _, row in rows.iterrows():
            for cell in row:
                table.add(Paragraph(str(cell), font="Helvetica", font_size=10, text_alignment=Alignment.LEFT))
        return table

    def _paint_chart(
        self,
        document: Document | None,
        page: Page,
        y_cursor: Decimal,
        section: Mapping[str, Any],
    ) -> tuple[Page, Decimal]:
        image = self._coerce_chart_image(section["value"])
        page_width = page.get_page_info().get_width()
        page_height = page.get_page_info().get_height()

        fixed_width = (page_width - 2 * self.margin) * Decimal("0.7")
        fixed_height = (page_height - 2 * self.margin) * Decimal("0.25")
        x_offset = (page_width - fixed_width) / 2
        subtitle_height = Decimal(20) if "subtitle" in section else Decimal(0)
        required_height = fixed_height + subtitle_height + 20

        if y_cursor - required_height < self.margin:
            page, y_cursor = self._handle_page_break(document, page, y_cursor)

        if "title" in section:
            page, y_cursor = self._paint_paragraph(document, page, y_cursor, section["title"], bold=True)
        if "subtitle" in section:
            page, y_cursor = self._paint_paragraph(document, page, y_cursor, section["subtitle"], bold=True)

        BorbImage(image, width=fixed_width, height=fixed_height).paint(
            page, Rectangle(x_offset, y_cursor - fixed_height, fixed_width, fixed_height)
        )
        y_cursor -= fixed_height + 20
        return page, y_cursor

    def _coerce_chart_image(self, chart_value: Any) -> Any:
        try:
            from PIL import Image as PILImage
        except Exception as exc:
            raise RuntimeError("Pillow is required to render chart images.") from exc

        if hasattr(chart_value, "savefig"):
            import matplotlib

            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            image_buffer = io.BytesIO()
            chart_value.savefig(image_buffer, format="png", bbox_inches="tight")
            plt.close(chart_value)
            image_buffer.seek(0)
            return PILImage.open(image_buffer).convert("RGB")

        if isinstance(chart_value, (str, Path)):
            image_path = Path(chart_value)
            if not image_path.exists():
                raise ReportContentError(f"Chart image does not exist: {image_path}")
            return PILImage.open(image_path).convert("RGB")

        if isinstance(chart_value, PILImage.Image):
            return chart_value.convert("RGB")

        raise ReportContentError("Chart value must be a matplotlib figure, PIL image, or image path.")

    def _paint_section(
        self,
        document: Document | None,
        page: Page,
        y_cursor: Decimal,
        section: Mapping[str, Any],
    ) -> tuple[Page, Decimal]:
        section_type = section["type"]
        if section_type == "info":
            for label, value in section["value"].items():
                page, y_cursor = self._paint_paragraph(document, page, y_cursor, f"{label}: {value}")
        elif section_type == "text":
            if "title" in section:
                page, y_cursor = self._paint_paragraph(document, page, y_cursor, section["title"], bold=True)
            if "value" in section:
                page, y_cursor = self._paint_paragraph(document, page, y_cursor, section["value"])
        elif section_type == "table":
            page, y_cursor = self._paint_table(document, page, y_cursor, section)
        elif section_type == "chart":
            page, y_cursor = self._paint_chart(document, page, y_cursor, section)
        return page, y_cursor

    def create_pdf(self) -> bytes:
        self._pending_pages = []
        toc_entries: list[tuple[str, int, int]] = []
        self.page_number = 3

        for section_name in self.section_order:
            section = self.sections[section_name]
            page, y_cursor = self._new_page()
            toc_entries.append((section_name, self.page_number, 0))
            page, y_cursor = self._paint_paragraph(None, page, y_cursor, section_name, font_size=16, bold=True)

            if section["type"] == "tab":
                for child_name, child_section in section["value"]:
                    toc_entries.append((child_section.get("subtitle", child_name), self.page_number, 4))
                    page, y_cursor = self._paint_section(None, page, y_cursor, child_section)
            else:
                toc_entries.append((section.get("subtitle", section_name), self.page_number, 4))
                page, y_cursor = self._paint_section(None, page, y_cursor, section)

            self._pending_pages.append((page, self.page_number))
            self.page_number += 1

        content_pages = self._pending_pages
        document = Document()

        cover, y_cursor = self._new_page()
        cover, y_cursor = self._paint_paragraph(document, cover, y_cursor, self.title, font_size=24, bold=True)
        if self.subtitle:
            cover, y_cursor = self._paint_paragraph(document, cover, y_cursor, self.subtitle, font_size=16)
        cover, y_cursor = self._paint_paragraph(
            document,
            cover,
            y_cursor,
            datetime.now().strftime("%B %d, %Y"),
            font_size=12,
        )
        document.add_page(cover)
        self._draw_header_footer(cover, None)

        self._paint_toc_entries(document, toc_entries, start_page_number=2)

        for page, page_number in content_pages:
            document.add_page(page)
            self._draw_header_footer(page, page_number)

        pdf_buffer = io.BytesIO()
        PDF.dumps(pdf_buffer, document)
        return pdf_buffer.getvalue()


def generate_pdf(
    section_order: Iterable[str],
    sections: Mapping[str, Mapping[str, Any]],
    title: str,
    subtitle: str | None = None,
    accent_color: str = "008000",
) -> bytes:
    """Generate a report and return PDF bytes."""

    return PDFReportGenerator(section_order, sections, title, subtitle, accent_color).create_pdf()


def write_pdf(
    output_path: str | Path,
    section_order: Iterable[str],
    sections: Mapping[str, Mapping[str, Any]],
    title: str,
    subtitle: str | None = None,
    accent_color: str = "008000",
) -> Path:
    """Generate a report and write it to disk."""

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(generate_pdf(section_order, sections, title, subtitle, accent_color))
    return destination
