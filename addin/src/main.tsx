import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./styles.css";

// Wait until Office is ready, then draw the sidebar.
Office.onReady(({ host }) => {
  const inWord = host === Office.HostType.Word;
  createRoot(document.getElementById("root")!).render(<App inWord={inWord} />);
});
