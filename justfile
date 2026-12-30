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

# Build the website with the demo and show it at http://localhost:4900/beton/
demo:
    uv run python demo/build.py
    uv run python -m http.server 4900 --directory site

# Look for mistakes and untidy code
check:
    uv run ruff check
    uv run ruff format --check

# Tidy the code
format:
    uv run ruff format
