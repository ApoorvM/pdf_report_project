# PDF Report Generator

Generate PDF reports from Python objects or JSON definitions. The package supports cover pages, a table of contents, text sections, key/value information blocks, pandas-backed tables, and charts.

## Installation

```bash
pip install -r requirements.txt
pip install -e .
```

## Python API

```python
import pandas as pd
import matplotlib.pyplot as plt

from pdf_report_generator import PDFReportGenerator, write_pdf

dataframe = pd.DataFrame({"Month": ["January", "February"], "Revenue": [12000, 14600]})

figure, axis = plt.subplots()
axis.plot(["January", "February"], [12000, 14600])

section_order = ["Information", "Revenue Table", "Revenue Chart"]
sections = {
    "Information": {"type": "info", "value": {"Prepared By": "Report Automation"}},
    "Revenue Table": {"type": "table", "value": dataframe, "subtitle": "Monthly Revenue"},
    "Revenue Chart": {"type": "chart", "value": figure, "subtitle": "Revenue Trend"},
}

write_pdf("report.pdf", section_order, sections, "Monthly Business Report")
```

If you only need bytes, use `PDFReportGenerator(...).create_pdf()` or `generate_pdf(...)`.

## CLI

Generate a PDF from JSON:

```bash
python -m pdf_report_generator.cli sample_content.json output.pdf
```

After installation, use the console command:

```bash
pdf-report sample_content.json output.pdf
```

Optional accent color:

```bash
pdf-report sample_content.json output.pdf --accent-color 005A9C
```

## JSON Format

```json
{
  "title": "Sample Report",
  "subtitle": "JSON-driven report example",
  "order": ["Information", "Table1", "Chart1"],
  "content": {
    "Information": {
      "type": "info",
      "value": {"Prepared By": "Report Automation"}
    },
    "Table1": {
      "type": "table",
      "columns": ["Month", "Revenue"],
      "value": [["January", 12000], ["February", 14600]]
    },
    "Chart1": {
      "type": "chart",
      "value": {
        "chart_type": "line",
        "x": ["January", "February"],
        "y": [12000, 14600],
        "title": "Monthly Revenue"
      }
    }
  }
}
```

Supported JSON chart types are `line`, `bar`, `scatter`, `histogram`, and `pie`. A chart value can also be an image path.
