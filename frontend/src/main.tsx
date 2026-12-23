import React from "react";
import ReactDOM from "react-dom/client";

import ErrorBoundary from "./components/ErrorBoundary";
import App from "./App";
import "./app.css";

// Before the first picture, so the sign-in page has the right colours too.
document.documentElement.dataset.theme =
  localStorage.getItem("wgdss-theme") === "light" ? "light" : "dark";
const rootElement = document.getElementById("root");

if (!rootElement) {
  throw new Error("Root element not found");
}

ReactDOM.createRoot(rootElement).render(
  <React.StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </React.StrictMode>,
);
