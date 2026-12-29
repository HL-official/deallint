import { useRef, useState } from "react";
import { readAgreement } from "./agreement";
import { IssueList, type Check } from "./IssueList";
import { checkRules, checkTerms, type Result } from "./service";

const READING: Check = { status: "reading" };

export function App({ inWord }: { inWord: boolean }) {
  const [termSheet, setTermSheet] = useState<File | null>(null);
  const [started, setStarted] = useState(false);
  const [rules, setRules] = useState<Check>(READING);
  const [terms, setTerms] = useState<Check>(READING);
  const run = useRef<AbortController | null>(null);

  async function check(sheet: File) {
    const { signal } = (run.current = new AbortController());
    setStarted(true);
    setRules(READING);
    setTerms(READING);

    // Show each result as soon as it arrives, unless the user has started over.
    const follow = async (request: Promise<Result>, show: (check: Check) => void) => {
      const result = await request.then(
        (found): Check => ({ status: "done", ...found }),
        (error: Error): Check => ({ status: "failed", message: error.message }),
      );
      if (!signal.aborted) show(result);
    };
    const agreement = readAgreement(); // both checks use the same copy
    follow(agreement.then((copy) => checkRules(copy, signal)), setRules);
    follow(agreement.then((copy) => checkTerms(copy, sheet, signal)), setTerms);
  }

  function startOver() {
    run.current?.abort();
    setStarted(false);
  }

  return (
    <div className="glass">
      <header className="top">
        <h1 className="brand">DealLint</h1>
        {started && (
          <div className="against">
            <span>Against {termSheet?.name}</span>
            <button onClick={startOver}>Start over</button>
          </div>
        )}
      </header>
      {started ? (
        <IssueList rules={rules} terms={terms} onStartOver={startOver} />
      ) : (
        <main className="scroll">
          {inWord ? (
            <Start termSheet={termSheet} onChoose={setTermSheet} onCheck={check} />
          ) : (
            <p className="note">Open DealLint from Word to check an agreement.</p>
          )}
        </main>
      )}
    </div>
  );
}

function Start(props: { termSheet: File | null; onChoose: (file: File) => void; onCheck: (sheet: File) => void }) {
  const { termSheet, onChoose, onCheck } = props;
  return (
    <div className="start">
      <h2>Check this agreement against its term sheet</h2>
      <p>Finds terms that don’t match, broken references and undefined terms.</p>
      <div>Term sheet</div>
      <label className="file">
        <span className="name">{termSheet?.name ?? "No file chosen"}</span>
        <span className="action">{termSheet ? "Change" : "Choose"}</span>
        <input
          type="file"
          accept=".docx"
          aria-label="Term sheet"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) onChoose(file);
          }}
        />
      </label>
      <button className="primary" disabled={!termSheet} onClick={() => termSheet && onCheck(termSheet)}>
        Check agreement
      </button>
      <div className="local">Your documents stay on this computer.</div>
    </div>
  );
}
