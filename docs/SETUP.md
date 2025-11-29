# Setup Guide

## Prerequisites

- Python 3.11 or higher
- Git

## Installation Steps

### 1. Install uv

**Linux/macOS:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows (PowerShell):**
```powershell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```


### 2. Sync Dependencies

```bash
uv sync
```

### 3. Run the Project

Execute the main script:

```bash
TBA
```

## Development

### Adding Dependencies

```bash
uv add <package-name>
```

### Updating Dependencies

```bash
uv sync --upgrade
```

