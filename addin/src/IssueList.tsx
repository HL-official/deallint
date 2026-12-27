import { useLayoutEffect, useRef, useState } from "react";
import { excerpt, groupFindings, type Issue } from "./issues";
import { jumpTo } from "./jump";
import type { Finding } from "./service";

/** One of the two checks: still running, finished or failed. */
export type Check = { status: "reading" } | { status: "done"; findings: Finding[] } | { status: "failed"; message: string };

/** The issue being looked at, and which of its places. */
interface Current {
  id: string;
  place: number;
  problem?: string;
}

export function IssueList({ rules, terms }: { rules: Check; terms: Check }) {
  const [current, setCurrent] = useState<Current | null>(null);
  const [skipped, setSkipped] = useState<ReadonlySet<string>>(new Set());
  const list = useRef<HTMLElement>(null);
  useGlide(list);

  const termIssues = terms.status === "done" ? groupFindings(terms.findings) : [];
  const ruleIssues = rules.status === "done" ? groupFindings(rules.findings) : [];
  const all = [...termIssues, ...ruleIssues];
  const left = all.filter((issue) => !skipped.has(issue.id));
  const open = left.find((issue) => issue.id === current?.id);

  async function show(issue: Issue, place = 0) {
    setCurrent({ id: issue.id, place });
    const finding = issue.places[place];
    if (!finding.sentence) return; // for example, a term the model could not find
    const found = await jumpTo(finding).catch(() => false);
    if (found) return;
    const problem = "These words could not be found. The agreement may have changed since the check.";
    setCurrent((now) => (now?.id === issue.id && now.place === place ? { ...now, problem } : now));
  }

  function skip(issue: Issue) {
    const next = left[left.indexOf(issue) + 1] ?? left.find((other) => other !== issue);
    setSkipped(new Set([...skipped, issue.id]));
    if (next) show(next);
    else setCurrent(null);
  }

  function undo(issue: Issue) {
    setSkipped(new Set([...skipped].filter((id) => id !== issue.id)));
    show(issue);
  }

  const step = (by: number) => open && show(left[(left.indexOf(open) + by + left.length) % left.length]);
  const rows = (issues: Issue[]) =>
    issues.map((issue) => (
      <Row
        key={issue.id}
        issue={issue}
        current={issue === open ? current : null}
        skipped={skipped.has(issue.id)}
        onShow={(place) => show(issue, place)}
        onUndo={() => undo(issue)}
      />
    ));

  return (
    <>
      <main className="scroll" ref={list}>
        <Heading rules={rules} terms={terms} total={all.length} left={left.length} />
        <Group title="Differs from the term sheet" check={terms} wait="Reading the deal terms. This takes about a minute.">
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
              <button className="plain" onClick={() => skip(open)}>Skip</button>
            </>
          ) : (
            <button className="primary" onClick={() => show(left[0])}>Review one by one</button>
          )}
        </div>
      )}
    </>
  );
}

function Heading({ rules, terms, total, left }: { rules: Check; terms: Check; total: number; left: number }) {
  const count = `${left} ${left === 1 ? "issue" : "issues"}`;
  let title = `${count} to review`;
  // Never suggest the agreement is clean when part of it was not checked.
  if (rules.status === "failed" || terms.status === "failed") title = "Check not finished";
  else if (rules.status === "reading" || terms.status === "reading") title = `${count} so far`;
  else if (total === 0) title = "No issues found";
  else if (left === 0) title = "Every issue reviewed";
  return <h2 className="count" aria-live="polite">{title}</h2>;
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
    </section>
  );
}

function Row(props: {
  issue: Issue;
  current: Current | null;
  skipped: boolean;
  onShow: (place: number) => void;
  onUndo: () => void;
}) {
  const { issue, current, skipped, onShow, onUndo } = props;
  const row = useRef<HTMLDivElement>(null);
  const isOpen = current !== null;
  useLayoutEffect(() => {
    if (isOpen) row.current?.scrollIntoView({ block: "nearest" });
  }, [isOpen]);

  const { found, fix, message } = issue.places[0];
  const { sources } = issue.places[current?.place ?? 0];
  const name = found || "Check by hand";
  return (
    <div ref={row} data-id={issue.id} className={`issue${isOpen ? " open" : ""}${skipped ? " settled" : ""}`}>
      <div className="places">
        {issue.places.map(({ section, sentence }, place) =>
          sentence ? (
            <button
              key={place}
              className={current?.place === place ? "now" : ""}
              aria-label={section ? `Go to Section ${section}` : "Go to these words"}
              onClick={() => onShow(place)}
            >
              {section || "–"}
            </button>
          ) : null,
        )}
      </div>
      {skipped ? (
        <div className="settledline">
          <span>Skipped {name}</span>
          <button onClick={onUndo}>Undo</button>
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
          {current?.problem && <p className="problem" role="alert">{current.problem}</p>}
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
