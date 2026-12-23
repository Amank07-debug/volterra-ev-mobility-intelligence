export function Skeleton({ className = "", label = "Loading", height }: { className?: string; label?: string; height?: number }) {
  return <div role="status" aria-label={label} className={`skeleton ${className}`} style={height ? { height } : undefined} />;
}

export function TableSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading table" className="space-y-2">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="skeleton h-8 w-full" />
      ))}
    </div>
  );
}
