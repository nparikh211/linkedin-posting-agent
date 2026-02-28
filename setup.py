"""
setup.py — registers the `agent` CLI command.
Install with: pip install -e .
"""

from setuptools import setup, find_packages

setup(
    name="exordiom-linkedin-agent",
    version="1.0.0",
    packages=find_packages(),
    entry_points={
        "console_scripts": [
            "agent=review.cli:cli",
        ],
    },
    python_requires=">=3.11",
)
