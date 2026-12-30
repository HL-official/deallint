# DealLint

DealLint checks a stock purchase agreement (SPA) against its term sheet and flags issues inside Word. It runs on a local Ollama model (`qwen3:8b`), so documents never leave the laptop.

## Roadmap

1. **Foundation:** repo, Python environment, Ollama check, sample term sheet and SPAs with an answer key.
2. **Checks:** rule checks, model extraction, Word comments.
3. **Word add-in:** FastAPI service and a Word add-in sidebar in React/TypeScript with tracked-change fixes.
4. **Evaluation and polish:** test set of 10 SPAs with ~30 planted errors and a score, polish, README.
5. **Full-length agreements:** support real SPAs that are too long for one model request, with restarted lists, typed section numbers and text in tables.

## Commands

- Check that Ollama answers: `./venv/bin/python scripts/check_ollama.py`
- Rebuild the sample documents: `./venv/bin/python scripts/make_samples.py`
- Run the tests: `./venv/bin/python -m unittest discover tests`
- Test the real model on the samples: `./venv/bin/python scripts/check_extraction.py`
- Run every check on the samples and score them: `./venv/bin/python scripts/check_samples.py`
- Score the held-out contracts (about 6 minutes): `./venv/bin/python scripts/check_samples.py --held-out`
- Check an agreement and save a copy with comments in `output/`: `./venv/bin/python -m deallint samples/spa_1.docx samples/term_sheet.docx`
- Start everything and open Word: `./start.command` (or double-click it in Finder)
- Start only the local service: `./venv/bin/python -m deallint.service`
- Set up the sidebar once, from `addin/`: `npm install`, then `npm run certificate`
- Start only the sidebar, from `addin/`: `npm run dev`
- Build the sidebar and check its manifest, from `addin/`: `npm run build && npm run check-manifest`
- Test the sidebar's logic, from `addin/`: `npm test`
