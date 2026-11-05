#!/bin/sh
# Keeps the Mac awake while the graph runs. Safe to rerun: finished work is skipped.
cd "$(dirname "$0")/.." || exit 1
exec caffeinate -i .venv/bin/python -m loop.engine run
