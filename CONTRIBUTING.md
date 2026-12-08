# Contributing

## Setup

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

## Checks

```sh
ruff check app memory tests
black --check app memory
pytest -q
```

## Changes

- Keep runtime state out of Git.
- Add or update tests for behavior changes.
- Do not commit `.env` files or API credentials.
- Keep provider calls mocked in automated tests.
- Add short docstrings and type hints to public APIs.
