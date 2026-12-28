set windows-shell := ["powershell", "-Command"]

# List the commands
default:
    @just --list

# Start Beton and open it in the browser
run:
    uv run beton

# Run the tests
test:
    uv run pytest

# Look for mistakes and untidy code
check:
    uv run ruff check
    uv run ruff format --check

# Tidy the code
format:
    uv run ruff format
