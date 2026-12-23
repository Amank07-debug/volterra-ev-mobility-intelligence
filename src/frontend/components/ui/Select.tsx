"use client";

export function Select({
  label,
  value,
  onChange,
  options,
  allLabel,
  className = "",
  hideLabel,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
  allLabel?: string;
  className?: string;
  hideLabel?: boolean;
}) {
  return (
    <label className={`inline-flex items-center gap-2 text-xs text-muted ${className}`}>
      <span className={hideLabel ? "sr-only" : ""}>{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-8 max-w-[14rem] rounded-md border border-line bg-surface px-2 text-sm text-ink"
      >
        {allLabel !== undefined && <option value="">{allLabel}</option>}
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}
