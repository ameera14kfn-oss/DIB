import {useEffect, useState} from 'react';
import {AlertTriangle, ArrowUpRight, CalendarClock, CheckCircle2, Clock, ShieldAlert} from 'lucide-react';
import {apiRequest} from '../api';
import type {ControlTestingSummary, ReviewAlertItem, User, ValidationFlag} from '../types';
import {LoadingState, StatusDot} from './WorkspaceUI';

function KpiCard({
  label,
  value,
  sub,
  tone = 'default',
}: {
  label: string;
  value: string | number;
  sub: string;
  tone?: 'default' | 'forest' | 'champagne' | 'danger';
}) {
  const valueTone =
    tone === 'danger'
      ? 'text-[#942626]'
      : tone === 'champagne'
        ? 'text-[#6D5422]'
        : tone === 'forest'
          ? 'text-[#15523C]'
          : 'text-[#0F1D32]';

  return (
    <div className="rounded-lg border border-[#E6E2D8] bg-white p-4 shadow-[0_1px_2px_rgba(15,29,50,0.03)]">
      <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#5F6876]">{label}</div>
      <div className={`mt-1.5 font-mono text-2xl font-semibold tracking-tight tabular-nums ${valueTone}`}>{value}</div>
      <div className="mt-1 text-[11px] text-[#5F6876]">{sub}</div>
    </div>
  );
}

const SERIES_PALETTE = ['#0F1D32', '#254E8C', '#C6AD78', '#1D6B4F', '#5F6876', '#942626'];

function LightBarChart({
  title,
  subtitle,
  items,
  fixedColors,
}: {
  title: string;
  subtitle?: string;
  items: {label: string; value: number}[];
  fixedColors?: Record<string, string>;
}) {
  const maxVal = Math.max(1, ...items.map((i) => Number(i.value || 0)));
  return (
    <div className="rounded-lg border border-[#E6E2D8] bg-white p-5">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="text-sm font-semibold text-[#0F1D32]">{title}</h3>
        {subtitle && <span className="text-[11px] text-[#5F6876]">{subtitle}</span>}
      </div>
      {items.length === 0 ? (
        <p className="mt-4 text-xs text-[#5F6876]">No records recorded yet.</p>
      ) : (
        <div className="mt-4 space-y-3">
          {items.map((item, idx) => {
            const val = Number(item.value || 0);
            const pct = Math.round((val / maxVal) * 100);
            const barColor =
              (fixedColors && fixedColors[item.label]) || SERIES_PALETTE[idx % SERIES_PALETTE.length];
            return (
              <div key={item.label || idx}>
                <div className="flex justify-between text-xs">
                  <span className="font-medium text-[#1C2026]">{item.label || 'Unspecified'}</span>
                  <span className="font-mono font-semibold text-[#0F1D32] tabular-nums">{val}</span>
                </div>
                <div className="mt-1 h-2 w-full overflow-hidden rounded bg-[#EFECE4]">
                  <div className="h-full rounded transition-all" style={{width: `${pct}%`, backgroundColor: barColor}} />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function LightDonutChart({
  title,
  subtitle,
  items,
  colorMap,
}: {
  title: string;
  subtitle?: string;
  items: {label: string; value: number}[];
  colorMap?: Record<string, string>;
}) {
  const total = items.reduce((sum, i) => sum + Number(i.value || 0), 0);
  const radius = 38;
  const circ = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="rounded-lg border border-[#E6E2D8] bg-white p-5">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="text-sm font-semibold text-[#0F1D32]">{title}</h3>
        {subtitle && <span className="text-[11px] text-[#5F6876]">{subtitle}</span>}
      </div>
      {total === 0 ? (
        <p className="mt-4 text-xs text-[#5F6876]">No records recorded yet.</p>
      ) : (
        <div className="mt-4 flex flex-wrap items-center gap-6">
          <div className="relative h-28 w-28 shrink-0">
            <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90">
              <circle cx="50" cy="50" r={radius} fill="none" stroke="#EFECE4" strokeWidth="13" />
              {items.map((item, idx) => {
                const val = Number(item.value || 0);
                if (val <= 0) return null;
                const seg = (val / total) * circ;
                const strokeDasharray = `${seg} ${circ - seg}`;
                const strokeDashoffset = -offset;
                offset += seg;
                const stroke = (colorMap && colorMap[item.label]) || SERIES_PALETTE[idx % SERIES_PALETTE.length];
                return (
                  <circle
                    key={item.label || idx}
                    cx="50"
                    cy="50"
                    r={radius}
                    fill="none"
                    stroke={stroke}
                    strokeWidth="13"
                    strokeDasharray={strokeDasharray}
                    strokeDashoffset={strokeDashoffset}
                  />
                );
              })}
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="font-mono text-lg font-semibold text-[#0F1D32] tabular-nums">{total}</span>
              <span className="text-[10px] uppercase tracking-wider text-[#5F6876]">Total</span>
            </div>
          </div>
          <div className="flex-1 space-y-2">
            {items.map((item, idx) => {
              const color = (colorMap && colorMap[item.label]) || SERIES_PALETTE[idx % SERIES_PALETTE.length];
              const pct = Math.round((Number(item.value || 0) / total) * 100);
              return (
                <div key={item.label || idx} className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span className="h-2.5 w-2.5 rounded-sm" style={{backgroundColor: color}} />
                    <span className="text-[#1C2026]">{item.label || 'Unspecified'}</span>
                  </div>
                  <span className="font-mono text-[#5F6876] tabular-nums">
                    <strong className="text-[#0F1D32]">{item.value}</strong> ({pct}%)
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

export default function DashboardView({
  user,
  onNavigate,
}: {
  user: User;
  onNavigate?: (page: string) => void;
}) {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [alertFilter, setAlertFilter] = useState<'all' | 'overdue' | 'overdue_ca' | 'soon7' | 'soon30'>('all');

  useEffect(() => {
    apiRequest('/api/dashboard')
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  if (error) {
    return (
      <div className="rounded-lg border border-[#E4C2C2] bg-[#FDF4F4] p-4 text-xs text-[#741A1A]">{error}</div>
    );
  }
  if (!data) return <LoadingState label="Loading Executive Dashboard..." />;

  if (data.mode === 'employee' || user.role_name === 'Employee') {
    return (
      <div className="space-y-6">
        <div className="border-b border-[#E6E2D8] pb-3.5">
          <h2 className="font-display text-xl font-semibold text-[#0F1D32]">Overview</h2>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <KpiCard label="Published Policies" value={data.published_policies} sub="Active" />
          <KpiCard
            label="Acknowledgments"
            value={data.my_acknowledgments}
            sub="Recorded"
            tone="forest"
          />
          <KpiCard
            label="Pending"
            value={data.pending_mandatory}
            sub={data.pending_mandatory ? 'Action required' : 'Up to date'}
            tone={data.pending_mandatory ? 'danger' : 'forest'}
          />
        </div>
      </div>
    );
  }

  const m = data.metrics;
  const ch = data.charts;
  const ct: ControlTestingSummary = data.control_testing || {
    total_controls: m.total_controls || 0,
    tested_controls: m.tested_controls || 0,
    untested_controls: m.untested_controls || 0,
    passed_controls: m.passed_controls || 0,
    failed_controls: m.failed_controls || 0,
    control_pass_rate: m.control_pass_rate ?? 0,
    coverage_pct: m.control_coverage_pct ?? 0,
    untested_control_codes: [],
    published_untested_codes: [],
    total_assessment_records: m.total_assessments || 0,
    passed_assessment_records: m.passed_assessments || 0,
    failed_assessment_records: m.failed_assessments || 0,
  };
  const flags: ValidationFlag[] = data.validation_flags || [];
  const alertsData = data.review_alerts || {
    items: [],
    counts: {overdue_reviews: 0, overdue_corrective_actions: 0, due_within_7_days: 0, due_within_30_days: 0},
  };
  const alertItems: ReviewAlertItem[] = alertsData.items || [];
  const filteredAlerts = alertItems.filter((a) => {
    if (alertFilter === 'overdue') return a.urgency === 'Overdue' || a.urgency === 'Expired';
    if (alertFilter === 'overdue_ca')
      return (a.urgency === 'Overdue' || a.urgency === 'Expired') && a.entity_type === 'Action';
    if (alertFilter === 'soon7') return a.days_remaining >= 0 && a.days_remaining <= 7;
    if (alertFilter === 'soon30') return a.days_remaining >= 0 && a.days_remaining <= 30;
    return true;
  });

  const latestControlAssessments: any[] = data.latest_control_assessments || data.latest_automated_results || [];

  const riskColors: Record<string, string> = {
    Critical: '#942626',
    High: '#B0731C',
    Medium: '#254E8C',
    Low: '#1D6B4F',
  };

  const testingColors: Record<string, string> = {
    'Tested PASS': '#1D6B4F',
    'Tested FAIL': '#942626',
    Untested: '#C6AD78',
  };

  const mandatoryScopeLabel =
    (m.mandatory_policy_codes || []).length > 0
      ? (m.mandatory_policy_codes as string[]).join(', ')
      : `${m.mandatory_policies_count ?? 0} published policies`;

  return (
    <div className="space-y-6">
      {/* Executive Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E6E2D8] pb-3.5">
        <div>
          <h2 className="font-display text-xl font-semibold tracking-tight text-[#0F1D32]">Executive Overview</h2>
          <p className="mt-0.5 text-xs text-[#5F6876]">
            Live SQLite assurance metrics · Governance status (Published/Approved/Under Review) does not confirm technical testing compliance.
          </p>
        </div>
        {onNavigate && (
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => onNavigate('reports')}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#C6AD78] bg-[#FAF5EA] px-3 py-1.5 text-xs font-semibold text-[#6D5422] hover:bg-[#F3E9D2] cursor-pointer"
            >
              Executive Report <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => onNavigate('evidence')}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#D7D2C6] bg-white px-3 py-1.5 text-xs font-medium text-[#0F1D32] hover:bg-[#FAF8F4] cursor-pointer"
            >
              Evidence &amp; Checks <ArrowUpRight className="h-3.5 w-3.5 text-[#8A6D33]" />
            </button>
            <button
              onClick={() => onNavigate('risks')}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#0F1D32] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#182C4B] cursor-pointer"
            >
              Risk Register <ArrowUpRight className="h-3.5 w-3.5 text-[#C6AD78]" />
            </button>
          </div>
        )}
      </div>

      {/* Primary KPI Grid (2 rows of 4 covering all live entities) */}
      <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <KpiCard
          label="Org · Depts · Assets"
          value={m.total_assets}
          sub={`${m.total_orgs ?? 1} organization · ${m.total_depts} departments`}
        />
        <KpiCard
          label="Governance Policies"
          value={m.total_policies}
          sub={`${m.published_policies} published · ${m.pending_policies ?? 0} review · ${m.draft_policies ?? 0} draft`}
        />
        <KpiCard
          label="Control Coverage"
          value={`${ct.tested_controls} / ${ct.total_controls}`}
          sub={`${ct.passed_controls} latest PASS · ${ct.failed_controls} FAIL · ${ct.untested_controls} untested (${ct.coverage_pct}%)`}
          tone={ct.untested_controls > 0 ? 'champagne' : 'forest'}
        />
        <KpiCard
          label="Latest Control Pass Rate"
          value={ct.tested_controls > 0 ? `${ct.control_pass_rate}%` : '—'}
          sub={`${ct.passed_controls}/${ct.tested_controls} unique tested · ${ct.total_assessment_records} historical runs (${ct.failed_assessment_records} FAIL)`}
          tone={ct.failed_controls > 0 ? 'danger' : 'forest'}
        />
      </div>

      <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <KpiCard
          label="Evidence Vault"
          value={m.total_evidence}
          sub="SHA-256 hashed artifacts"
        />
        <KpiCard
          label="Enterprise Risks"
          value={m.total_risks ?? 0}
          sub={`${m.open_only_risks ?? 0} Open · ${m.mitigating_risks ?? 0} Mitigating · ${m.accepted_risks ?? 0} Accepted`}
          tone={(m.open_risks ?? 0) > 0 ? 'champagne' : 'forest'}
        />
        <KpiCard
          label="Audit Findings"
          value={m.total_findings ?? 0}
          sub={`${m.open_findings ?? 0} Open · ${m.in_remediation_findings ?? 0} In Rem · ${m.closed_findings ?? 0} Closed`}
          tone={(m.open_findings ?? 0) > 0 ? 'champagne' : 'forest'}
        />
        <KpiCard
          label="Incidents & Deadlines"
          value={m.total_incidents ?? 0}
          sub={`${m.open_incidents} active · ${m.overdue_reviews ?? 0} overdue (${m.overdue_corrective_actions ?? 0} CA)`}
          tone={m.open_incidents > 0 || (m.overdue_reviews ?? 0) > 0 ? 'danger' : 'forest'}
        />
      </div>

      {/* Data Validation & Assurance Integrity Flags */}
      {flags.length > 0 && (
        <div className="rounded-lg border border-[#E6D9BD] bg-[#FCF9F1] p-4">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.06em] text-[#6D5422]">
            <ShieldAlert className="h-4 w-4 text-[#8A6D33]" />
            Data Validation &amp; Assurance Integrity Flags ({flags.length})
          </div>
          <div className="mt-2.5 grid grid-cols-1 gap-2.5 md:grid-cols-2">
            {flags.map((flag) => {
              const isWarn = flag.severity === 'Warning';
              return (
                <div
                  key={flag.id}
                  className={`rounded-md border px-3.5 py-2.5 text-xs ${
                    isWarn
                      ? 'border-[#E4C2C2] bg-[#FDF4F4] text-[#741A1A]'
                      : 'border-[#E6E2D8] bg-white text-[#1C2026]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-semibold">
                      {flag.code} · {flag.module}
                    </span>
                    <StatusDot status={isWarn ? 'Overdue' : 'Accepted'} />
                  </div>
                  <div className="mt-1 font-semibold text-[#0F1D32]">{flag.title}</div>
                  <p className="mt-0.5 text-[11px] leading-relaxed opacity-90">{flag.message}</p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Light-Theme Charts Row 1 */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <LightDonutChart
          title="Enterprise Risk Register"
          subtitle={`${m.open_only_risks ?? 0} Open · ${m.mitigating_risks ?? 0} Mitigating · ${m.accepted_risks ?? 0} Accepted`}
          items={ch.risks_severity || ch.risk_distribution || []}
          colorMap={riskColors}
        />
        <LightDonutChart
          title="Asset Classification"
          subtitle={`${m.total_assets} registered assets`}
          items={ch.asset_classification || []}
        />
        <LightDonutChart
          title="Latest Control Verification"
          subtitle="Unique controls (untested excluded from pass rate)"
          items={ch.control_testing || []}
          colorMap={testingColors}
        />
      </div>

      {/* Light-Theme Charts Row 2 */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <LightBarChart
          title="Controls by NIST CSF 2.0"
          subtitle={`${ct.total_controls} total controls`}
          items={ch.nist || []}
        />
        <LightBarChart
          title="Policy Governance Lifecycle"
          subtitle={`${m.ack_rate}% ack (${m.active_users_count} active users)`}
          items={ch.policies_status || []}
          fixedColors={{
            Published: '#1D6B4F',
            Approved: '#0F1D32',
            'Under Review': '#B0731C',
            Draft: '#254E8C',
            Archived: '#8F96A1',
          }}
        />
      </div>

      {/* Review Calendar Alerts + Activity Timeline */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-lg border border-[#E6E2D8] bg-white p-5 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="flex items-center gap-2 text-sm font-semibold text-[#0F1D32]">
                <CalendarClock className="h-4 w-4 text-[#8A6D33]" />
                Review Schedule &amp; Alerts
              </h3>
              <p className="mt-0.5 text-[11px] text-[#5F6876]">
                Calculated dynamically from stored dates across policies, controls, assets, risks, findings, and actions.
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5 text-[11px]">
              {[
                {id: 'all', label: `All (${alertItems.length})`},
                {id: 'overdue', label: `Overdue (${m.overdue_reviews ?? 0})`},
                {id: 'overdue_ca', label: `Overdue CA (${m.overdue_corrective_actions ?? 0})`},
                {id: 'soon7', label: `<=7d (${m.due_within_7_days ?? 0})`},
                {id: 'soon30', label: `<=30d (${m.due_within_30_days ?? 0})`},
              ].map((f) => (
                <button
                  key={f.id}
                  onClick={() => setAlertFilter(f.id as any)}
                  className={`rounded border px-2.5 py-1 font-medium cursor-pointer ${
                    alertFilter === f.id
                      ? 'border-[#0F1D32] bg-[#0F1D32] text-white'
                      : 'border-[#E6E2D8] bg-[#FAF8F4] text-[#5F6876] hover:text-[#0F1D32]'
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          {filteredAlerts.length === 0 ? (
            <div className="mt-4 flex items-center gap-2 rounded-md border border-[#E6E2D8] bg-[#FAF8F4] px-4 py-3 text-xs text-[#5F6876]">
              <CheckCircle2 className="h-4 w-4 text-[#1D6B4F]" />
              No review alerts match this filter.
            </div>
          ) : (
            <div className="mt-3 max-h-80 overflow-auto">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 border-b border-[#E6E2D8] bg-white text-[11px] uppercase tracking-wider text-[#5F6876]">
                  <tr>
                    <th className="py-2 pr-3">Entity</th>
                    <th className="py-2 pr-3">Record</th>
                    <th className="py-2 pr-3">Date Field</th>
                    <th className="py-2 pr-3">Due Date</th>
                    <th className="py-2 pr-3">Urgency</th>
                    <th className="py-2">Owner</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFECE4]">
                  {filteredAlerts.map((a, idx) => (
                    <tr key={`${a.entity_type}-${a.record_id}-${a.date_field}-${idx}`}>
                      <td className="py-2 pr-3 font-medium text-[#5F6876]">{a.entity_type}</td>
                      <td className="py-2 pr-3">
                        <span className="font-mono text-[11px] text-[#8A6D33]">{a.code}</span>{' '}
                        <span className="font-medium text-[#0F1D32]">{a.title}</span>
                      </td>
                      <td className="py-2 pr-3 text-[11px] text-[#5F6876]">{a.date_field}</td>
                      <td className="py-2 pr-3 font-mono text-[11px] tabular-nums whitespace-nowrap">
                        {a.due_date}
                        {typeof a.days_remaining === 'number' && (
                          <span className={`ml-1 ${a.days_remaining < 0 ? 'text-[#942626] font-semibold' : 'text-[#5F6876]'}`}>
                            ({a.days_remaining}d)
                          </span>
                        )}
                      </td>
                      <td className="py-2 pr-3">
                        <StatusDot status={a.urgency} />
                      </td>
                      <td className="py-2 text-[#5F6876]">{a.owner}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Recent Activity Timeline */}
        <div className="rounded-lg border border-[#E6E2D8] bg-white p-5 lg:col-span-5">
          <div className="flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-[#0F1D32]">
              <Clock className="h-4 w-4 text-[#8A6D33]" />
              Recent Activity
            </h3>
            {onNavigate && (
              <button
                onClick={() => onNavigate('audit-logs')}
                className="text-[11px] font-medium text-[#8A6D33] hover:text-[#0F1D32] cursor-pointer"
              >
                Audit Trail &rarr;
              </button>
            )}
          </div>
          {(data.recent_activity || []).length === 0 ? (
            <p className="mt-4 text-xs text-[#5F6876]">No activity recorded yet.</p>
          ) : (
            <div className="mt-3 divide-y divide-[#EFECE4]">
              {(data.recent_activity || []).map((ev: any) => (
                <div key={ev.id} className="py-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-semibold text-[#0F1D32]">{ev.action}</span>
                    <span className="font-mono text-[10px] text-[#7F8794] tabular-nums">{ev.timestamp}</span>
                  </div>
                  <div className="mt-0.5 text-[#1C2026]">{ev.change_summary}</div>
                  <div className="mt-0.5 text-[11px] text-[#5F6876]">
                    {ev.module}
                    {ev.record_id ? ` #${ev.record_id}` : ''}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Latest Unique Control Assessments + Policy Acknowledgments */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-lg border border-[#E6E2D8] bg-white p-5 lg:col-span-8">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h3 className="text-sm font-semibold text-[#0F1D32]">
              Latest Control Assessments ({latestControlAssessments.length} / {ct.total_controls} Tested)
            </h3>
            <span className="text-[11px] text-[#5F6876]">
              {ct.total_assessment_records} historical runs ({ct.passed_assessment_records} PASS,{' '}
              {ct.failed_assessment_records} historical FAIL) · {ct.untested_controls} controls untested
            </span>
          </div>
          {latestControlAssessments.length ? (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E6E2D8] text-[11px] uppercase tracking-wider text-[#5F6876]">
                  <tr>
                    <th className="py-2 pr-3">Control</th>
                    <th className="py-2 pr-3">Mode</th>
                    <th className="py-2 pr-3">Evidence</th>
                    <th className="py-2 pr-3">Latest Result</th>
                    <th className="py-2 pr-3">Date</th>
                    <th className="py-2">Scope &amp; Open Exceptions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFECE4]">
                  {latestControlAssessments.map((r: any, idx: number) => (
                    <tr key={idx}>
                      <td className="py-2 pr-3">
                        <div className="font-mono font-semibold text-[#0F1D32]">{r.control_code}</div>
                        <div className="text-[11px] text-[#5F6876]">{r.control}</div>
                      </td>
                      <td className="py-2 pr-3 text-[#5F6876]">{r.assessment_mode || 'Automated'}</td>
                      <td className="py-2 pr-3 font-mono text-[11px] text-[#1F4B99]">{r.evidence || '—'}</td>
                      <td className="py-2 pr-3">
                        <StatusDot status={r.result} />
                      </td>
                      <td className="py-2 pr-3 font-mono text-[11px] text-[#5F6876] tabular-nums">{r.assessment_date}</td>
                      <td className="py-2 text-[11px] text-[#5F6876]">
                        <div>{r.notes}</div>
                        {r.open_exceptions && (
                          <div className="mt-1 inline-flex items-center gap-1 rounded border border-[#E4C2C2] bg-[#FDF4F4] px-1.5 py-0.5 text-[10px] font-medium text-[#942626]">
                            <AlertTriangle className="h-3 w-3 shrink-0" />
                            Unresolved Exception: {r.open_exceptions} (does not auto-close)
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="mt-3 flex items-center gap-2 rounded-md border border-[#E6E2D8] bg-[#FAF8F4] px-4 py-3 text-xs text-[#5F6876]">
              <AlertTriangle className="h-4 w-4 text-[#8A6D33]" />
              No assessments recorded yet.
            </div>
          )}
        </div>

        <div className="rounded-lg border border-[#E6E2D8] bg-white p-5 lg:col-span-4">
          <h3 className="text-sm font-semibold text-[#0F1D32]">Policy Acknowledgments</h3>
          <p className="mt-1 text-[11px] text-[#5F6876]">
            <strong className="text-[#15523C]">{m.ack_rate}%</strong> mandatory acknowledgment applies to the{' '}
            <strong className="text-[#0F1D32]">{m.active_users_count} active users</strong> across applicable published mandatory policies (
            <span className="font-mono">{mandatoryScopeLabel}</span>).
          </p>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E6E2D8] text-[11px] uppercase tracking-wider text-[#5F6876]">
                <tr>
                  <th className="py-2 pr-2">Account Status</th>
                  <th className="py-2 pr-2">Ack</th>
                  <th className="py-2">Pending</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFECE4]">
                {(ch.user_ack_status || []).length === 0 ? (
                  <tr>
                    <td colSpan={3} className="py-3 text-[#5F6876]">
                      No registered user accounts yet.
                    </td>
                  </tr>
                ) : (
                  (ch.user_ack_status || []).map((r: any) => (
                    <tr key={r.label}>
                      <td className="py-2 pr-2 font-medium text-[#1C2026]">{r.label}</td>
                      <td className="py-2 pr-2 font-mono font-semibold text-[#15523C] tabular-nums">{r.acknowledged}</td>
                      <td className="py-2 font-mono font-semibold text-[#82520F] tabular-nums">{r.pending}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
          {(m.pending_ack_usernames || []).length > 0 && (
            <div className="mt-3 rounded-md border border-[#E6D9BD] bg-[#FCF9F1] px-3 py-2 text-[11px] text-[#6D5422]">
              Pending activation / acknowledgment:{' '}
              <span className="font-mono font-semibold text-[#0F1D32]">
                {(m.pending_ack_usernames as string[]).join(', ')}
              </span>{' '}
              (excluded from active-user rate until acknowledged).
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
