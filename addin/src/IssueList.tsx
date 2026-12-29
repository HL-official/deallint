import { useLayoutEffect, useRef, useState } from "react";
import { makeChange } from "./change";
import { excerpt, groupFindings, isNote, shortSection, type Issue } from "./issues";
import { jumpTo } from "./jump";
import { counted, differentDealReason, isDifferentDeal, scoreTitle, termLabel, withChanges } from "./score";
import type { DealTerm, Result } from "./service";
import { undoChange } from "./undo";

/** One of the two checks: still running, finished or failed. */
export type Check = { status: "reading" } | ({ status: "done" } & Result) | { status: "failed"; message: string };

/** The issue being looked at, and which of its places. */
interface Current {
  id: string;
  place: number;
  problem?: string;
}

/** What the reader decided about an issue. */
type Decision = "skipped" | "changed";

export function IssueList({ rules, terms, onStartOver }: { rules: Check; terms: Check; onStartOver: () => void }) {
  const [current, setCurrent] = useState<Current | null>(null);
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const [reviewAnyway, setReviewAnyway] = useState(false);
  const [changing, setChanging] = useState(false);
  const busy = useRef(false); // locks at once, before the buttons are drawn as disabled
  const list = useRef<HTMLElement>(null);
  useGlide(list);

  const termIssues = terms.status === "done" ? groupFindings(terms.findings) : [];
  const ruleIssues = rules.status === "done" ? groupFindings(rules.findings) : [];
  const all = [...termIssues, ...ruleIssues];
  const left = all.filter((issue) => !decisions[issue.id]);
  const corrections = all
    .filter((issue) => decisions[issue.id] === "changed")
    .reduce((sum, issue) => sum + issue.places.length, 0);
  const dealTerms = terms.status === "done" ? (terms.terms ?? []) : [];
  const termsNow = withChanges(dealTerms, termIssues, (issue) => decisions[issue.id] === "changed");
  const open = left.find((issue) => issue.id === current?.id);

  async function show(issue: Issue, place = 0) {
    setCurrent({ id: issue.id, place });
    const finding = issue.places[place];
    if (!finding.sentence) return; // for example, a term the model could not find
    const found = await jumpTo(finding).catch(() => false);
    if (found) return;
    report(issue, "These words could not be found. The agreement may have changed since the check.");
  }

  /** Show a problem under the issue, if it is still the open one. */
  function report(issue: Issue, problem: string) {
    setCurrent((now) => (now?.id === issue.id ? { ...now, problem } : now));
  }

  /** Run one edit at a time, so a second click cannot edit the agreement twice. */
  async function edit(issue: Issue, work: () => Promise<void>) {
    if (busy.current) return;
    busy.current = true;
    setChanging(true);
    try {
      await work();
    } catch {
      report(issue, "Word reported an error. Check these words in the agreement.");
    } finally {
      busy.current = false;
      setChanging(false);
    }
  }

  const change = (issue: Issue) =>
    edit(issue, async () => {
      const result = await makeChange(issue.places);
      if (result === "changed") settle(issue, "changed");
      else if (result === "untracked") report(issue, "Word would not turn on Track Changes, so DealLint changed nothing. The document may be protected.");
      else report(issue, "DealLint could not tell exactly which words to change, so it changed nothing.");
    });

  function settle(issue: Issue, decision: Decision) {
    const next = left[left.indexOf(issue) + 1] ?? left.find((other) => other !== issue);
    setDecisions((now) => ({ ...now, [issue.id]: decision }));
    if (next) show(next);
    else setCurrent(null);
  }

  function undo(issue: Issue) {
    if (decisions[issue.id] === "skipped") return reopen(issue);
    setCurrent({ id: issue.id, place: 0 }); // so a problem shows under this issue
    edit(issue, async () => {
      if (await undoChange(issue.places)) reopen(issue);
      else report(issue, "DealLint left this alone, because its change was accepted or edited in Word. Change it there if you need to.");
    });
  }

  function reopen(issue: Issue) {
    setDecisions(({ [issue.id]: _, ...rest }) => rest);
    show(issue);
  }

  const step = (by: number) => open && show(left[(left.indexOf(open) + by + left.length) % left.length]);
  const rows = (issues: Issue[]) =>
    issues.map((issue) => (
      <Row
        key={issue.id}
        issue={issue}
        current={issue === open ? current : null}
        problem={issue.id === current?.id ? current.problem : undefined}
        decision={decisions[issue.id]}
        busy={changing}
        onShow={(place) => show(issue, place)}
        onUndo={() => undo(issue)}
      />
    ));

  // Uses the terms as they were checked, so an Undo cannot bring the warning back.
  if (isDifferentDeal(dealTerms) && !reviewAnyway) {
    return <DifferentDeal terms={dealTerms} onReview={() => setReviewAnyway(true)} onStartOver={onStartOver} />;
  }

  return (
    <>
      <main className="scroll" ref={list}>
        <Heading rules={rules} terms={terms} dealTerms={termsNow} total={all.length} left={left.length} corrections={corrections} />
        <Group title="Differs from the term sheet" check={terms} wait="Reading the deal terms. This takes about a minute, or several for a long agreement.">
          {rows(termIssues)}
        </Group>
        <Group title="Drafting" check={rules} wait="Checking the drafting.">
          {rows(ruleIssues)}
        </Group>
      </main>
      {left.length > 0 && (
        <div className="dock">
          {open ? (
            <>
              <Step label="Previous issue" path="M4 10l4-4 4 4" onClick={() => step(-1)} />
              <Step label="Next issue" path="M4 6l4 4 4-4" onClick={() => step(1)} />
              <button className="plain" disabled={changing} onClick={() => settle(open, "skipped")}>Skip</button>
              {open.places.every((place) => place.fix) && (
                <button className="primary" disabled={changing} onClick={() => change(open)}>
                  {open.places.length > 1 ? `Change all ${open.places.length}` : "Change"}
                </button>
              )}
            </>
          ) : (
            <button className="primary wide" onClick={() => show(left[0])}>Review one by one</button>
          )}
        </div>
      )}
    </>
  );
}

function Heading(props: { rules: Check; terms: Check; dealTerms: DealTerm[]; total: number; left: number; corrections: number }) {
  const { rules, terms, dealTerms, total, left, corrections } = props;
  const [showTerms, setShowTerms] = useState(false);
  const count = `${left} ${left === 1 ? "issue" : "issues"}`;
  const finished = rules.status === "done" && terms.status === "done";
  // Never suggest the agreement is clean when part of it was not checked.
  let title = `${count} so far`;
  if (rules.status === "failed" || terms.status === "failed") title = "Check not finished";
  else if (finished) title = scoreTitle(dealTerms);
  const progress = total === 0 ? "No issues found" : left === 0 ? "Every issue reviewed" : `${count} to review`;
  const summary = corrections
    ? `${corrections} ${corrections === 1 ? "correction is" : "corrections are"} marked as tracked changes. Accept or reject them in Word’s Review tab.`
    : "You made no changes to the agreement.";
  return (
    <>
      <div className="count" aria-live="polite">
        <h2>{title}</h2>
        {finished && (
          <>
            <div className="score" aria-hidden="true">
              {counted(dealTerms).map((term) => <i key={term.name} className={term.status} />)}
            </div>
            <div className="tally">
              <span>{progress}</span>
              <button aria-expanded={showTerms} onClick={() => setShowTerms(!showTerms)}>
                {showTerms ? "Hide terms" : "Show all terms"}
              </button>
            </div>
          </>
        )}
        {total > 0 && left === 0 && <p>{summary}</p>}
      </div>
      {finished && showTerms && (
        <dl className="ledger">
          {dealTerms.map((term) => (
            <div key={term.name}>
              <dt>{termLabel(term)}</dt>
              <TermValue term={term} />
            </div>
          ))}
        </dl>
      )}
    </>
  );
}

function TermValue({ term }: { term: DealTerm }) {
  if (term.status === "not_given") return <dd className="none">Not in the term sheet</dd>;
  if (term.status === "check") return <dd className="none">To check</dd>;
  if (term.status === "differs") return <dd><del>{term.agreement}</del> <ins>{term.term_sheet}</ins></dd>;
  return <dd>{term.term_sheet}</dd>;
}

/** Shown in place of the list, because comparing two unrelated deals gives a list of useless issues. */
function DifferentDeal(props: { terms: DealTerm[]; onReview: () => void; onStartOver: () => void }) {
  const { terms, onReview, onStartOver } = props;
  const company = terms.find((term) => term.name === "company");
  const investor = terms.find((term) => term.name === "investor");
  return (
    <>
      <main className="scroll">
        <div className="count" role="alert">
          <h2>These don’t look like the same deal</h2>
          <p>{differentDealReason(terms)}</p>
        </div>
        <dl className="deals">
          <div>
            <dt>This agreement</dt>
            <dd>{company?.agreement}<span>{investor?.agreement}</span></dd>
          </div>
          <div>
            <dt>Term sheet</dt>
            <dd>{company?.term_sheet}<span>{investor?.term_sheet}</span></dd>
          </div>
        </dl>
      </main>
      <div className="dock">
        <button className="plain first" onClick={onReview}>Review anyway</button>
        <button className="primary last" onClick={onStartOver}>Change term sheet</button>
      </div>
    </>
  );
}

function Group(props: { title: string; check: Check; wait: string; children: React.ReactNode[] }) {
  const { title, check, wait, children } = props;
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
      {check.status === "done" && children.length === 0 && <p className="note">No issues found.</p>}
      {children}
      {check.status === "done" &&
        check.findings.filter(isNote).map(({ message }) => <p key={message} className="note">{message}</p>)}
    </section>
  );
}

function Row(props: {
  issue: Issue;
  current: Current | null;
  problem?: string;
  decision?: Decision;
  busy: boolean;
  onShow: (place: number) => void;
  onUndo: () => void;
}) {
  const { issue, current, problem, decision, busy, onShow, onUndo } = props;
  const row = useRef<HTMLDivElement>(null);
  const isOpen = current !== null;
  useLayoutEffect(() => {
    if (isOpen) row.current?.scrollIntoView({ block: "nearest" });
  }, [isOpen]);

  const { found, fix, message } = issue.places[0];
  const { sources } = issue.places[current?.place ?? 0];
  const name = found || "Check by hand";
  return (
    <div ref={row} data-id={issue.id} className={`issue${isOpen ? " open" : ""}${decision ? " settled" : ""}`}>
      <div className="places">
        {issue.places.map(({ section, sentence }, place) =>
          sentence ? (
            <button
              key={place}
              className={current?.place === place ? "now" : ""}
              aria-label={!section ? "Go to these words" : /^\d/.test(section) ? `Go to Section ${section}` : `Go to the ${section}`}
              onClick={() => onShow(place)}
            >
              {shortSection(section)}
            </button>
          ) : null,
        )}
      </div>
      {decision ? (
        <div>
          <div className="settledline">
            <span>{decision === "changed" ? `Changed to ${fix}` : `Skipped ${name}`}</span>
            <button disabled={busy} onClick={onUndo}>Undo</button>
          </div>
          {problem && <p className="problem" role="alert">{problem}</p>}
        </div>
      ) : (
        <div>
          <button className="head" aria-expanded={isOpen} onClick={() => onShow(0)}>
            <span className="words">
              {fix ? <><del>{found}</del> <ins>{fix}</ins></> : name}
            </span>
            <span className="why">{message}</span>
          </button>
          {isOpen && sources.length > 0 && (
            <dl className="sources">
              {sources.map((source) => {
                const quote = excerpt(source.sentence, source.words);
                return (
                  <div key={source.label}>
                    <dt>{source.label}</dt>
                    <dd>{quote.before}<mark>{quote.words}</mark>{quote.after}</dd>
                  </div>
                );
              })}
            </dl>
          )}
          {problem && <p className="problem" role="alert">{problem}</p>}
        </div>
      )}
    </div>
  );
}

function Step({ label, path, onClick }: { label: string; path: string; onClick: () => void }) {
  return (
    <button className="step" aria-label={label} onClick={onClick}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d={path} /></svg>
    </button>
  );
}

/** Rows glide to their new place, and new rows fade in. */
function useGlide(list: React.RefObject<HTMLElement | null>) {
  const before = useRef(new Map<string, number>());
  useLayoutEffect(() => {
    if (!list.current) return;
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const now = new Map<string, number>();
    for (const row of list.current.querySelectorAll<HTMLElement>("[data-id]")) {
      const id = row.dataset.id!;
      const old = before.current.get(id);
      now.set(id, row.offsetTop);
      if (calm || old === row.offsetTop) continue;
      const from =
        old === undefined
          ? { opacity: 0, transform: "translateY(10px)" }
          : { transform: `translateY(${old - row.offsetTop}px)` };
      row.animate([from, { opacity: 1, transform: "none" }], { duration: 420, easing: "cubic-bezier(.22, 1, .36, 1)" });
    }
    before.current = now;
  });
}
