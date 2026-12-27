import { useRef, useState } from "react";
import { readAgreement } from "./agreement";
import { checkRules, checkTerms, type Finding } from "./service";

/** One of the two checks: still running, finished or failed. */
type Check = { status: "reading" } | { status: "done"; findings: Finding[] } | { status: "failed"; message: string };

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
    const follow = async (request: Promise<Finding[]>, show: (check: Check) => void) => {
      const result = await request.then(
        (findings): Check => ({ status: "done", findings }),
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
      <main className="scroll" aria-live="polite">
        {!inWord ? (
          <p className="note">Open DealLint from Word to check an agreement.</p>
        ) : started ? (
          <Results rules={rules} terms={terms} />
        ) : (
          <Start termSheet={termSheet} onChoose={setTermSheet} onCheck={check} />
        )}
      </main>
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

function Results({ rules, terms }: { rules: Check; terms: Check }) {
  const total = countIssues(rules) + countIssues(terms);
  const reading = rules.status === "reading" || terms.status === "reading";
  // Never say "0 issues found" when part of the agreement was not checked.
  const failed = rules.status === "failed" || terms.status === "failed";
  return (
    <>
      <h2 className="count">
        {failed ? "Check not finished" : `${issues(total)} ${reading ? "so far" : "found"}`}
      </h2>
      <Group title="Differs from the term sheet" check={terms} wait="Reading the deal terms. This takes about a minute." />
      <Group title="Drafting" check={rules} wait="Checking the drafting." />
    </>
  );
}

function Group({ title, check, wait }: { title: string; check: Check; wait: string }) {
  return (
    <section>
      <h3 className="group">{title}</h3>
      {check.status === "reading" && (
        <div className="note">
          {wait}
          <div className="track"><i /></div>
        </div>
      )}
      {check.status === "failed" && <p className="note" role="alert">{check.message}</p>}
      {check.status === "done" && <p className="note">{issues(countIssues(check))}</p>}
    </section>
  );
}

/** The same problem in several places counts as one issue. */
function countIssues(check: Check) {
  return check.status === "done" ? new Set(check.findings.map((finding) => finding.type + finding.message)).size : 0;
}

function issues(count: number) {
  return `${count} ${count === 1 ? "issue" : "issues"}`;
}
