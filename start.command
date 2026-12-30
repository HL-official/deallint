#!/bin/bash
# Starts DealLint. Double-click this file in Finder, or run ./start.command in a terminal.
cd "$(dirname "$0")" || exit 1
if [ ! -x venv/bin/python ]; then
  echo "DealLint isn't set up yet. Follow \"Set up once\" in README.md, then try again."
  exit 1
fi
exec ./venv/bin/python scripts/start.py
