import {Fragment, useEffect, useMemo, useState, type FormEvent} from 'react';
import {Eye, Pencil, Plus, Trash2} from 'lucide-react';
import {apiRequest} from '../api';
import type {RiskRecord, User} from '../types';
import {
  BTN_DANGER,
  BTN_PRIMARY,
  BTN_SECONDARY,
  ConfirmDeleteModal,
  DetailModal,
  FeedbackBanner,
  INPUT_CLS,
  LABEL_CLS,
  LoadingState,
  SearchableSelect,
  StatusDot,
  TableToolbar,
  WorkspacePageIntro,
  type SelectOption,
} from './WorkspaceUI';

const RISK_CATEGORIES = ['Operational', 'Cybersecurity', 'Compliance', 'Third-Party', 'Fraud & AML', 'Infrastructure'];
const TREATMENT_STRATEGIES = ['Mitigate', 'Accept', 'Transfer', 'Avoid'];
const RISK_STATUSES = ['Open', 'Mitigating', 'Monitoring', 'Accepted', 'Closed'];

export default function RiskRegisterView({user}: {user: User}) {
  const [data, setData] = useState<{
    thresholds: {critical: number; high: number; medium: number};
    risks: RiskRecord[];
    assets: {id: number; name: string; department?: string; criticality?: string}[];
    controls: {id: number; control_code: string; title: string; status?: string}[];
    owners?: {name: string; meta?: string}[];
  } | null>(null);
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [search, setSearch] = useState('');
  const [filterStatus, setFilterStatus] = useState('All');
  const [filterCat, setFilterCat] = useState('All');
  const [sortKey, setSortKey] = useState('risk_score');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [detailRisk, setDetailRisk] = useState<RiskRecord | null>(null);
  const [editRisk, setEditRisk] = useState<any | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<RiskRecord | null>(null);
  const [deleting, setDeleting] = useState(false);

  const [form, setForm] = useState({
    risk_code: '',
    title: '',
    description: '',
    category: 'Cybersecurity',
    asset_id: '' as string,
    control_id: '' as string,
    likelihood: 3,
    impact: 3,
    treatment_strategy: 'Mitigate',
    owner: 'IT Security',
    status: 'Open',
    identified_date: '',
    review_date: '',
    target_resolution_date: '',
  });

  const load = () => {
    apiRequest('/api/risks')
      .then((d) => setData(d))
      .catch((e) => setMsg({type: 'err', text: e.message}));
  };

  useEffect(() => {
    load();
  }, []);

  const assetOptions = useMemo<SelectOption[]>(
    () =>
      (data?.assets || []).map((a) => ({
        value: String(a.id),
        label: a.name,
        meta: [a.department, a.criticality].filter(Boolean).join(' · '),
      })),
    [data],
  );

  const controlOptions = useMemo<SelectOption[]>(
    () =>
      (data?.controls || []).map((c) => ({
        value: String(c.id),
        label: `${c.control_code} — ${c.title}`,
        meta: c.status || undefined,
      })),
    [data],
  );

  const ownerOptions = useMemo<SelectOption[]>(() => {
    const base = (data?.owners || []).map((o) => ({value: o.name, label: o.name, meta: o.meta}));
    const seen = new Set(base.map((b) => b.value));
    for (const r of data?.risks || []) {
      if (r.owner && !seen.has(r.owner)) {
        seen.add(r.owner);
        base.push({value: r.owner, label: r.owner, meta: 'Recorded Owner'});
      }
    }
    return base;
  }, [data]);

  const filtered = useMemo(() => {
    if (!data) return [];
    const q = search.trim().toLowerCase();
    const list = data.risks.filter((r) => {
      if (filterStatus !== 'All' && r.status !== filterStatus) return false;
      if (filterCat !== 'All' && r.category !== filterCat) return false;
      if (q) {
        const hay = `${r.risk_code} ${r.title} ${r.category || ''} ${r.owner || ''} ${r.asset_name || ''} ${r.control_code || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      let cmp = 0;
      if (sortKey === 'risk_score') cmp = (a.risk_score || 0) - (b.risk_score || 0);
      else if (sortKey === 'review_date') cmp = String(a.review_date || '9999').localeCompare(String(b.review_date || '9999'));
      else if (sortKey === 'title') cmp = String(a.title || '').localeCompare(String(b.title || ''));
      else cmp = String(a.risk_code || '').localeCompare(String(b.risk_code || ''));
      return sortDir === 'asc' ? cmp : -cmp;
    });
  }, [data, search, filterStatus, filterCat, sortKey, sortDir]);

  if (!data) return <LoadingState label="Loading Enterprise Risk Register..." />;

  const canManage = user.permissions.includes('risk.manage') || user.permissions.includes('finding.manage');
  const th = data.thresholds;
  const openOnlyCount = data.risks.filter((r) => r.status === 'Open').length;
  const mitigatingCount = data.risks.filter((r) => r.status === 'Mitigating').length;
  const acceptedCount = data.risks.filter((r) => r.status === 'Accepted').length;
  const closedCount = data.risks.filter((r) => r.status === 'Closed').length;

  const getResidualRiskNote = (r: RiskRecord): string => {
    if (r.status === 'Accepted') {
      return `Formally accepted residual risk; excluded from Open/Mitigating counts and reviewed periodically (${r.review_date || 'scheduled'}).`;
    }
    if (r.status === 'Mitigating' && r.control_latest_result === 'PASS') {
      if (r.risk_code === 'RSK-002') {
        return `Mitigating control ${r.control_code} passed (${r.control_latest_date}), but residual lateral-movement & SIEM correlation lag remains until target ${r.target_resolution_date || 'TBD'}.`;
      }
      if (r.risk_code === 'RSK-004') {
        return `Mitigating control ${r.control_code} passed (${r.control_latest_date}), but manual contractor offboarding SLA lag leaves residual privilege-exposure risk until target ${r.target_resolution_date || 'TBD'}.`;
      }
      return `Mitigating control ${r.control_code} passed (${r.control_latest_date}); residual operational/scope risk remains until formal mitigation closure.`;
    }
    if (r.status === 'Open') {
      return r.control_open_findings_count
        ? `${r.control_open_findings_count} open finding(s) on ${r.control_code || 'linked control'}; risk remains Open.`
        : `Active unmitigated exposure; requires ongoing remediation until target ${r.target_resolution_date || 'TBD'}.`;
    }
    return 'Risk formally closed.';
  };

  const matrixCellTone = (score: number) => {
    if (score >= th.critical) return 'bg-[#FDF4F4] border-[#E4C2C2] text-[#741A1A]';
    if (score >= th.high) return 'bg-[#FCF6EB] border-[#E3C796] text-[#82520F]';
    if (score >= th.medium) return 'bg-[#FAF5EA] border-[#DFCFA9] text-[#1A396B]';
    return 'bg-[#EFF6F2] border-[#B9D2C4] text-[#15523C]';
  };

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      const created = await apiRequest<RiskRecord>('/api/risks', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          asset_id: form.asset_id ? Number(form.asset_id) : null,
          control_id: form.control_id ? Number(form.control_id) : null,
          identified_date: form.identified_date || null,
          review_date: form.review_date || null,
          target_resolution_date: form.target_resolution_date || null,
        }),
      });
      setForm({
        ...form,
        risk_code: '',
        title: '',
        description: '',
        identified_date: '',
        review_date: '',
        target_resolution_date: '',
      });
      setShowAdd(false);
      setMsg({type: 'ok', text: `Risk '${created.risk_code}' registered (${created.risk_level}).`});
      load();
    } catch (err: any) {
      setMsg({type: 'err', text: err.message});
    }
  };

  const handleEditSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!editRisk) return;
    setMsg(null);
    try {
      const upd = await apiRequest<RiskRecord>(`/api/risks/${editRisk.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          ...editRisk,
          asset_id: editRisk.asset_id ? Number(editRisk.asset_id) : null,
          control_id: editRisk.control_id ? Number(editRisk.control_id) : null,
          identified_date: editRisk.identified_date || null,
          review_date: editRisk.review_date || null,
          target_resolution_date: editRisk.target_resolution_date || null,
        }),
      });
      setEditRisk(null);
      setMsg({type: 'ok', text: `Risk '${upd.risk_code}' updated (Score ${upd.risk_score}/25 · ${upd.status}).`});
      load();
    } catch (err: any) {
      setMsg({type: 'err', text: err.message});
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    setMsg(null);
    try {
      await apiRequest(`/api/risks/${deleteTarget.id}`, {method: 'DELETE'});
      setMsg({type: 'ok', text: `Risk '${deleteTarget.risk_code}' deleted and recorded in Audit Trail.`});
      setDeleteTarget(null);
      load();
    } catch (err: any) {
      setMsg({type: 'err', text: err.message});
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <WorkspacePageIntro
        title="Risk Register"
        subtitle={`Total: ${data.risks.length} · Open: ${openOnlyCount} · Mitigating: ${mitigatingCount} · Accepted: ${acceptedCount} · Closed: ${closedCount} · Thresholds: Medium >=${th.medium}, High >=${th.high}, Critical >=${th.critical}`}
        actions={
          canManage ? (
            <button onClick={() => setShowAdd(!showAdd)} className={BTN_PRIMARY}>
              <Plus className="h-3.5 w-3.5" /> {showAdd ? 'Hide Form' : 'Register Risk'}
            </button>
          ) : undefined
        }
      />

      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-lg border border-[#E4C2C2] bg-[#FDF4F4] px-4 py-3">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#741A1A]">Open Risks</div>
          <div className="mt-1 font-mono text-xl font-semibold text-[#741A1A] tabular-nums">{openOnlyCount}</div>
          <div className="text-[11px] text-[#741A1A]/80">Active unmitigated exposures</div>
        </div>
        <div className="rounded-lg border border-[#E3C796] bg-[#FCF6EB] px-4 py-3">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#82520F]">Mitigating Risks</div>
          <div className="mt-1 font-mono text-xl font-semibold text-[#82520F] tabular-nums">{mitigatingCount}</div>
          <div className="text-[11px] text-[#82520F]/85">Residual risk remains despite PASS controls</div>
        </div>
        <div className="rounded-lg border border-[#E6D9BD] bg-[#FCF9F1] px-4 py-3">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#6D5422]">Accepted Risks</div>
          <div className="mt-1 font-mono text-xl font-semibold text-[#6D5422] tabular-nums">{acceptedCount}</div>
          <div className="text-[11px] text-[#6D5422]/85">Classified separately (RSK-005)</div>
        </div>
        <div className="rounded-lg border border-[#B9D2C4] bg-[#EFF6F2] px-4 py-3">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#15523C]">Closed Risks</div>
          <div className="mt-1 font-mono text-xl font-semibold text-[#15523C] tabular-nums">{closedCount}</div>
          <div className="text-[11px] text-[#15523C]/85">Passing control tests never auto-close risks</div>
        </div>
      </div>

      {/* 5x5 Light-Theme Matrix */}
      <div className="rounded-lg border border-[#E6E2D8] bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-[#0F1D32]">5×5 Inherent Risk Matrix</h3>
          <span className="text-[11px] text-[#5F6876]">
            A passing control test verifies a point-in-time technical check only and never automatically closes a risk. Accepted risks ({acceptedCount}) are tracked separately.
          </span>
        </div>
        <div className="mt-3 grid grid-cols-6 gap-1.5 text-center text-xs">
          <div className="py-2 text-[11px] font-semibold text-[#5F6876]">Lik \ Imp</div>
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="py-2 text-[11px] font-semibold text-[#0F1D32]">
              Impact {i}
            </div>
          ))}
          {[5, 4, 3, 2, 1].map((l) => (
            <Fragment key={l}>
              <div className="flex items-center justify-center text-[11px] font-semibold text-[#0F1D32]">Lik {l}</div>
              {[1, 2, 3, 4, 5].map((i) => {
                const sc = l * i;
                const cnt = data.risks.filter((r) => Number(r.likelihood) === l && Number(r.impact) === i).length;
                return (
                  <div
                    key={`${l}-${i}`}
                    className={`rounded border py-2.5 font-mono text-xs font-semibold tabular-nums ${matrixCellTone(sc)}`}
                  >
                    {sc}
                    {cnt > 0 ? ` (${cnt})` : ''}
                  </div>
                );
              })}
            </Fragment>
          ))}
        </div>
      </div>

      {canManage && showAdd && (
        <form onSubmit={handleCreate} className="space-y-4 rounded-lg border border-[#E6E2D8] bg-white p-5">
          <h3 className="text-sm font-semibold text-[#0F1D32]">Register New Risk</h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className={LABEL_CLS}>Risk Code (optional)</label>
              <input value={form.risk_code} onChange={(e) => setForm({...form, risk_code: e.target.value})} className={`mt-1 ${INPUT_CLS}`} placeholder="Auto-generated if blank" />
            </div>
            <div>
              <label className={LABEL_CLS}>Risk Title*</label>
              <input required value={form.title} onChange={(e) => setForm({...form, title: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
            </div>
            <div>
              <label className={LABEL_CLS}>Category</label>
              <select value={form.category} onChange={(e) => setForm({...form, category: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>
                {RISK_CATEGORIES.map((c) => <option key={c}>{c}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className={LABEL_CLS}>Description</label>
            <textarea rows={2} value={form.description} onChange={(e) => setForm({...form, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <div>
              <label className={LABEL_CLS}>Linked Asset</label>
              <SearchableSelect
                className="mt-1"
                options={assetOptions}
                value={form.asset_id}
                onChange={(val) => setForm({...form, asset_id: val})}
                allowEmpty
                emptyLabel="Unlinked"
                placeholder="Select asset..."
                searchPlaceholder="Search assets..."
              />
            </div>
            <div>
              <label className={LABEL_CLS}>Mitigating Control</label>
              <SearchableSelect
                className="mt-1"
                options={controlOptions}
                value={form.control_id}
                onChange={(val) => setForm({...form, control_id: val})}
                allowEmpty
                emptyLabel="Unlinked"
                placeholder="Select control..."
                searchPlaceholder="Search controls..."
              />
            </div>
            <div>
              <label className={LABEL_CLS}>Treatment Strategy</label>
              <select value={form.treatment_strategy} onChange={(e) => setForm({...form, treatment_strategy: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>
                {TREATMENT_STRATEGIES.map((t) => <option key={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className={LABEL_CLS}>Risk Owner*</label>
              <SearchableSelect
                className="mt-1"
                options={ownerOptions}
                value={form.owner}
                onChange={(val) => setForm({...form, owner: val})}
                placeholder="Select owner..."
                searchPlaceholder="Search owners..."
              />
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <div>
              <label className={LABEL_CLS}>Likelihood (1-5): {form.likelihood}</label>
              <input type="range" min={1} max={5} value={form.likelihood} onChange={(e) => setForm({...form, likelihood: Number(e.target.value)})} className="mt-2 w-full accent-[#0F1D32]" />
            </div>
            <div>
              <label className={LABEL_CLS}>Impact (1-5): {form.impact}</label>
              <input type="range" min={1} max={5} value={form.impact} onChange={(e) => setForm({...form, impact: Number(e.target.value)})} className="mt-2 w-full accent-[#0F1D32]" />
            </div>
            <div>
              <label className={LABEL_CLS}>Initial Status</label>
              <select value={form.status} onChange={(e) => setForm({...form, status: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>
                {RISK_STATUSES.map((s) => <option key={s}>{s}</option>)}
              </select>
            </div>
            <div className="flex items-end font-mono text-sm font-semibold text-[#0F1D32] tabular-nums">
              Score: {form.likelihood * form.impact} / 25
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div><label className={LABEL_CLS}>Identified Date</label><input type="date" value={form.identified_date} onChange={(e) => setForm({...form, identified_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Review Date</label><input type="date" value={form.review_date} onChange={(e) => setForm({...form, review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Target Resolution Date</label><input type="date" value={form.target_resolution_date} onChange={(e) => setForm({...form, target_resolution_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
          </div>
          <div className="flex gap-2">
            <button type="submit" className={BTN_PRIMARY}>Save Risk</button>
            <button type="button" onClick={() => setShowAdd(false)} className={BTN_SECONDARY}>Cancel</button>
          </div>
        </form>
      )}

      {/* Search, Filter, Sort + Table */}
      <div className="overflow-hidden rounded-lg border border-[#E6E2D8] bg-white">
        <TableToolbar
          searchValue={search}
          onSearchChange={setSearch}
          searchPlaceholder="Search risk code, title, asset, owner..."
          filters={[
            {label: 'Status', value: filterStatus, options: ['All', ...RISK_STATUSES], onChange: setFilterStatus},
            {label: 'Category', value: filterCat, options: ['All', ...RISK_CATEGORIES], onChange: setFilterCat},
          ]}
          sortOptions={[
            {value: 'risk_score', label: 'Risk Score'},
            {value: 'risk_code', label: 'Risk Code'},
            {value: 'review_date', label: 'Review Date'},
            {value: 'title', label: 'Title'},
          ]}
          sortKey={sortKey}
          onSortKeyChange={setSortKey}
          sortDir={sortDir}
          onSortDirToggle={() => setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))}
          totalCount={data.risks.length}
          filteredCount={filtered.length}
        />

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase tracking-wider text-[#5F6876]">
              <tr>
                <th className="px-3.5 py-2.5">Code</th>
                <th className="px-3.5 py-2.5">Title &amp; Residual Risk Context</th>
                <th className="px-3.5 py-2.5">Asset / Control</th>
                <th className="px-3.5 py-2.5">L×I</th>
                <th className="px-3.5 py-2.5">Level</th>
                <th className="px-3.5 py-2.5">Treatment</th>
                <th className="px-3.5 py-2.5">Review Date</th>
                <th className="px-3.5 py-2.5">Status</th>
                <th className="px-3.5 py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE4]">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-3.5 py-6 text-center text-[#5F6876]">
                    No enterprise risks match the active search/filters.
                  </td>
                </tr>
              ) : (
                filtered.map((r) => (
                  <tr key={r.id} className="hover:bg-[#FAF8F4]/70">
                    <td className="px-3.5 py-2.5 font-mono font-semibold text-[#8A6D33]">{r.risk_code}</td>
                    <td className="px-3.5 py-2.5">
                      <div className="font-medium text-[#0F1D32]">{r.title}</div>
                      <div className="mt-0.5 text-[11px] text-[#5F6876]">{getResidualRiskNote(r)}</div>
                    </td>
                    <td className="px-3.5 py-2.5 text-[#5F6876]">
                      <div>{r.asset_name || '—'} · {r.control_code || '—'}</div>
                      {r.control_latest_result && (
                        <div className="mt-0.5"><StatusDot status={r.control_latest_result} /></div>
                      )}
                    </td>
                    <td className="px-3.5 py-2.5 font-mono tabular-nums">
                      {r.likelihood}×{r.impact} = <strong>{r.risk_score}</strong>
                    </td>
                    <td className="px-3.5 py-2.5"><StatusDot status={r.risk_level_computed || r.risk_level} /></td>
                    <td className="px-3.5 py-2.5 text-[#5F6876]">{r.treatment_strategy || '—'}</td>
                    <td className="px-3.5 py-2.5 font-mono text-[11px] text-[#5F6876] tabular-nums">{r.review_date || '—'}</td>
                    <td className="px-3.5 py-2.5"><StatusDot status={r.status} /></td>
                    <td className="px-3.5 py-2.5 text-right whitespace-nowrap space-x-1.5">
                      <button onClick={() => setDetailRisk(r)} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                        <Eye className="h-3 w-3" /> View
                      </button>
                      {canManage && (
                        <>
                          <button onClick={() => setEditRisk({...r})} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                            <Pencil className="h-3 w-3" /> Edit
                          </button>
                          <button onClick={() => setDeleteTarget(r)} className={`${BTN_DANGER} px-2 py-1 text-[11px]`}>
                            <Trash2 className="h-3 w-3" /> Delete
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* View Details Modal */}
      <DetailModal
        open={Boolean(detailRisk)}
        title={detailRisk ? `${detailRisk.risk_code} — ${detailRisk.title}` : ''}
        subtitle={detailRisk ? `${detailRisk.category || 'Risk'} · Score ${detailRisk.risk_score}/25 (${detailRisk.risk_level_computed || detailRisk.risk_level})` : ''}
        onClose={() => setDetailRisk(null)}
      >
        {detailRisk && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <div><div className={LABEL_CLS}>Status</div><div className="mt-1"><StatusDot status={detailRisk.status} /></div></div>
              <div><div className={LABEL_CLS}>Treatment</div><div className="mt-1 font-medium">{detailRisk.treatment_strategy || '—'}</div></div>
              <div><div className={LABEL_CLS}>Owner</div><div className="mt-1 font-medium">{detailRisk.owner || '—'}</div></div>
              <div><div className={LABEL_CLS}>Linked Asset</div><div className="mt-1">{detailRisk.asset_name || '—'}</div></div>
              <div><div className={LABEL_CLS}>Mitigating Control</div><div className="mt-1">{detailRisk.control_code ? `${detailRisk.control_code} — ${detailRisk.control_title}` : '—'}</div></div>
              <div><div className={LABEL_CLS}>Control Latest Test</div><div className="mt-1">{detailRisk.control_latest_result ? `${detailRisk.control_latest_result} (${detailRisk.control_latest_date || '—'})` : 'Untested'}</div></div>
              <div><div className={LABEL_CLS}>Identified Date</div><div className="mt-1 font-mono">{detailRisk.identified_date || '—'}</div></div>
              <div><div className={LABEL_CLS}>Review Date</div><div className="mt-1 font-mono">{detailRisk.review_date || '—'}</div></div>
              <div><div className={LABEL_CLS}>Target Resolution</div><div className="mt-1 font-mono">{detailRisk.target_resolution_date || '—'}</div></div>
            </div>
            <div className="rounded-md border border-[#E6D9BD] bg-[#FCF9F1] p-3 text-[11px] text-[#6D5422]">
              <strong className="text-[#0F1D32]">Residual Risk &amp; Closure Governance:</strong>{' '}
              {getResidualRiskNote(detailRisk)}
            </div>
            <div>
              <div className={LABEL_CLS}>Description</div>
              <p className="mt-1 whitespace-pre-line text-[#1C2026]">{detailRisk.description || '—'}</p>
            </div>
          </div>
        )}
      </DetailModal>

      {/* Edit Risk Modal */}
      <DetailModal
        open={Boolean(editRisk)}
        title={editRisk ? `Edit Risk ${editRisk.risk_code}` : ''}
        subtitle="Changes write before/after audit diffs and recalculate inherent score automatically."
        onClose={() => setEditRisk(null)}
      >
        {editRisk && (
          <form onSubmit={handleEditSave} className="space-y-3.5">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div><label className={LABEL_CLS}>Title*</label><input required value={editRisk.title || ''} onChange={(e) => setEditRisk({...editRisk, title: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Category</label><select value={editRisk.category || 'Operational'} onChange={(e) => setEditRisk({...editRisk, category: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>{RISK_CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select></div>
            </div>
            <div><label className={LABEL_CLS}>Description</label><textarea rows={2} value={editRisk.description || ''} onChange={(e) => setEditRisk({...editRisk, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label className={LABEL_CLS}>Asset</label>
                <SearchableSelect
                  className="mt-1"
                  options={assetOptions}
                  value={editRisk.asset_id ? String(editRisk.asset_id) : ''}
                  onChange={(val) => setEditRisk({...editRisk, asset_id: val})}
                  allowEmpty
                  emptyLabel="Unlinked"
                  searchPlaceholder="Search assets..."
                />
              </div>
              <div>
                <label className={LABEL_CLS}>Control</label>
                <SearchableSelect
                  className="mt-1"
                  options={controlOptions}
                  value={editRisk.control_id ? String(editRisk.control_id) : ''}
                  onChange={(val) => setEditRisk({...editRisk, control_id: val})}
                  allowEmpty
                  emptyLabel="Unlinked"
                  searchPlaceholder="Search controls..."
                />
              </div>
              <div>
                <label className={LABEL_CLS}>Status</label>
                <select value={editRisk.status || 'Open'} onChange={(e) => setEditRisk({...editRisk, status: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>
                  {RISK_STATUSES.map((s) => <option key={s}>{s}</option>)}
                </select>
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
              <div><label className={LABEL_CLS}>Likelihood (1-5)</label><input type="number" min={1} max={5} value={editRisk.likelihood} onChange={(e) => setEditRisk({...editRisk, likelihood: Number(e.target.value)})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Impact (1-5)</label><input type="number" min={1} max={5} value={editRisk.impact} onChange={(e) => setEditRisk({...editRisk, impact: Number(e.target.value)})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Treatment</label><select value={editRisk.treatment_strategy || 'Mitigate'} onChange={(e) => setEditRisk({...editRisk, treatment_strategy: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>{TREATMENT_STRATEGIES.map((t) => <option key={t}>{t}</option>)}</select></div>
              <div>
                <label className={LABEL_CLS}>Owner</label>
                <SearchableSelect
                  className="mt-1"
                  options={ownerOptions}
                  value={editRisk.owner || ''}
                  onChange={(val) => setEditRisk({...editRisk, owner: val})}
                  searchPlaceholder="Search owners..."
                />
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Identified Date</label><input type="date" value={editRisk.identified_date || ''} onChange={(e) => setEditRisk({...editRisk, identified_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Review Date</label><input type="date" value={editRisk.review_date || ''} onChange={(e) => setEditRisk({...editRisk, review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Target Resolution Date</label><input type="date" value={editRisk.target_resolution_date || ''} onChange={(e) => setEditRisk({...editRisk, target_resolution_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditRisk(null)} className={BTN_SECONDARY}>Cancel</button>
              <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            </div>
          </form>
        )}
      </DetailModal>

      <ConfirmDeleteModal
        open={Boolean(deleteTarget)}
        title="Delete Enterprise Risk"
        itemLabel={deleteTarget ? `${deleteTarget.risk_code} — ${deleteTarget.title}` : ''}
        busy={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={handleDelete}
      />
    </div>
  );
}
