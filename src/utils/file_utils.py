"""File I/O utilities"""

import json
from pathlib import Path
from typing import Any, Dict, List
from datetime import datetime


def save_json(data: Any, filepath: Path, indent: int = 2) -> None:
    """
    Save data to JSON file

    Args:
        data: Data to save
        filepath: Path to save file
        indent: JSON indentation level
    """
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=indent, ensure_ascii=False)


def load_json(filepath: Path) -> Any:
    """
    Load data from JSON file

    Args:
        filepath: Path to JSON file

    Returns:
        Loaded data
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_html(content: str, filepath: Path) -> None:
    """
    Save HTML content to file

    Args:
        content: HTML content
        filepath: Path to save file
    """
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)


def load_html(filepath: Path) -> str:
    """
    Load HTML content from file

    Args:
        filepath: Path to HTML file

    Returns:
        HTML content
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read()


def generate_filename(
    prefix: str,
    extension: str,
    include_timestamp: bool = True,
    **kwargs: str
) -> str:
    """
    Generate a standardized filename

    Args:
        prefix: Filename prefix (e.g., 'base_tenders')
        extension: File extension without dot (e.g., 'json', 'parquet')
        include_timestamp: Whether to include timestamp in filename
        **kwargs: Additional key-value pairs to include in filename

    Returns:
        Generated filename

    Example:
        >>> generate_filename('base_tenders', 'json', source='api')
        'base_tenders_source-api_20231215_143022.json'
    """
    parts = [prefix]

    # Add keyword arguments
    for key, value in kwargs.items():
        parts.append(f"{key}-{value}")

    # Add timestamp
    if include_timestamp:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        parts.append(timestamp)

    filename = "_".join(parts)
    return f"{filename}.{extension}"


def list_files(directory: Path, pattern: str = "*") -> List[Path]:
    """
    List files in directory matching pattern

    Args:
        directory: Directory to search
        pattern: Glob pattern (e.g., '*.json', '**/*.parquet')

    Returns:
        List of matching file paths
    """
    if not directory.exists():
        return []

    return sorted(directory.glob(pattern))
