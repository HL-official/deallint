# DealLint

DealLint checks a stock purchase agreement against its term sheet, inside Microsoft Word. It runs on a local AI model, so your documents never leave your computer.

<p>
  <img src="docs/images/issues.png" width="340" alt="The DealLint sidebar: 4 of 6 deal terms match, with a wrong price and closing date and their corrections">
  <img src="docs/images/terms.png" width="340" alt="The list of all six deal terms, with the two that differ from the term sheet corrected">
</p>

## Why I built it

At BotPro, I built a RAG-based contract review system that compared NDAs and MSAs with our company's own versions. I wanted to build something similar for a standard startup deal, where the stock purchase agreement has to match the term sheet.

I was also exploring on-premise AI for compliance-heavy industries, and legal work seemed like the right place to start. Companies like [Vesence](https://www.ycombinator.com/companies/vesence) review legal documents inside Word. DealLint is my smaller take on that idea, built from scratch to run entirely on one laptop.

## What it checks

**Against the term sheet:** company, investor, price per share, number of shares, closing date and board seats.

**In the agreement itself:**
- references to sections that don't exist
- terms that are used but never defined
- totals that don't equal shares × price
- numbers whose words and figures differ, such as "thirty (45) days"
- a party called by a name the agreement doesn’t define, such as "Investor" where it says "Purchaser"

Click an issue to jump to the words in Word. DealLint makes each correction as a tracked change, and you can undo it.

## How it works

1. The model (`qwen3:8b`, through Ollama) finds the deal terms. It reads long agreements in parts.
2. Code confirms that each answer is really in the document and is about the right thing. If it can't, DealLint asks you to check instead of guessing.
3. Code does all the comparing. The drafting checks don't use the model at all.

The sidebar is written in React and TypeScript, and the checks in Python with FastAPI. [docs/decisions.md](docs/decisions.md) explains each design choice and what was rejected.

## Results

After three rounds of testing and fixing on 14 real signed agreements, DealLint catches [69 of 83 deliberate errors](docs/scores/all_contracts.txt), asks the reader to check 11 and misses 3.
It also found what look like real mistakes in the signed agreements, such as a term used six times and never defined.

## Run it

You need a Mac with Microsoft Word, Python 3.10 or later, Node.js 22.12 or later, and [Ollama](https://ollama.com). DealLint has only been tested in Word for Mac.

**Set up once:**

```bash
git clone https://github.com/HL-official/deallint.git
cd deallint
ollama pull qwen3:8b
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

cd addin
npm install
npm run certificate   # Word only opens sidebars over HTTPS

# Tell Word about the sidebar, then restart Word
mkdir -p ~/Library/Containers/com.microsoft.Word/Data/Documents/wef
cp manifest.xml ~/Library/Containers/com.microsoft.Word/Data/Documents/wef/
```

**Start it:** double-click `start.command` in Finder, or run it in a terminal:

```bash
./start.command
```

It starts Ollama if needed, the checking service and the sidebar, and opens Word. If something is missing, it tells you what to do. Press Ctrl+C to stop.

In Word, open `samples/spa_1.docx`, choose DealLint under **Home > Add-ins**, and pick `samples/term_sheet.docx`. A short agreement takes about a minute, and a full-length one a few minutes.

**Without Word**, this saves a copy with comments in `output/`:

```bash
./venv/bin/python -m deallint samples/spa_1.docx samples/term_sheet.docx
```

**Run the tests:** `./venv/bin/python -m unittest discover tests`, and `npm test` in `addin/`.

## Known limits

- It reads Word files only, not PDFs.
- It doesn't check exhibits, except the schedule of purchasers.
- Some of the drafting issues it reports are harmless, such as "Preferred Stock" without a definition.
- It doesn't report a missing definition for the name of a law, such as "Securities Act".
- It misses a reference to the wrong section if that section exists, and parties that are swapped.
- It isn't legal advice. A lawyer should still read the agreement.

## License

[MIT](LICENSE)
