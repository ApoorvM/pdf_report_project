"""Sample report data used by the compatibility demo script."""

from __future__ import annotations

import random

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

plt.rcParams["figure.max_open_warning"] = 0


def make_dataframe(rows: int = 5, columns: int = 3, include_long_text: bool = False) -> pd.DataFrame:
    data = {}
    for column_index in range(columns):
        column_name = f"Column {column_index + 1}"
        column_values = []
        for _ in range(rows):
            if include_long_text and random.random() < 0.3:
                column_values.append(
                    "This is a long text entry meant to demonstrate how wrapping works inside a PDF table cell. "
                    "It should automatically break into multiple lines rather than stretching endlessly across the page."
                )
            else:
                column_values.append(random.randint(1, 100))
        data[column_name] = column_values
    return pd.DataFrame(data)


def make_line_chart():
    figure, axis = plt.subplots()
    axis.plot(range(1, 11), [random.randint(1, 20) for _ in range(10)])
    return figure


def make_bar_chart():
    figure, axis = plt.subplots()
    axis.bar(range(1, 6), [random.randint(1, 20) for _ in range(5)])
    return figure


def make_scatter_chart():
    figure, axis = plt.subplots()
    x_values = [random.randint(1, 20) for _ in range(20)]
    y_values = [random.randint(1, 20) for _ in range(20)]
    axis.scatter(x_values, y_values)
    return figure


def make_histogram_chart():
    figure, axis = plt.subplots()
    values = [random.gauss(10, 3) for _ in range(100)]
    axis.hist(values, bins=10)
    return figure


def make_pie_chart():
    figure, axis = plt.subplots()
    axis.pie([random.randint(1, 10) for _ in range(5)], labels=[f"Category {index}" for index in range(5)])
    return figure


def make_area_chart():
    figure, axis = plt.subplots()
    values = [random.randint(1, 10) for _ in range(10)]
    axis.fill_between(range(10), values)
    return figure


def build_sample_report():
    section_order = ["Information", "IntroText"] + [f"Section {index}" for index in range(1, 6)]
    sections = {
        "Information": {"value": {"Author": "Test User", "Date": "2026-05-19"}, "type": "info"},
        "IntroText": {
            "title": "Introduction",
            "value": "This report demonstrates tables with wrapped text and multiple charts.",
            "type": "text",
        },
    }

    chart_builders = {
        "line": make_line_chart,
        "bar": make_bar_chart,
        "scatter": make_scatter_chart,
        "histogram": make_histogram_chart,
        "pie": make_pie_chart,
        "area": make_area_chart,
    }

    for section_index in range(1, 6):
        child_sections = []
        for element_index in range(1, random.randint(3, 6) + 1):
            section_kind = random.choice(["table", "line", "bar", "scatter", "histogram", "pie", "area", "text"])
            if section_kind == "table":
                child_sections.append(
                    (
                        f"Table {element_index}",
                        {
                            "value": make_dataframe(
                                rows=random.randint(3, 8),
                                columns=random.randint(2, 4),
                                include_long_text=True,
                            ),
                            "title": f"Sample Data Table {element_index}",
                            "subtitle": f"Generated Table {element_index}",
                            "type": "table",
                        },
                    )
                )
            elif section_kind == "text":
                child_sections.append(
                    (
                        f"Text {element_index}",
                        {
                            "title": f"Note {element_index}",
                            "value": "This is an auto-generated text block for demonstration.",
                            "type": "text",
                        },
                    )
                )
            else:
                child_sections.append(
                    (
                        f"Chart {element_index}",
                        {
                            "value": chart_builders[section_kind](),
                            "title": f"{section_kind.title()} Chart {element_index}",
                            "type": "chart",
                        },
                    )
                )

        sections[f"Section {section_index}"] = {"type": "tab", "value": child_sections}

    return section_order, sections, "Sample Report", "Demo with Tables and Wrapped Text"
