export function App({ inWord }: { inWord: boolean }) {
  return (
    <div className="glass">
      <header className="top">
        <h1 className="brand">DealLint</h1>
      </header>
      <main className="content">
        <p>{inWord ? "Connected to Word." : "Open this page from Word to check an agreement."}</p>
      </main>
    </div>
  );
}
