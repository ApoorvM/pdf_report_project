# PDF Report Project

Generate professional PDF reports with tables, charts, and a table of contents using borb.

## Features
- Front page with title, subtitle, and date
- Table of contents (TOC) as the second page
- Info sections, text, tables (from pandas DataFrames), and charts (from matplotlib figures)
- Green lines in header and footer
- Page numbers in the footer

## Installation

```bash
pip install -r requirements.txt
```

## Usage

1. Prepare your data and charts in Python (see sample below).
2. Create a content dictionary and order list.
3. Use `PDFReportGenerator` to generate the PDF.

### Example

```python
import pandas as pd
import matplotlib.pyplot as plt
from Borbcheck import PDFReportGenerator

# Sample DataFrame
df = pd.DataFrame({"A": [1, 2], "B": [3, 4]})

# Sample charts
fig1, ax1 = plt.subplots()
ax1.plot([1, 2, 3], [4, 5, 6])
fig2, ax2 = plt.subplots()
ax2.bar([1, 2, 3], [6, 5, 4])

order = ["Information", "IntroText", "Table1", "Chart1", "Chart2"]
content = {
    "Information": {"value": {"info1": "val1", "info2": "val2"}, "type": "info"},
    "IntroText": {"title": "Introduction", "value": "Some intro text here.", "type": "text"},
    "Table1": {"value": df, "subtitle": "Sample Table", "type": "table"},
    "Chart1": {"value": fig1, "subtitle": "Line Chart", "type": "chart"},
    "Chart2": {"value": fig2, "subtitle": "Bar Chart", "type": "chart"},
}

report = PDFReportGenerator(order, content, "Sample Report", "Subtitle Example")
pdf_bytes = report.create_pdf()

with open("sample_report.pdf", "wb") as f:
    f.write(pdf_bytes)
```

## Sample JSON Structure

```json
{
  "order": ["Information", "IntroText", "Table1", "Chart1", "Chart2"],
  "content": {
    "Information": {"value": {"info1": "val1", "info2": "val2"}, "type": "info"},
    "IntroText": {"title": "Introduction", "value": "Some intro text here.", "type": "text"},
    "Table1": {"value": [[1, 3], [2, 4]], "columns": ["A", "B"], "subtitle": "Sample Table", "type": "table"},
    "Chart1": {"value": "chart1.png", "subtitle": "Line Chart", "type": "chart"},
    "Chart2": {"value": "chart2.png", "subtitle": "Bar Chart", "type": "chart"}
  },
  "title": "Sample Report",
  "subtitle": "Subtitle Example"
}
```

## Documentation

- See `Borbcheck.py` for the main class and methods.
- All you need is to create the content dictionary and order list as shown above.
- Charts must be matplotlib figures.
- Tables must be pandas DataFrames.
- Info and text sections are simple dicts/strings.

## License
MIT
