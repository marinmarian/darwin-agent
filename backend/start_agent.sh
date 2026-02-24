#!/bin/bash
set -e

if [ ! -d ".venv" ]; then
    echo "Error: run 'uv sync' first to create the virtual environment"
    exit 1
fi

STAGE=${STAGE:-"dev"}

if [ "$STAGE" = "prod" ]; then
    echo "Starting Darwin Agent (production)"
    .venv/bin/python -m app.main start
else
    echo "Starting Darwin Agent (dev)"
    .venv/bin/python -m app.main dev
fi
