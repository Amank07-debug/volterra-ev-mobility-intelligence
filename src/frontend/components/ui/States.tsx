import { AlertTriangle, Inbox, RotateCw } from "lucide-react";

export function ErrorState({ error, onRetry, compact }: { error?: Error; onRetry?: () => void; compact?: boolean }) {
  return (
    <div role="alert" className={`flex flex-col items-center justify-center gap-2 text-center ${compact ? "py-4" : "py-10"}`}>
      <AlertTriangle className="h-5 w-5 text-bad" aria-hidden />
      <p className="text-sm font-medium text-ink">Couldn&apos;t load this data</p>
      {error?.message && <p className="max-w-md text-xs text-muted">{error.message}</p>}
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-1 inline-flex items-center gap-1.5 rounded-md border border-line px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-2"
        >
          <RotateCw className="h-3.5 w-3.5" aria-hidden /> Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ message = "No data for the selected filters.", hint }: { message?: string; hint?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-1.5 py-10 text-center">
      <Inbox className="h-5 w-5 text-muted" aria-hidden />
      <p className="text-sm text-ink">{message}</p>
      {hint && <p className="text-xs text-muted">{hint}</p>}
    </div>
  );
}
