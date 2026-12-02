import {Fragment, useEffect, useState, type FormEvent} from 'react';
import {AlertTriangle, ChevronDown, ChevronRight, Download, FileText, FolderArchive, Search} from 'lucide-react';
import {apiDownloadFile, apiRequest} from '../api';
import deliverablesRaw from '../data/deliverables.json';
import {createZipBlob} from '../utils/zip';
import {
  BTN_CHAMPAGNE,
  BTN_DANGER,
  BTN_PRIMARY,
  BTN_SECONDARY,
  FeedbackBanner,
  INPUT_CLS,
  LABEL_CLS,
  LoadingState,
  StatusDot,
  WorkspacePageIntro,
} from './WorkspaceUI';

function toCsv(rows: any[]): string {
  if (!rows.length) return '';
  const headers = Object.keys(rows[0]);
  const esc = (v: any) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  return [headers.join(','), ...rows.map((r) => headers.map((h) => esc(r[h])).join(','))].join('\n');
}

function downloadText(content: string, filename: string, mime = 'text/csv;charset=utf-8') {
  const blob = new Blob([content], {type: mime});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

// ===================================================================
// ASSURANCE REPORTS (PDF + STRUCTURED CSV EXPORTS)
// ===================================================================
export function AssuranceReportsView() {
  const [data, setData] = useState<any>(null);
  const [tab, setTab] = useState<'summary' | 'controls' | 'risks' | 'findings' | 'acks'>('summary');
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);
  const [pdfBusy, setPdfBusy] = useState(false);

  useEffect(() => {
    apiRequest('/api/reports')
      .then(setData)
      .catch((e) => setMsg({type: 'err', text: e.message}));
  }, []);

  if (!data) return <LoadingState label="Generating Executive Assurance Report from SQLite..." />;

  const risks = data.risks || [];
  const summary = data.summary || {};
  const ct = data.control_testing || {};
  const flags = data.validation_flags || [];

  const handleDownloadPdf = async () => {
    setPdfBusy(true);
    setMsg(null);
    try {
      await apiDownloadFile('/api/reports/pdf', 'DIB_Assurance_Executive_Report.pdf');
      setMsg({type: 'ok', text: 'Executive PDF Report generated with title page, charts, validation flags, and tables.'});
    } catch (err: any) {
      setMsg({type: 'err', text: err.message || 'Failed to generate PDF report.'});
    } finally {
      setPdfBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <WorkspacePageIntro
        title="Assurance Reports"
        subtitle={`Generated: ${data.generated_at} · Authority: ${data.generated_by}`}
        actions={
          <>
            <button onClick={handleDownloadPdf} disabled={pdfBusy} className={BTN_PRIMARY}>
              <FileText className="h-3.5 w-3.5 text-[#C6AD78]" />
              {pdfBusy ? 'Building PDF...' : 'Executive Report (.pdf)'}
            </button>
            <button onClick={() => downloadText(toCsv(risks), 'DIB_Risk_Register.csv')} className={BTN_SECONDARY}>
              <Download className="h-3.5 w-3.5" /> Risks (CSV)
            </button>
            <button onClick={() => downloadText(toCsv(data.controls || []), 'DIB_Security_Controls.csv')} className={BTN_SECONDARY}>
              <Download className="h-3.5 w-3.5" /> Controls (CSV)
            </button>
            <button onClick={() => downloadText(toCsv(data.policies || []), 'DIB_Policies.csv')} className={BTN_SECONDARY}>
              <Download className="h-3.5 w-3.5" /> Policies (CSV)
            </button>
            <button onClick={() => downloadText(toCsv(data.assessments || []), 'DIB_Assessments.csv')} className={BTN_SECONDARY}>
              <Download className="h-3.5 w-3.5" /> Assessments (CSV)
            </button>
            <button onClick={() => downloadText(toCsv(data.findings || []), 'DIB_Findings.csv')} className={BTN_SECONDARY}>
              <Download className="h-3.5 w-3.5" /> Findings (CSV)
            </button>
            <button onClick={() => downloadText(toCsv(data.evidence || []), 'DIB_Evidence.csv')} className={BTN_SECONDARY}>
              <Download className="h-3.5 w-3.5" /> Evidence (CSV)
            </button>
            <button onClick={() => downloadText(toCsv(data.incidents || []), 'DIB_Incidents.csv')} className={BTN_SECONDARY}>
              <Download className="h-3.5 w-3.5" /> Incidents (CSV)
            </button>
            <button onClick={() => downloadText(toCsv(data.corrective_actions || []), 'DIB_Remediation_Actions.csv')} className={BTN_SECONDARY}>
              <Download className="h-3.5 w-3.5" /> Remediation (CSV)
            </button>
          </>
        }
      />

      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      <div className="flex flex-wrap gap-2 border-b border-[#E6E2D8] pb-3">
        {[
          {id: 'summary', label: 'Executive Summary & Integrity'},
          {id: 'controls', label: `Controls & NIST (${data.controls.length})`},
          {id: 'risks', label: `Enterprise Risks (${risks.length})`},
          {id: 'findings', label: `Findings & Incidents (${data.findings.length}/${data.incidents.length})`},
          {id: 'acks', label: 'Audit Summary'},
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as any)}
            className={`rounded-md px-3.5 py-1.5 text-xs font-semibold cursor-pointer ${
              tab === t.id
                ? 'bg-[#0F1D32] text-white'
                : 'border border-[#E6E2D8] bg-white text-[#5F6876] hover:text-[#0F1D32]'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'summary' && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-4 lg:grid-cols-6">
            <div className="rounded-lg border border-[#E6E2D8] bg-white p-4">
              <div className={LABEL_CLS}>Org · Depts · Assets</div>
              <div className="mt-1 font-mono text-2xl font-semibold text-[#0F1D32] tabular-nums">{data.assets.length}</div>
              <div className="mt-0.5 text-[11px] text-[#5F6876]">
                {(data.organizations || []).length} org · {(data.departments || []).length} depts
              </div>
            </div>
            <div className="rounded-lg border border-[#E6E2D8] bg-white p-4">
              <div className={LABEL_CLS}>Policies &amp; Ack</div>
              <div className="mt-1 font-mono text-2xl font-semibold text-[#0F1D32] tabular-nums">{data.policies.length}</div>
              <div className="mt-0.5 text-[11px] text-[#5F6876]">
                {summary.ack_rate ?? 0}% ack ({summary.active_users_count ?? 0} active users)
              </div>
            </div>
            <div className="rounded-lg border border-[#E6E2D8] bg-white p-4">
              <div className={LABEL_CLS}>Tested Controls</div>
              <div className="mt-1 font-mono text-2xl font-semibold text-[#15523C] tabular-nums">
                {ct.tested_controls ?? 0}/{ct.total_controls ?? data.controls.length}
              </div>
              <div className="mt-0.5 text-[11px] text-[#5F6876]">
                {ct.untested_controls ?? 0} untested · {ct.coverage_pct ?? 0}% cov
              </div>
            </div>
            <div className="rounded-lg border border-[#E6E2D8] bg-white p-4">
              <div className={LABEL_CLS}>Latest Pass Rate</div>
              <div className="mt-1 font-mono text-2xl font-semibold text-[#15523C] tabular-nums">
                {ct.control_pass_rate ?? 0}%
              </div>
              <div className="mt-0.5 text-[11px] text-[#5F6876]">
                {ct.total_assessment_records ?? data.assessments.length} runs ({ct.failed_assessment_records ?? 0} hist FAIL)
              </div>
            </div>
            <div className="rounded-lg border border-[#E6E2D8] bg-white p-4">
              <div className={LABEL_CLS}>Enterprise Risks</div>
              <div className="mt-1 font-mono text-2xl font-semibold text-[#6D5422] tabular-nums">
                {risks.length}
              </div>
              <div className="mt-0.5 text-[11px] text-[#5F6876]">
                {summary.open_only_risks ?? 0} Open · {summary.mitigating_risks ?? 0} Mit · {summary.accepted_risks ?? 0} Acc
              </div>
            </div>
            <div className="rounded-lg border border-[#E6E2D8] bg-white p-4">
              <div className={LABEL_CLS}>Evidence &amp; Findings</div>
              <div className="mt-1 font-mono text-2xl font-semibold text-[#0F1D32] tabular-nums">{data.evidence.length}</div>
              <div className="mt-0.5 text-[11px] text-[#5F6876]">
                SHA-256 hashed · {data.findings.length} fnd / {data.incidents.length} inc
              </div>
            </div>
          </div>

          {flags.length > 0 && (
            <div className="rounded-lg border border-[#E6D9BD] bg-[#FCF9F1] p-4">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#6D5422]">
                <AlertTriangle className="h-4 w-4 text-[#8A6D33]" />
                Report Data Validation Notes ({flags.length})
              </div>
              <ul className="mt-2 space-y-1.5 text-xs text-[#1C2026]">
                {flags.map((f: any) => (
                  <li key={f.id}>
                    <strong className="font-mono text-[#0F1D32]">{f.code}</strong>: {f.title} — {f.message}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {tab === 'controls' && (
        <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase text-[#5F6876]">
              <tr>
                <th className="px-3.5 py-2">Code</th>
                <th className="px-3.5 py-2">Title</th>
                <th className="px-3.5 py-2">NIST</th>
                <th className="px-3.5 py-2">Gov Status</th>
                <th className="px-3.5 py-2">Latest Test</th>
                <th className="px-3.5 py-2">Latest Date</th>
                <th className="px-3.5 py-2">Linked Evidence</th>
                <th className="px-3.5 py-2">Next Test</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE4]">
              {data.controls.map((c: any) => (
                <tr key={c.id}>
                  <td className="px-3.5 py-2 font-mono text-[#8A6D33]">{c.control_code}</td>
                  <td className="px-3.5 py-2">
                    <div className="font-medium text-[#0F1D32]">{c.title}</div>
                    {c.open_exceptions && (
                      <div className="mt-0.5 text-[10px] font-medium text-[#942626]">
                        Open Exception: {c.open_exceptions}
                      </div>
                    )}
                  </td>
                  <td className="px-3.5 py-2">{c.nist_function}</td>
                  <td className="px-3.5 py-2"><StatusDot status={c.status} /></td>
                  <td className="px-3.5 py-2"><StatusDot status={c.latest_assessment_result || 'Untested'} /></td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#5F6876] tabular-nums">{c.latest_assessment_date || '—'}</td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#1F4B99]">{c.linked_evidence || 'None'}</td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#5F6876] tabular-nums">{c.next_testing_date || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'risks' && (
        <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase text-[#5F6876]">
              <tr><th className="px-3.5 py-2">Code</th><th className="px-3.5 py-2">Title</th><th className="px-3.5 py-2">Control Check</th><th className="px-3.5 py-2">Score</th><th className="px-3.5 py-2">Owner</th><th className="px-3.5 py-2">Status</th></tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE4]">
              {risks.length === 0 ? (
                <tr><td colSpan={6} className="px-3.5 py-4 text-[#5F6876]">No enterprise risks registered yet.</td></tr>
              ) : (
                risks.map((r: any) => (
                  <tr key={r.id}>
                    <td className="px-3.5 py-2 font-mono text-[#8A6D33]">{r.risk_code}</td>
                    <td className="px-3.5 py-2 font-medium text-[#0F1D32]">{r.title}</td>
                    <td className="px-3.5 py-2 text-[#5F6876]">{r.control_code || '—'} ({r.control_latest_result || 'Untested'})</td>
                    <td className="px-3.5 py-2 font-mono">{r.risk_score}/25 ({r.risk_level})</td>
                    <td className="px-3.5 py-2">{r.owner}</td>
                    <td className="px-3.5 py-2"><StatusDot status={r.status} /></td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'findings' && (
        <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase text-[#5F6876]">
              <tr><th className="px-3.5 py-2">Code</th><th className="px-3.5 py-2">Finding</th><th className="px-3.5 py-2">Control Check</th><th className="px-3.5 py-2">Risk</th><th className="px-3.5 py-2">Owner</th><th className="px-3.5 py-2">Status</th></tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE4]">
              {data.findings.map((f: any) => (
                <tr key={f.id}>
                  <td className="px-3.5 py-2 font-mono text-[#8A6D33]">{f.finding_code}</td>
                  <td className="px-3.5 py-2 font-medium text-[#0B1528]">{f.title}</td>
                  <td className="px-3.5 py-2 text-[#5F6876]">{f.control_code} ({f.latest_control_result || 'Untested'})</td>
                  <td className="px-3.5 py-2 font-mono">{f.risk_score}/25 ({f.risk_level})</td>
                  <td className="px-3.5 py-2">{f.owner}</td>
                  <td className="px-3.5 py-2"><StatusDot status={f.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'acks' && (
        <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase text-[#5F6876]">
              <tr><th className="px-3.5 py-2">Action</th><th className="px-3.5 py-2">Status</th><th className="px-3.5 py-2">Events</th></tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE4]">
              {data.audit_summary.map((a: any, i: number) => (
                <tr key={i}><td className="px-3.5 py-2 font-mono">{a.action}</td><td className="px-3.5 py-2"><StatusDot status={a.status} /></td><td className="px-3.5 py-2 font-mono font-semibold tabular-nums">{a.event_count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ===================================================================
// AUDIT LOG CENTER (WITH BEFORE/AFTER DIFF INSPECTOR)
// ===================================================================
export function AuditLogCenterView() {
  const [data, setData] = useState<any>(null);
  const [actionFilter, setActionFilter] = useState('All');
  const [entityFilter, setEntityFilter] = useState('All');
  const [q, setQ] = useState('');
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const load = (af = actionFilter, ef = entityFilter, query = q) => {
    apiRequest(
      `/api/audit-logs?action_filter=${encodeURIComponent(af)}&entity_filter=${encodeURIComponent(ef)}&q=${encodeURIComponent(query)}&limit=300`,
    ).then(setData);
  };
  useEffect(() => {
    load();
  }, []);

  if (!data) return <LoadingState label="Loading Immutable Audit Trail..." />;

  const formatJson = (raw: string | null | undefined) => {
    if (!raw) return '—';
    try {
      return JSON.stringify(JSON.parse(raw), null, 2);
    } catch {
      return raw;
    }
  };

  return (
    <div className="space-y-4">
      <WorkspacePageIntro
        title="Audit Trail"
        subtitle="Immutable record of creations, updates, approvals, status transitions, and deletions"
        actions={
          <button onClick={() => downloadText(toCsv(data.logs), 'DIB_Audit_Logs.csv')} className={BTN_PRIMARY}>
            <Download className="h-3.5 w-3.5 text-[#C6AD78]" /> Export CSV
          </button>
        }
      />

      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-[#E6E2D8] bg-white p-3.5">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#7F8794]" />
          <input
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              load(actionFilter, entityFilter, e.target.value);
            }}
            placeholder="Search audit summaries, users, modules, or diff payloads..."
            className="w-full rounded-md border border-[#D7D2C6] bg-white py-1.5 pl-8 pr-3 text-xs focus:border-[#0F1D32] focus:outline-none"
          />
        </div>
        <select
          value={actionFilter}
          onChange={(e) => {
            setActionFilter(e.target.value);
            load(e.target.value, entityFilter, q);
          }}
          className="rounded-md border border-[#D7D2C6] bg-white px-3 py-1.5 text-xs"
        >
          <option value="All">All Actions</option>
          {data.actions.map((a: string) => <option key={a}>{a}</option>)}
        </select>
        <select
          value={entityFilter}
          onChange={(e) => {
            setEntityFilter(e.target.value);
            load(actionFilter, e.target.value, q);
          }}
          className="rounded-md border border-[#D7D2C6] bg-white px-3 py-1.5 text-xs"
        >
          <option value="All">All Entities</option>
          {data.entities.map((e: string) => <option key={e}>{e}</option>)}
        </select>
      </div>

      <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase tracking-wider text-[#5F6876]">
            <tr>
              <th className="px-3 py-2.5">Diff</th>
              <th className="px-3 py-2.5">Timestamp</th>
              <th className="px-3 py-2.5">User</th>
              <th className="px-3 py-2.5">Action</th>
              <th className="px-3 py-2.5">Module / Entity</th>
              <th className="px-3 py-2.5">Summary</th>
              <th className="px-3 py-2.5">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EFECE4]">
            {data.logs.map((l: any) => {
              const hasDiff = Boolean(l.previous_value || l.new_value);
              const isExpanded = expandedId === l.id;
              return (
                <Fragment key={l.id}>
                  <tr className={isExpanded ? 'bg-[#FAF8F4]' : 'hover:bg-[#FAF8F4]/70'}>
                    <td className="px-3 py-2">
                      {hasDiff ? (
                        <button
                          onClick={() => setExpandedId(isExpanded ? null : l.id)}
                          className="rounded border border-[#D7D2C6] bg-white p-1 text-[#0F1D32] hover:bg-[#FAF8F4] cursor-pointer"
                          title="Inspect before/after diff"
                        >
                          {isExpanded ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
                        </button>
                      ) : (
                        <span className="text-[#D7D2C6]">—</span>
                      )}
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] text-[#5F6876] whitespace-nowrap tabular-nums">{l.timestamp}</td>
                    <td className="px-3 py-2 font-mono">{l.username} <span className="text-[10px] text-[#5F6876]">({l.user_role})</span></td>
                    <td className="px-3 py-2 font-mono font-semibold text-[#0F1D32]">{l.action}</td>
                    <td className="px-3 py-2">
                      {l.module || l.entity_type} {l.record_id || l.entity_id ? `#${l.record_id || l.entity_id}` : ''}
                    </td>
                    <td className="px-3 py-2 text-[#1C2026]">{l.change_summary}</td>
                    <td className="px-3 py-2"><StatusDot status={l.status} /></td>
                  </tr>
                  {isExpanded && (
                    <tr className="bg-[#FAF8F4]">
                      <td colSpan={7} className="px-5 py-3">
                        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                          <div className="rounded border border-[#E6E2D8] bg-white p-3">
                            <div className={LABEL_CLS}>Previous Value</div>
                            <pre className="mt-1.5 max-h-48 overflow-auto whitespace-pre-wrap font-mono text-[11px] text-[#5F6876]">
                              {formatJson(l.previous_value)}
                            </pre>
                          </div>
                          <div className="rounded border border-[#B9D2C4] bg-white p-3">
                            <div className={LABEL_CLS}>New Value</div>
                            <pre className="mt-1.5 max-h-48 overflow-auto whitespace-pre-wrap font-mono text-[11px] text-[#0F1D32]">
                              {formatJson(l.new_value)}
                            </pre>
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ===================================================================
// USER & GOVERNANCE ADMIN
// ===================================================================
export function UserGovernanceAdminView() {
  const [data, setData] = useState<any>(null);
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);
  const [newUser, setNewUser] = useState({
    full_name: '',
    username: '',
    email: '',
    role_name: 'Employee',
    department_id: 1,
    job_title: 'Security Analyst',
    password: '',
    activate_immediately: false,
  });

  const load = () => {
    apiRequest('/api/admin')
      .then((d) => {
        setData(d);
        if (d.departments?.length) setNewUser((u) => ({...u, department_id: d.departments[0].id}));
      })
      .catch((e) => setMsg({type: 'err', text: e.message}));
  };
  useEffect(() => {
    load();
  }, []);

  if (!data) return <LoadingState label="Loading User & Governance Administration..." />;

  const handleDownloadStreamlitZip = () => {
    const files = deliverablesRaw as {fullPath: string; content: string}[];
    const blob = createZipBlob(files.map((f) => ({path: f.fullPath, content: f.content})));
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'DIB_Assurance_Hub_Streamlit.zip';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <WorkspacePageIntro
        title="Administration"
        actions={
          <>
            <button onClick={() => apiDownloadFile('/api/admin/download-db', 'cybr201.db')} className={BTN_PRIMARY}>
              <Download className="h-3.5 w-3.5 text-[#C6AD78]" /> Backup SQLite (.db)
            </button>
            <button onClick={handleDownloadStreamlitZip} className={BTN_CHAMPAGNE}>
              <FolderArchive className="h-3.5 w-3.5" /> Streamlit Bundle (.zip)
            </button>
          </>
        }
      />

      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
        <div className="border-b border-[#E6E2D8] bg-[#FAF8F4] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0F1D32]">
          Registered Accounts ({data.users.length})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E6E2D8] text-[11px] uppercase text-[#5F6876]">
            <tr>
              <th className="px-3.5 py-2">Username</th>
              <th className="px-3.5 py-2">Full Name</th>
              <th className="px-3.5 py-2">Role</th>
              <th className="px-3.5 py-2">Status</th>
              <th className="px-3.5 py-2">Last Login</th>
              <th className="px-3.5 py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EFECE4]">
            {data.users.map((u: any) => (
              <tr key={u.id}>
                <td className="px-3.5 py-2 font-mono font-semibold text-[#0F1D32]">{u.username}</td>
                <td className="px-3.5 py-2">{u.full_name}</td>
                <td className="px-3.5 py-2">
                  <select
                    value={u.role_name}
                    onChange={async (e) => {
                      try {
                        await apiRequest(`/api/admin/users/${u.id}`, {
                          method: 'PUT',
                          body: JSON.stringify({role_name: e.target.value, is_active: Boolean(u.is_active)}),
                        });
                        load();
                      } catch (err: any) {
                        setMsg({type: 'err', text: err.message});
                      }
                    }}
                    className="rounded border border-[#D7D2C6] bg-white px-2 py-1 text-xs"
                  >
                    {['Administrator', 'Security Manager', 'Employee', 'Auditor'].map((r) => (
                      <option key={r}>{r}</option>
                    ))}
                  </select>
                </td>
                <td className="px-3.5 py-2"><StatusDot status={u.registration_status} /></td>
                <td className="px-3.5 py-2 font-mono text-[11px] text-[#5F6876] tabular-nums">{u.last_login_date || '—'}</td>
                <td className="px-3.5 py-2 text-right">
                  <button
                    onClick={async () => {
                      try {
                        await apiRequest(`/api/admin/users/${u.id}`, {
                          method: 'PUT',
                          body: JSON.stringify({role_name: u.role_name, is_active: !u.is_active}),
                        });
                        load();
                      } catch (err: any) {
                        setMsg({type: 'err', text: err.message});
                      }
                    }}
                    className={u.is_active ? `${BTN_DANGER} px-2.5 py-1 text-[11px]` : `${BTN_PRIMARY} px-2.5 py-1 text-[11px]`}
                  >
                    {u.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <form
        onSubmit={async (e: FormEvent) => {
          e.preventDefault();
          try {
            await apiRequest('/api/admin/users', {method: 'POST', body: JSON.stringify(newUser)});
            setNewUser({...newUser, full_name: '', username: '', email: '', password: ''});
            setMsg({type: 'ok', text: 'User account provisioned.'});
            load();
          } catch (err: any) {
            setMsg({type: 'err', text: err.message});
          }
        }}
        className="space-y-3 rounded-lg border border-[#E6E2D8] bg-white p-5"
      >
        <h3 className="text-sm font-semibold text-[#0F1D32]">Provision New User</h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <input required value={newUser.full_name} onChange={(e) => setNewUser({...newUser, full_name: e.target.value})} placeholder="Full Name*" className={INPUT_CLS} />
          <input required value={newUser.username} onChange={(e) => setNewUser({...newUser, username: e.target.value})} placeholder="Username*" className={INPUT_CLS} />
          <input required type="email" value={newUser.email} onChange={(e) => setNewUser({...newUser, email: e.target.value})} placeholder="Email*" className={INPUT_CLS} />
          <select value={newUser.role_name} onChange={(e) => setNewUser({...newUser, role_name: e.target.value})} className={INPUT_CLS}>
            {['Employee', 'Security Manager', 'Auditor', 'Administrator'].map((r) => <option key={r}>{r}</option>)}
          </select>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <input required type="password" value={newUser.password} onChange={(e) => setNewUser({...newUser, password: e.target.value})} placeholder="Initial Password (10+ chars, complex)*" className={INPUT_CLS} />
          <label className="flex items-center gap-2 text-xs font-medium text-[#1C2026]">
            <input type="checkbox" checked={newUser.activate_immediately} onChange={(e) => setNewUser({...newUser, activate_immediately: e.target.checked})} />
            Activate Immediately
          </label>
          <button type="submit" className={BTN_PRIMARY}>Create User</button>
        </div>
      </form>

      <div className="space-y-3 rounded-lg border border-[#E6E2D8] bg-white p-5">
        <h3 className="text-sm font-semibold text-[#0F1D32]">Governance Settings &amp; Database Backup</h3>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex items-center gap-2 text-xs font-medium text-[#1C2026]">
            <input
              type="checkbox"
              checked={data.allow_self_approval}
              onChange={async (e) => {
                await apiRequest('/api/admin/settings', {
                  method: 'PUT',
                  body: JSON.stringify({allow_self_approval: e.target.checked}),
                });
                load();
              }}
            />
            Allow Administrator Self-Approval on Policy/Control Submissions
          </label>
          <button
            onClick={async () => {
              const r = await apiRequest('/api/admin/backup', {method: 'POST'});
              setMsg({type: 'ok', text: `Created timestamped backup: backups/${r.backup_file}`});
            }}
            className={BTN_SECONDARY}
          >
            Create Timestamped Backup Now
          </button>
        </div>
        <div className="text-xs text-[#5F6876]">
          SQLite Path: <code className="font-mono text-[#0F1D32]">{data.db_state.path}</code> · Preserved Tables:{' '}
          <strong className="font-mono">{Object.keys(data.db_state.tables || {}).length}</strong>
        </div>
      </div>
    </div>
  );
}
