import { Component, type ErrorInfo, type ReactNode } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

interface ErrorBoundaryProps {
  children: ReactNode;
  fallbackTitle?: string;
  compact?: boolean;
}

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error?.message || "Unexpected rendering error.",
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("[ErrorBoundary]", error, info.componentStack);
  }

  handleReset = () => {
    this.setState({ hasError: false, message: "" });
  };

  render() {
    if (!this.state.hasError) {
      return this.props.children;
    }

    const { fallbackTitle = "Something went wrong", compact = false } = this.props;
    return (
      <div
        className="panel"
        style={{
          padding: compact ? 18 : 32,
          margin: compact ? 0 : 24,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          textAlign: "center",
          gap: 10,
          borderColor: "rgba(224, 108, 117, 0.35)",
        }}
      >
        <div
          className="empty-icon"
          style={{ color: "var(--status-err)", borderColor: "rgba(224, 108, 117, 0.3)" }}
        >
          <AlertTriangle size={18} />
        </div>
        <div style={{ fontWeight: 600, fontSize: 14 }}>{fallbackTitle}</div>
        <div
          className="mono"
          style={{
            fontSize: 11.5,
            color: "var(--text-muted)",
            maxWidth: 520,
            overflowWrap: "anywhere",
          }}
        >
          {this.state.message}
        </div>
        <div className="row-actions" style={{ marginTop: 4 }}>
          <button type="button" className="btn btn-sm btn-primary" onClick={this.handleReset}>
            <RotateCcw size={13} /> Retry
          </button>
          {!compact && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => window.location.reload()}
            >
              Reload App
            </button>
          )}
        </div>
      </div>
    );
  }
}
