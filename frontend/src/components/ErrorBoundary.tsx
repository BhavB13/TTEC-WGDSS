import { Component, type ErrorInfo, type ReactNode } from "react";

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  message: string;
}

/**
 * Catches render-time faults so a single bad field cannot blank the control
 * room. Without a boundary, any thrown error unmounts the whole React tree and
 * leaves the operator with an empty page and no indication of what happened.
 */
export default class ErrorBoundary extends Component<
  ErrorBoundaryProps,
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = { message: "" };

  static getDerivedStateFromError(error: unknown): ErrorBoundaryState {
    return {
      message:
        error instanceof Error
          ? error.message
          : "An unexpected rendering error occurred.",
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("Dashboard render error", error, info.componentStack);
  }

  handleReload = (): void => {
    window.location.reload();
  };

  render(): ReactNode {
    if (!this.state.message) {
      return this.props.children;
    }

    return (
      <div className="grid min-h-screen place-items-center bg-slate-950 p-6">
        <div className="max-w-lg rounded-2xl border border-rose-500/30 bg-rose-500/10 p-6 text-center shadow-[0_0_30px_rgba(244,63,94,0.12)]">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-rose-200">
            Dashboard error
          </p>
          <h2 className="mt-2 text-xl font-semibold text-white">
            The dashboard stopped rendering.
          </h2>
          <p className="mt-3 break-words text-sm text-rose-100/90">
            {this.state.message}
          </p>
          <p className="mt-3 text-xs text-rose-100/70">
            Displayed values are not current. Do not use this view for
            operational decisions until it reloads successfully.
          </p>
          <button
            type="button"
            onClick={this.handleReload}
            className="mt-6 rounded-md bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-cyan-400"
          >
            Reload dashboard
          </button>
        </div>
      </div>
    );
  }
}
