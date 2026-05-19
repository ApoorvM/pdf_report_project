"""Command line interface and JSON loading for PDF reports."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

from .report import PDFReportGenerator


def load_report_definition(json_path: str | Path) -> tuple[list[str], dict[str, dict[str, Any]], str, str | None]:
    """Load a report definition from JSON and normalize it for the renderer."""

    source_path = Path(json_path)
    with source_path.open("r", encoding="utf-8") as report_file:
        report_definition = json.load(report_file)

    section_order = report_definition.get("order", [])
    sections = report_definition.get("content", {})
    base_directory = source_path.resolve().parent

    for section in sections.values():
        _normalize_section(section, base_directory)

    title = report_definition.get("title") or "Report"
    subtitle = report_definition.get("subtitle")
    return section_order, sections, title, subtitle


def _normalize_section(section: dict[str, Any], base_directory: Path) -> None:
    section_type = section.get("type")
    if section_type == "table":
        value = section.get("value")
        if isinstance(value, list):
            columns = section.get("columns")
            section["value"] = pd.DataFrame(value, columns=columns) if columns else pd.DataFrame(value)
        return

    if section_type == "chart":
        section["value"] = _load_chart_value(section.get("value"), base_directory)
        return

    if section_type == "tab":
        normalized_children = []
        for child_name, child_section in section.get("value", []):
            _normalize_section(child_section, base_directory)
            normalized_children.append((child_name, child_section))
        section["value"] = normalized_children


def _load_chart_value(value: Any, base_directory: Path) -> Any:
    if isinstance(value, str):
        image_path = Path(value)
        return image_path if image_path.is_absolute() else base_directory / image_path

    if isinstance(value, dict):
        return _build_matplotlib_chart(value)

    return value


def _build_matplotlib_chart(chart_specification: dict[str, Any]) -> Any:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    chart_type = chart_specification.get("chart_type") or chart_specification.get("kind") or "line"
    x_values = chart_specification.get("x")
    y_values = chart_specification.get("y")
    labels = chart_specification.get("labels")
    values = chart_specification.get("values")
    title = chart_specification.get("title")
    x_label = chart_specification.get("x_label")
    y_label = chart_specification.get("y_label")

    figure, axis = plt.subplots()
    if chart_type == "line":
        axis.plot(x_values or range(1, len(y_values or []) + 1), y_values or values or [])
    elif chart_type == "bar":
        axis.bar(x_values or labels or range(1, len(y_values or values or []) + 1), y_values or values or [])
    elif chart_type == "scatter":
        axis.scatter(x_values or [], y_values or values or [])
    elif chart_type == "histogram":
        axis.hist(values or y_values or [], bins=chart_specification.get("bins", 10))
    elif chart_type == "pie":
        axis.pie(values or [], labels=labels)
    else:
        raise ValueError(f"Unsupported JSON chart_type: {chart_type}")

    if title:
        axis.set_title(title)
    if x_label:
        axis.set_xlabel(x_label)
    if y_label:
        axis.set_ylabel(y_label)
    figure.tight_layout()
    return figure


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate a PDF report from a JSON content file.")
    parser.add_argument("input", nargs="?", default="sample_content.json", help="Input JSON report definition.")
    parser.add_argument("output", nargs="?", default="report.pdf", help="Output PDF file.")
    parser.add_argument("--accent-color", default="008000", help="Header and footer accent color as hex, without '#'.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    section_order, sections, title, subtitle = load_report_definition(args.input)
    generator = PDFReportGenerator(section_order, sections, title, subtitle, accent_color=args.accent_color)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(generator.create_pdf())
    print(f"PDF written to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
