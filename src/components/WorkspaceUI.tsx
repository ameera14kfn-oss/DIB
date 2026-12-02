import {useEffect, useMemo, useRef, useState, type ReactNode} from 'react';
import {AlertTriangle, Check, ChevronDown, Search, Trash2, X} from 'lucide-react';

export function StatusDot({status}: {status: string}) {
  const s = String(status || '').trim();
  const upper = s.toUpperCase();

  let dot = 'bg-[#6F7782]';
  let text = 'text-[#1C2026]';

  if (
    [
      'PUBLISHED',
      'APPROVED',
      'PASS',
      'PASSED',
      'CLOSED',
      'RESOLVED',
      'COMPLETED',
      'APPLIED',
      'ACTIVE',
      'ACKNOWLEDGED',
      'LOW',
    ].includes(upper)
  ) {
    dot = 'bg-[#1D6B4F]';
    text = 'text-[#15523C]';
  } else if (
    ['FAIL', 'FAILED', 'CRITICAL', 'OVERDUE', 'EXPIRED', 'REJECTED', 'DEACTIVATED'].includes(upper)
  ) {
    dot = 'bg-[#942626]';
    text = 'text-[#741A1A]';
  } else if (
    [
      'UNDER REVIEW',
      'PENDING',
      'PENDING POLICY ACKNOWLEDGMENT',
      'HIGH',
      'OPEN',
      'INVESTIGATING',
      'IN PROGRESS',
      'IN REMEDIATION',
      'DUE SOON (7D)',
      'DUE SOON (30D)',
      'DUE SOON',
      'MITIGATING',
      'MITIGATE',
    ].includes(upper)
  ) {
    dot = 'bg-[#B0731C]';
    text = 'text-[#82520F]';
  } else if (
    ['DRAFT', 'PLANNED', 'MEDIUM', 'MONITORING', 'CONTAINED', 'ACCEPTED', 'UNTESTED', 'NOT ASSESSED'].includes(
      upper,
    )
  ) {
    dot = upper === 'ACCEPTED' ? 'bg-[#8A6D33]' : 'bg-[#254E8C]';
    text = upper === 'ACCEPTED' ? 'text-[#6D5422]' : 'text-[#1A396B]';
  }

  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-medium ${text}`}>
      <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${dot}`} />
      <span>{s || 'Unspecified'}</span>
    </span>
  );
}

export function FeedbackBanner({
  msg,
  onDismiss,
}: {
  msg: {type: 'ok' | 'err'; text: string} | null;
  onDismiss?: () => void;
}) {
  if (!msg) return null;
  const ok = msg.type === 'ok';
  return (
    <div
      className={`flex items-center justify-between gap-3 rounded-lg border px-4 py-2.5 text-xs font-medium ${
        ok
          ? 'border-[#B9D2C4] bg-[#EFF6F2] text-[#0F1D32]'
          : 'border-[#E4C2C2] bg-[#FDF4F4] text-[#741A1A]'
      }`}
    >
      <span>{msg.text}</span>
      {onDismiss && (
        <button
          onClick={onDismiss}
          className="text-current opacity-60 hover:opacity-100 cursor-pointer"
          aria-label="Dismiss"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  );
}

export function WorkspacePageIntro({
  title,
  subtitle,
  actions,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E6E2D8] pb-3.5">
      <div>
        <h2 className="font-display text-xl font-semibold tracking-tight text-[#0F1D32]">{title}</h2>
        {subtitle && <p className="mt-0.5 text-xs text-[#5F6876]">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function DetailModal({
  open,
  title,
  subtitle,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: ReactNode;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F1D32]/40 p-4 backdrop-blur-[1px]">
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-lg border border-[#E6E2D8] bg-white shadow-xl">
        <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-[#E6E2D8] bg-[#FAF8F4] px-5 py-4">
          <div>
            <h3 className="font-display text-lg font-semibold text-[#0F1D32]">{title}</h3>
            {subtitle && <p className="mt-0.5 text-xs text-[#5F6876]">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="rounded border border-[#E6E2D8] bg-white p-1.5 text-[#5F6876] hover:text-[#1C2026] cursor-pointer"
            aria-label="Close details"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

export function ConfirmDeleteModal({
  open,
  title,
  itemLabel,
  description,
  busy,
  onCancel,
  onConfirm,
}: {
  open: boolean;
  title: string;
  itemLabel: string;
  description?: string;
  busy?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F1D32]/45 p-4 backdrop-blur-[1px]">
      <div className="w-full max-w-md rounded-lg border border-[#E6E2D8] bg-white shadow-xl">
        <div className="flex items-start gap-3 border-b border-[#E6E2D8] bg-[#FAF8F4] px-5 py-4">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-[#E4C2C2] bg-[#FDF4F4] text-[#942626]">
            <AlertTriangle className="h-4 w-4" />
          </div>
          <div>
            <h3 className="font-display text-base font-semibold text-[#0F1D32]">{title}</h3>
            <p className="mt-0.5 text-xs text-[#5F6876]">This removal will be permanently recorded in the Audit Trail.</p>
          </div>
        </div>
        <div className="space-y-3 p-5 text-xs text-[#1C2026]">
          <div className="rounded-md border border-[#E6E2D8] bg-[#FAF8F4] px-3 py-2 font-medium text-[#0F1D32]">
            {itemLabel}
          </div>
          <p className="text-[#5F6876]">
            {description ||
              'Records referenced by downstream controls, evidence, findings, or remediation tasks are protected from deletion until unlinked.'}
          </p>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onCancel} disabled={busy} className={BTN_SECONDARY}>
              Cancel
            </button>
            <button type="button" onClick={onConfirm} disabled={busy} className={BTN_DANGER}>
              <Trash2 className="h-3.5 w-3.5" />
              {busy ? 'Deleting...' : 'Confirm Delete'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export function LoadingState({label}: {label: string}) {
  return (
    <div className="rounded-lg border border-[#E6E2D8] bg-white px-5 py-8 text-center text-xs font-medium text-[#5F6876]">
      {label}
    </div>
  );
}

export interface SelectOption {
  value: string;
  label: string;
  meta?: string;
}

export function SearchableSelect({
  options,
  value,
  onChange,
  placeholder = 'Select an option...',
  searchPlaceholder = 'Search list...',
  allowEmpty = false,
  emptyLabel = 'None',
  disabled = false,
  className = '',
}: {
  options: SelectOption[];
  value: string;
  onChange: (val: string) => void;
  placeholder?: string;
  searchPlaceholder?: string;
  allowEmpty?: boolean;
  emptyLabel?: string;
  disabled?: boolean;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const selected = useMemo(() => options.find((o) => o.value === value), [options, value]);
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter(
      (o) => o.label.toLowerCase().includes(q) || (o.meta && o.meta.toLowerCase().includes(q)),
    );
  }, [options, query]);

  return (
    <div ref={wrapRef} className={`relative ${className}`}>
      <button
        type="button"
        disabled={disabled}
        onClick={() => {
          setOpen((v) => !v);
          setQuery('');
        }}
        className="flex w-full items-center justify-between gap-2 rounded-md border border-[#D7D2C6] bg-white px-3 py-1.5 text-left text-xs text-[#1C2026] transition hover:border-[#0F1D32] focus:border-[#0F1D32] focus:outline-none disabled:opacity-50 cursor-pointer"
      >
        <span className={`truncate ${selected ? 'text-[#1C2026]' : 'text-[#7F8794]'}`}>
          {selected ? selected.label : value ? value : placeholder}
        </span>
        <ChevronDown className="h-3.5 w-3.5 shrink-0 text-[#7F8794]" />
      </button>

      {open && (
        <div className="absolute left-0 right-0 top-full z-40 mt-1 rounded-md border border-[#E6E2D8] bg-white shadow-lg">
          <div className="border-b border-[#EFECE4] p-1.5">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2 top-2 h-3 w-3 text-[#7F8794]" />
              <input
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={searchPlaceholder}
                className="w-full rounded border border-[#E6E2D8] bg-[#FAF8F4] py-1 pl-6 pr-2 text-xs text-[#1C2026] placeholder:text-[#7F8794] focus:border-[#0F1D32] focus:bg-white focus:outline-none"
              />
            </div>
          </div>
          <div className="max-h-56 overflow-y-auto p-1">
            {allowEmpty && (
              <button
                type="button"
                onClick={() => {
                  onChange('');
                  setOpen(false);
                }}
                className={`flex w-full items-center justify-between rounded px-2.5 py-1.5 text-left text-xs cursor-pointer ${
                  value === '' ? 'bg-[#F3EFE6] font-semibold text-[#0F1D32]' : 'text-[#5F6876] hover:bg-[#FAF8F4]'
                }`}
              >
                <span>{emptyLabel}</span>
                {value === '' && <Check className="h-3.5 w-3.5 text-[#8A6D33]" />}
              </button>
            )}
            {filtered.length === 0 ? (
              <div className="px-2.5 py-2 text-[11px] text-[#7F8794]">No matching options</div>
            ) : (
              filtered.map((opt) => {
                const isSel = opt.value === value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => {
                      onChange(opt.value);
                      setOpen(false);
                    }}
                    className={`flex w-full items-center justify-between gap-2 rounded px-2.5 py-1.5 text-left text-xs cursor-pointer ${
                      isSel ? 'bg-[#F3EFE6] font-semibold text-[#0F1D32]' : 'text-[#1C2026] hover:bg-[#FAF8F4]'
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="truncate">{opt.label}</div>
                      {opt.meta && <div className="truncate text-[10px] text-[#5F6876]">{opt.meta}</div>}
                    </div>
                    {isSel && <Check className="h-3.5 w-3.5 shrink-0 text-[#8A6D33]" />}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export function SearchableMultiSelect({
  options,
  values,
  onChange,
  placeholder = 'Select linked records...',
  searchPlaceholder = 'Search items...',
  className = '',
}: {
  options: SelectOption[];
  values: string[];
  onChange: (vals: string[]) => void;
  placeholder?: string;
  searchPlaceholder?: string;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter(
      (o) => o.label.toLowerCase().includes(q) || (o.meta && o.meta.toLowerCase().includes(q)),
    );
  }, [options, query]);

  const selectedLabels = options.filter((o) => values.includes(o.value)).map((o) => o.label);

  const toggle = (val: string) => {
    if (values.includes(val)) {
      onChange(values.filter((v) => v !== val));
    } else {
      onChange([...values, val]);
    }
  };

  return (
    <div ref={wrapRef} className={`relative ${className}`}>
      <button
        type="button"
        onClick={() => {
          setOpen((v) => !v);
          setQuery('');
        }}
        className="flex w-full items-center justify-between gap-2 rounded-md border border-[#D7D2C6] bg-white px-3 py-1.5 text-left text-xs text-[#1C2026] transition hover:border-[#0F1D32] focus:border-[#0F1D32] focus:outline-none cursor-pointer"
      >
        <span className={`truncate ${selectedLabels.length > 0 ? 'text-[#1C2026]' : 'text-[#7F8794]'}`}>
          {selectedLabels.length > 0
            ? `${selectedLabels.length} selected: ${selectedLabels.slice(0, 2).join(', ')}${selectedLabels.length > 2 ? '...' : ''}`
            : placeholder}
        </span>
        <ChevronDown className="h-3.5 w-3.5 shrink-0 text-[#7F8794]" />
      </button>

      {open && (
        <div className="absolute left-0 right-0 top-full z-40 mt-1 rounded-md border border-[#E6E2D8] bg-white shadow-lg">
          <div className="flex items-center justify-between gap-2 border-b border-[#EFECE4] p-1.5">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-2 top-2 h-3 w-3 text-[#7F8794]" />
              <input
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={searchPlaceholder}
                className="w-full rounded border border-[#E6E2D8] bg-[#FAF8F4] py-1 pl-6 pr-2 text-xs text-[#1C2026] placeholder:text-[#7F8794] focus:border-[#0F1D32] focus:bg-white focus:outline-none"
              />
            </div>
            {values.length > 0 && (
              <button
                type="button"
                onClick={() => onChange([])}
                className="shrink-0 px-2 py-1 text-[11px] font-medium text-[#8A6D33] hover:text-[#0F1D32] cursor-pointer"
              >
                Clear
              </button>
            )}
          </div>
          <div className="max-h-56 overflow-y-auto p-1">
            {filtered.length === 0 ? (
              <div className="px-2.5 py-2 text-[11px] text-[#7F8794]">No matching items</div>
            ) : (
              filtered.map((opt) => {
                const checked = values.includes(opt.value);
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => toggle(opt.value)}
                    className={`flex w-full items-center gap-2.5 rounded px-2.5 py-1.5 text-left text-xs cursor-pointer ${
                      checked ? 'bg-[#F3EFE6] font-medium text-[#0F1D32]' : 'text-[#1C2026] hover:bg-[#FAF8F4]'
                    }`}
                  >
                    <span
                      className={`flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded border ${
                        checked ? 'border-[#0F1D32] bg-[#0F1D32] text-white' : 'border-[#D7D2C6] bg-white'
                      }`}
                    >
                      {checked && <Check className="h-2.5 w-2.5" />}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="truncate">{opt.label}</div>
                      {opt.meta && <div className="truncate text-[10px] text-[#5F6876]">{opt.meta}</div>}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export function TableToolbar({
  searchValue,
  onSearchChange,
  searchPlaceholder = 'Search records...',
  filters,
  sortOptions,
  sortKey,
  onSortKeyChange,
  sortDir,
  onSortDirToggle,
  totalCount,
  filteredCount,
}: {
  searchValue: string;
  onSearchChange: (val: string) => void;
  searchPlaceholder?: string;
  filters?: Array<{
    label: string;
    value: string;
    options: string[];
    onChange: (val: string) => void;
  }>;
  sortOptions?: Array<{value: string; label: string}>;
  sortKey?: string;
  onSortKeyChange?: (val: string) => void;
  sortDir?: 'asc' | 'desc';
  onSortDirToggle?: () => void;
  totalCount: number;
  filteredCount: number;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-[#EFECE4] bg-[#FAF8F4] px-4 py-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative w-56 sm:w-64">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#7F8794]" />
          <input
            value={searchValue}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder={searchPlaceholder}
            className="w-full rounded-md border border-[#D7D2C6] bg-white py-1 pl-8 pr-6 text-xs text-[#1C2026] placeholder:text-[#7F8794] focus:border-[#0F1D32] focus:outline-none"
          />
          {searchValue && (
            <button
              type="button"
              onClick={() => onSearchChange('')}
              className="absolute right-2 top-2 text-[#7F8794] hover:text-[#1C2026] cursor-pointer"
              aria-label="Clear filter"
            >
              <X className="h-3 w-3" />
            </button>
          )}
        </div>

        {filters?.map((f) => (
          <select
            key={f.label}
            aria-label={f.label}
            value={f.value}
            onChange={(e) => f.onChange(e.target.value)}
            className="rounded-md border border-[#D7D2C6] bg-white px-2.5 py-1 text-xs text-[#1C2026] focus:border-[#0F1D32] focus:outline-none"
          >
            {f.options.map((opt) => (
              <option key={opt} value={opt}>
                {f.label}: {opt}
              </option>
            ))}
          </select>
        ))}

        {sortOptions && sortKey && onSortKeyChange && (
          <div className="flex items-center gap-1">
            <select
              aria-label="Sort by"
              value={sortKey}
              onChange={(e) => onSortKeyChange(e.target.value)}
              className="rounded-md border border-[#D7D2C6] bg-white px-2.5 py-1 text-xs text-[#1C2026] focus:border-[#0F1D32] focus:outline-none"
            >
              {sortOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  Sort: {opt.label}
                </option>
              ))}
            </select>
            {onSortDirToggle && (
              <button
                type="button"
                onClick={onSortDirToggle}
                className="rounded-md border border-[#D7D2C6] bg-white px-2 py-1 font-mono text-[11px] text-[#0F1D32] hover:bg-[#F3EFE6] cursor-pointer"
                title="Toggle sort direction"
              >
                {sortDir === 'asc' ? 'ASC' : 'DESC'}
              </button>
            )}
          </div>
        )}
      </div>

      <div className="font-mono text-[11px] text-[#5F6876] tabular-nums">
        Showing {filteredCount} of {totalCount}
      </div>
    </div>
  );
}

export const INPUT_CLS =
  'w-full rounded-md border border-[#D7D2C6] bg-white px-3 py-1.5 text-xs text-[#1C2026] placeholder:text-[#7F8794] focus:border-[#0F1D32] focus:outline-none';
export const LABEL_CLS = 'block text-[11px] font-semibold uppercase tracking-[0.06em] text-[#5F6876]';
export const BTN_PRIMARY =
  'inline-flex items-center gap-1.5 rounded-md bg-[#0F1D32] px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-[#182C4B] disabled:opacity-50 cursor-pointer';
export const BTN_CHAMPAGNE =
  'inline-flex items-center gap-1.5 rounded-md border border-[#C6AD78] bg-[#FAF5EA] px-3.5 py-1.5 text-xs font-semibold text-[#6D5422] transition hover:bg-[#F3E9D2] disabled:opacity-50 cursor-pointer';
export const BTN_SECONDARY =
  'inline-flex items-center gap-1.5 rounded-md border border-[#D7D2C6] bg-white px-3 py-1.5 text-xs font-medium text-[#1C2026] transition hover:bg-[#FAF8F4] disabled:opacity-50 cursor-pointer';
export const BTN_DANGER =
  'inline-flex items-center gap-1.5 rounded-md border border-[#E4C2C2] bg-[#FDF4F4] px-3 py-1.5 text-xs font-semibold text-[#942626] transition hover:bg-[#F9E4E4] disabled:opacity-50 cursor-pointer';
