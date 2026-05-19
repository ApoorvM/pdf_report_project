"""Packaging configuration for pdf-report-generator."""

from pathlib import Path

from setuptools import find_packages, setup


def read_requirements() -> list[str]:
    requirements_file = Path(__file__).with_name("requirements.txt")
    return [
        line.strip()
        for line in requirements_file.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]


setup(
    name="pdf-report-generator",
    version="0.2.0",
    description="Generate PDF reports from Python objects or JSON definitions.",
    packages=find_packages(),
    install_requires=read_requirements(),
    python_requires=">=3.9",
    entry_points={"console_scripts": ["pdf-report=pdf_report_generator.cli:main"]},
)
