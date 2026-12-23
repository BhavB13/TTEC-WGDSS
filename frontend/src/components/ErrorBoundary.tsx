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
    console.error("WGDSS screen error", error, info.componentStack);
  }

  handleReload = (): void => {
    window.location.reload();
  };

  render(): ReactNode {
    if (!this.state.message) {
      return this.props.children;
    }

    return (
      <div className="crash">
        <h1>This screen has stopped.</h1>
        <p>Nothing on it is current. Reload before using WGDSS again.</p>
        <button type="button" onClick={this.handleReload}>
          Reload
        </button>
        <small>{this.state.message}</small>
      </div>
    );
  }
}
