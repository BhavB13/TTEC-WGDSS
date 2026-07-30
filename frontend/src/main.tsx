import React from "react";
import ReactDOM from "react-dom/client";

import ErrorBoundary from "./components/ErrorBoundary";
import Dashboard from "./pages/Dashboard";
import "./index.css";

const rootElement = document.getElementById("root");

if (!rootElement) {
  throw new Error("Root element not found");
}

ReactDOM.createRoot(rootElement).render(
  <React.StrictMode>
    <ErrorBoundary>
      <Dashboard />
    </ErrorBoundary>
  </React.StrictMode>,
);
