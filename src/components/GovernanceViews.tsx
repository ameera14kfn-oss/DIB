import {useEffect, useMemo, useState, type FormEvent} from 'react';
import {AlertTriangle, Eye, Link2, Pencil, Plus, Trash2, Unlink} from 'lucide-react';
import {apiRequest} from '../api';
import type {Control, Policy, User} from '../types';
import {PolicyDocumentCard} from './AuthGate';
import {
  BTN_CHAMPAGNE,
  BTN_DANGER,
  BTN_PRIMARY,
  BTN_SECONDARY,
  ConfirmDeleteModal,
  DetailModal,
  FeedbackBanner,
  INPUT_CLS,
  LABEL_CLS,
  LoadingState,
  SearchableMultiSelect,
  SearchableSelect,
  StatusDot,
  TableToolbar,
  WorkspacePageIntro,
  type SelectOption,
} from './WorkspaceUI';

const NIST_FUNCTIONS = ['Govern', 'Identify', 'Protect', 'Detect', 'Respond', 'Recover'];

export function ControlDocumentCard({control}: {control: Partial<Control>}) {
  return (
    <div className="rounded-lg border border-[#E6E2D8] bg-white">
      <div className="border-b border-[#E6E2D8] bg-[#FAF8F4] px-5 py-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="font-mono text-xs font-semibold text-[#8A6D33]">{control.control_code || 'NEW'}</span>
            <span className="text-[#D7D2C6]">|</span>
            <h3 className="text-sm font-semibold text-[#0F1D32]">{control.title}</h3>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <span className="inline-flex items-center gap-1.5 text-[11px] text-[#5F6876]">
              Gov: <StatusDot status={control.status || 'Draft'} />
            </span>
            <span className="inline-flex items-center gap-1.5 text-[11px] text-[#5F6876]">
              Test: <StatusDot status={control.latest_assessment_result || 'Untested'} />
            </span>
          </div>
        </div>
        <div className="mt-2 rounded border border-[#E6E2D8] bg-white px-2.5 py-1.5 text-[11px] text-[#5F6876]">
          <strong className="text-[#0F1D32]">Governance vs. Testing Notice:</strong> Governance status (
          <span className="font-medium text-[#0F1D32]">{control.status || 'Draft'}</span>) records document approval
          lifecycle only — it is not proof that this control passed technical testing.
        </div>
        {control.open_exceptions && (
          <div className="mt-2 flex items-center gap-1.5 rounded border border-[#E4C2C2] bg-[#FDF4F4] px-2.5 py-1.5 text-[11px] font-medium text-[#741A1A]">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-[#942626]" />
            <span>
              <strong>Open Exception(s) Despite Latest Check:</strong> {control.open_exceptions} — partial assessment
              scope does not auto-close unresolved findings.
            </span>
          </div>
        )}
        <div className="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-1.5 text-[11px] text-[#5F6876] sm:grid-cols-3 lg:grid-cols-5">
          <div>
            <span className="text-[#7F8794]">Version:</span>{' '}
            <span className="font-mono font-medium text-[#1C2026] tabular-nums">v{control.version_number || '1.0'}</span>
          </div>
          <div>
            <span className="text-[#7F8794]">NIST CSF 2.0:</span>{' '}
            <span className="font-medium text-[#1C2026]">{control.nist_function || '—'}</span>
          </div>
          <div>
            <span className="text-[#7F8794]">CIS Mapping:</span>{' '}
            <span className="font-mono text-[#1C2026]">{control.cis_mapping || '—'}</span>
          </div>
          <div>
            <span className="text-[#7F8794]">Department:</span>{' '}
            <span className="text-[#1C2026]">{control.responsible_department || 'IT Security'}</span>
          </div>
          <div>
            <span className="text-[#7F8794]">Owner:</span>{' '}
            <span className="text-[#1C2026]">{control.control_owner || '—'}</span>
          </div>
        </div>
        <div className="mt-1.5 grid grid-cols-2 gap-x-4 gap-y-1 text-[11px] text-[#5F6876] sm:grid-cols-4">
          <div>
            <span className="text-[#7F8794]">Implemented:</span>{' '}
            <span className="font-mono text-[#1C2026] tabular-nums">{control.implementation_date || '—'}</span>
          </div>
          <div>
            <span className="text-[#7F8794]">Latest Assessment:</span>{' '}
            <span className="font-mono text-[#1C2026] tabular-nums">
              {control.latest_assessment_date || control.last_tested_date || '—'}
            </span>
          </div>
          <div>
            <span className="text-[#7F8794]">Next Test:</span>{' '}
            <span className="font-mono text-[#1C2026] tabular-nums">{control.next_testing_date || '—'}</span>
          </div>
          <div>
            <span className="text-[#7F8794]">Review Due:</span>{' '}
            <span className="font-mono text-[#1C2026] tabular-nums">{control.review_due_date || '—'}</span>
          </div>
        </div>
        <div className="mt-1.5 text-[11px] text-[#5F6876]">
          <span className="text-[#7F8794]">Linked Evidence:</span>{' '}
          <span className="font-mono text-[#1C2026]">{control.linked_evidence || control.latest_evidence || 'None linked'}</span>
        </div>
      </div>
      <div className="grid gap-3.5 p-5 text-xs leading-relaxed text-[#1C2026]">
        <div>
          <div className={LABEL_CLS}>Description</div>
          <p className="mt-0.5 whitespace-pre-line">{control.description || '—'}</p>
        </div>
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
          <div>
            <div className={LABEL_CLS}>Control Objective</div>
            <p className="mt-0.5 whitespace-pre-line">{control.control_objective || '—'}</p>
          </div>
          <div>
            <div className={LABEL_CLS}>Risk Addressed</div>
            <p className="mt-0.5 whitespace-pre-line">{control.risk_addressed || '—'}</p>
          </div>
        </div>
        <div>
          <div className={LABEL_CLS}>Implementation Steps</div>
          <p className="mt-0.5 whitespace-pre-line">{control.implementation_steps || '—'}</p>
        </div>
        <div>
          <div className={LABEL_CLS}>Required Evidence</div>
          <p className="mt-0.5 whitespace-pre-line">{control.required_evidence || '—'}</p>
        </div>
      </div>
    </div>
  );
}

// ===================================================================
// POLICY MANAGEMENT CENTER
// ===================================================================
export function PolicyManagementView({user}: {user: User}) {
  const [data, setData] = useState<{
    policies: Policy[];
    versions: any[];
    acknowledgments: any[];
    owners?: {name: string; meta?: string}[];
    departments?: string[];
  } | null>(null);
  const [tab, setTab] = useState<'register' | 'create' | 'edit' | 'acks' | 'versions'>('register');
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detailPol, setDetailPol] = useState<Policy | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Policy | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);

  // Register search/filter/sort
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [sortKey, setSortKey] = useState('policy_code');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');

  // Create form + preview step
  const [previewDraft, setPreviewDraft] = useState<Partial<Policy> | null>(null);
  const [form, setForm] = useState({
    policy_code: '',
    title: '',
    version_number: '1.0',
    description: '',
    purpose: '',
    scope: '',
    policy_statements: '',
    responsibilities: '',
    enforcement: '',
    effective_date: '',
    last_review_date: '',
    next_review_date: '',
    expiry_date: '',
    responsible_department: 'IT Security',
    policy_owner: 'IT Security',
    mandatory_acknowledgment: true,
  });
  const [subNotes, setSubNotes] = useState('New policy submitted after preview.');

  // Edit form
  const [editId, setEditId] = useState<number>(0);
  const [editForm, setEditForm] = useState<any>({});
  const [editSummary, setEditSummary] = useState('');
  const [editMajor, setEditMajor] = useState(false);
  const [editSubmit, setEditSubmit] = useState(false);

  // Snapshot inspector
  const [snapJson, setSnapJson] = useState<Partial<Policy> | null>(null);

  const load = () => {
    apiRequest('/api/policies')
      .then((d) => {
        setData(d);
        if (d.policies?.length && !selectedId) setSelectedId(d.policies[0].id);
        if (d.policies?.length && !editId) {
          const firstEditable = d.policies.find((p: Policy) => p.status !== 'Archived') || d.policies[0];
          setEditId(firstEditable.id);
          setEditForm(firstEditable);
        }
      })
      .catch((e) => setMsg({type: 'err', text: e.message}));
  };

  useEffect(() => {
    load();
  }, []);

  const deptOptions = useMemo<SelectOption[]>(() => {
    const names = new Set<string>(data?.departments || []);
    for (const p of data?.policies || []) {
      if (p.responsible_department) names.add(p.responsible_department);
    }
    return Array.from(names).map((n) => ({value: n, label: n}));
  }, [data]);

  const ownerOptions = useMemo<SelectOption[]>(() => {
    const base = (data?.owners || []).map((o) => ({value: o.name, label: o.name, meta: o.meta}));
    const seen = new Set(base.map((b) => b.value));
    for (const p of data?.policies || []) {
      if (p.policy_owner && !seen.has(p.policy_owner)) {
        seen.add(p.policy_owner);
        base.push({value: p.policy_owner, label: p.policy_owner, meta: 'Recorded Owner'});
      }
    }
    return base;
  }, [data]);

  const editablePolicyOptions = useMemo<SelectOption[]>(
    () =>
      (data?.policies || [])
        .filter((p) => p.status !== 'Archived')
        .map((p) => ({
          value: String(p.id),
          label: `${p.policy_code} — ${p.title}`,
          meta: `v${p.version_number} · ${p.status}`,
        })),
    [data],
  );

  const filteredPolicies = useMemo(() => {
    if (!data) return [];
    const q = search.trim().toLowerCase();
    const list = data.policies.filter((p) => {
      if (statusFilter !== 'All' && p.status !== statusFilter) return false;
      if (q) {
        const hay = `${p.policy_code} ${p.title} ${p.policy_owner} ${p.responsible_department} ${p.description || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      let cmp = 0;
      if (sortKey === 'title') cmp = String(a.title || '').localeCompare(String(b.title || ''));
      else if (sortKey === 'next_review_date')
        cmp = String(a.next_review_date || a.review_date || '9999').localeCompare(
          String(b.next_review_date || b.review_date || '9999'),
        );
      else if (sortKey === 'status') cmp = String(a.status || '').localeCompare(String(b.status || ''));
      else cmp = String(a.policy_code || '').localeCompare(String(b.policy_code || ''));
      return sortDir === 'asc' ? cmp : -cmp;
    });
  }, [data, search, statusFilter, sortKey, sortDir]);

  if (!data) return <LoadingState label="Loading Policy Management Center..." />;

  const canCreate = user.permissions.includes('policy.create');
  const canEdit = user.permissions.includes('policy.edit');
  const canSubmit = user.permissions.includes('policy.submit');
  const canPublish = user.permissions.includes('policy.publish');
  const canArchive = user.permissions.includes('policy.archive');
  const selectedPolicy = filteredPolicies.find((p) => p.id === selectedId) || filteredPolicies[0] || data.policies[0];

  const handleSavePolicy = async (submitForApproval: boolean) => {
    if (!previewDraft) return;
    setMsg(null);
    try {
      const payload = {
        ...previewDraft,
        effective_date: previewDraft.effective_date || null,
        last_review_date: previewDraft.last_review_date || null,
        next_review_date: previewDraft.next_review_date || null,
        review_date: previewDraft.next_review_date || previewDraft.review_date || null,
        expiry_date: previewDraft.expiry_date || null,
      };
      const created = await apiRequest<Policy>('/api/policies', {
        method: 'POST',
        body: JSON.stringify({data: payload, submit_for_approval: submitForApproval, submission_notes: subNotes}),
      });
      setPreviewDraft(null);
      setForm({
        ...form,
        policy_code: '',
        title: '',
        description: '',
        purpose: '',
        scope: '',
        policy_statements: '',
        responsibilities: '',
        enforcement: '',
        effective_date: '',
        last_review_date: '',
        next_review_date: '',
        expiry_date: '',
      });
      setMsg({type: 'ok', text: `Policy '${created.title}' saved (${created.status}).`});
      setTab('register');
      load();
    } catch (e: any) {
      setMsg({type: 'err', text: e.message});
    }
  };

  const handleEditSave = async (e: FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      const upd = await apiRequest<Policy>(`/api/policies/${editId}`, {
        method: 'PUT',
        body: JSON.stringify({
          data: {
            ...editForm,
            effective_date: editForm.effective_date || null,
            last_review_date: editForm.last_review_date || null,
            next_review_date: editForm.next_review_date || null,
            review_date: editForm.next_review_date || editForm.review_date || null,
            expiry_date: editForm.expiry_date || null,
          },
          change_summary: editSummary,
          submit_for_approval: editSubmit,
          major_version: editMajor,
          preserve_status: !editSubmit,
        }),
      });
      setEditSummary('');
      setMsg({type: 'ok', text: `Updated policy '${upd.title}' (v${upd.version_number} · ${upd.status}).`});
      setTab('register');
      load();
    } catch (err: any) {
      setMsg({type: 'err', text: err.message});
    }
  };

  const runAction = async (url: string, body: any = {}) => {
    setMsg(null);
    try {
      await apiRequest(url, {method: 'POST', body: JSON.stringify(body)});
      setMsg({type: 'ok', text: 'Policy lifecycle status updated.'});
      load();
    } catch (e: any) {
      setMsg({type: 'err', text: e.message});
    }
  };

  const handleDeletePolicy = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    setMsg(null);
    try {
      await apiRequest(`/api/policies/${deleteTarget.id}`, {method: 'DELETE'});
      setMsg({type: 'ok', text: `Policy '${deleteTarget.policy_code}' deleted and recorded in Audit Trail.`});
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
    <div className="space-y-5">
      <WorkspacePageIntro
        title="Policies"
        subtitle="Enterprise policy governance lifecycle, review tracking, and employee acknowledgments"
        actions={
          canCreate ? (
            <button onClick={() => setTab('create')} className={BTN_PRIMARY}>
              <Plus className="h-3.5 w-3.5 text-[#C6AD78]" /> New Policy
            </button>
          ) : undefined
        }
      />

      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      <div className="flex flex-wrap gap-2 border-b border-[#E6E2D8] pb-3">
        {[
          {id: 'register', label: `Policy Register (${data.policies.length})`},
          ...(canCreate ? [{id: 'create', label: 'Create Policy'}] : []),
          ...(canEdit ? [{id: 'edit', label: 'Edit & Version Policy'}] : []),
          {id: 'acks', label: 'Employee Acknowledgments'},
          {id: 'versions', label: 'Version History'},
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

      {tab === 'register' && (
        <div className="space-y-4">
          {data.policies
            .filter((p) => {
              const nr = p.next_review_date || p.review_date;
              return Boolean(p.status !== 'Archived' && p.effective_date && nr && nr < p.effective_date);
            })
            .map((bp) => {
              const nr = bp.next_review_date || bp.review_date;
              return (
                <div
                  key={`pol-date-warn-${bp.id}`}
                  className="flex items-start gap-2.5 rounded-lg border border-[#E4C2C2] bg-[#FDF4F4] px-4 py-3 text-xs text-[#741A1A]"
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#942626]" />
                  <div>
                    <strong className="text-[#0F1D32]">
                      Policy Date Inconsistency Flagged for Administrator Review ({bp.policy_code}):
                    </strong>{' '}
                    {bp.title} has Effective Date <span className="font-mono font-semibold">{bp.effective_date}</span>{' '}
                    later than Next Review Date <span className="font-mono font-semibold">{nr}</span>. Stored database
                    dates are preserved without automatic modification; please review and update manually if required.
                  </div>
                </div>
              );
            })}
          <div className="overflow-hidden rounded-lg border border-[#E6E2D8] bg-white">
            <TableToolbar
              searchValue={search}
              onSearchChange={setSearch}
              searchPlaceholder="Search policy code, title, owner..."
              filters={[
                {
                  label: 'Status',
                  value: statusFilter,
                  options: ['All', 'Published', 'Approved', 'Under Review', 'Draft', 'Archived'],
                  onChange: setStatusFilter,
                },
              ]}
              sortOptions={[
                {value: 'policy_code', label: 'Policy Code'},
                {value: 'title', label: 'Title'},
                {value: 'next_review_date', label: 'Next Review'},
                {value: 'status', label: 'Status'},
              ]}
              sortKey={sortKey}
              onSortKeyChange={setSortKey}
              sortDir={sortDir}
              onSortDirToggle={() => setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))}
              totalCount={data.policies.length}
              filteredCount={filteredPolicies.length}
            />
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase tracking-wider text-[#5F6876]">
                  <tr>
                    <th className="px-3.5 py-2.5">Code</th>
                    <th className="px-3.5 py-2.5">Title</th>
                    <th className="px-3.5 py-2.5">Ver</th>
                    <th className="px-3.5 py-2.5">Status</th>
                    <th className="px-3.5 py-2.5">Effective</th>
                    <th className="px-3.5 py-2.5">Next Review</th>
                    <th className="px-3.5 py-2.5">Owner</th>
                    <th className="px-3.5 py-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFECE4]">
                  {filteredPolicies.map((p) => {
                    const nextRev = p.next_review_date || p.review_date;
                    const dateMismatch = Boolean(p.effective_date && nextRev && nextRev < p.effective_date);
                    return (
                      <tr
                        key={p.id}
                        onClick={() => setSelectedId(p.id)}
                        className={`cursor-pointer ${selectedId === p.id ? 'bg-[#FAF8F4]' : 'hover:bg-[#FAF8F4]/70'}`}
                      >
                        <td className="px-3.5 py-2.5 font-mono font-semibold text-[#8A6D33]">
                          {p.policy_code || `POL-${p.id}`}
                        </td>
                        <td className="px-3.5 py-2.5 font-medium text-[#0F1D32]">
                          <div>{p.title}</div>
                          {dateMismatch && (
                            <div className="mt-0.5 inline-flex items-center gap-1 rounded border border-[#E4C2C2] bg-[#FDF4F4] px-1.5 py-0.5 text-[10px] font-medium text-[#942626]">
                              <AlertTriangle className="h-3 w-3" />
                              Review flagged: Next Review ({nextRev}) precedes Effective ({p.effective_date})
                            </div>
                          )}
                        </td>
                        <td className="px-3.5 py-2.5 font-mono tabular-nums">v{p.version_number}</td>
                        <td className="px-3.5 py-2.5">
                          <StatusDot status={p.status} />
                        </td>
                        <td className="px-3.5 py-2.5 font-mono text-[11px] text-[#5F6876] tabular-nums">
                          {p.effective_date || '—'}
                        </td>
                        <td
                          className={`px-3.5 py-2.5 font-mono text-[11px] tabular-nums ${
                            dateMismatch ? 'font-semibold text-[#942626]' : 'text-[#5F6876]'
                          }`}
                        >
                          {nextRev || '—'}
                        </td>
                        <td className="px-3.5 py-2.5 text-[#5F6876]">{p.policy_owner}</td>
                        <td
                          className="px-3.5 py-2.5 text-right whitespace-nowrap space-x-1.5"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <button onClick={() => setDetailPol(p)} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                            <Eye className="h-3 w-3" /> View
                          </button>
                          {canEdit && p.status !== 'Archived' && (
                            <button
                              onClick={() => {
                                setEditId(p.id);
                                setEditForm(p);
                                setTab('edit');
                              }}
                              className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}
                            >
                              <Pencil className="h-3 w-3" /> Edit
                            </button>
                          )}
                          {p.status === 'Draft' && canSubmit && (
                            <button
                              onClick={() => runAction(`/api/policies/${p.id}/submit`, {notes: 'Submitted for review'})}
                              className={`${BTN_CHAMPAGNE} px-2 py-1 text-[11px]`}
                            >
                              Submit
                            </button>
                          )}
                          {p.status === 'Approved' && canPublish && (
                            <button
                              onClick={() => runAction(`/api/policies/${p.id}/publish`)}
                              className={`${BTN_PRIMARY} px-2 py-1 text-[11px]`}
                            >
                              Publish
                            </button>
                          )}
                          {p.status !== 'Archived' && canArchive && (
                            <button
                              onClick={() => runAction(`/api/policies/${p.id}/archive`, {reason: 'Archived via Policy Center'})}
                              className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}
                            >
                              Archive
                            </button>
                          )}
                          {canArchive && (
                            <button
                              onClick={() => setDeleteTarget(p)}
                              className={`${BTN_DANGER} px-2 py-1 text-[11px]`}
                            >
                              <Trash2 className="h-3 w-3" /> Delete
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
          {selectedPolicy && <PolicyDocumentCard policy={selectedPolicy} />}
        </div>
      )}

      {tab === 'create' && canCreate && (
        <div className="rounded-lg border border-[#E6E2D8] bg-white p-5">
          {!previewDraft ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setPreviewDraft({...form, mandatory_acknowledgment: form.mandatory_acknowledgment ? 1 : 0, status: 'Draft'});
              }}
              className="space-y-4"
            >
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label className={LABEL_CLS}>Policy ID (optional)</label>
                  <input value={form.policy_code} onChange={(e) => setForm({...form, policy_code: e.target.value})} className={`mt-1 ${INPUT_CLS}`} placeholder="POL-005" />
                </div>
                <div>
                  <label className={LABEL_CLS}>Policy Title*</label>
                  <input required value={form.title} onChange={(e) => setForm({...form, title: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
                <div>
                  <label className={LABEL_CLS}>Version</label>
                  <input value={form.version_number} onChange={(e) => setForm({...form, version_number: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className={LABEL_CLS}>Description*</label>
                  <textarea required rows={2} value={form.description} onChange={(e) => setForm({...form, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
                <div>
                  <label className={LABEL_CLS}>Purpose*</label>
                  <textarea required rows={2} value={form.purpose} onChange={(e) => setForm({...form, purpose: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className={LABEL_CLS}>Scope*</label>
                  <textarea required rows={2} value={form.scope} onChange={(e) => setForm({...form, scope: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
                <div>
                  <label className={LABEL_CLS}>Policy Statements*</label>
                  <textarea required rows={2} value={form.policy_statements} onChange={(e) => setForm({...form, policy_statements: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className={LABEL_CLS}>Responsibilities*</label>
                  <textarea required rows={2} value={form.responsibilities} onChange={(e) => setForm({...form, responsibilities: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
                <div>
                  <label className={LABEL_CLS}>Enforcement*</label>
                  <textarea required rows={2} value={form.enforcement} onChange={(e) => setForm({...form, enforcement: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div>
                  <label className={LABEL_CLS}>Effective Date</label>
                  <input type="date" value={form.effective_date} onChange={(e) => setForm({...form, effective_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
                <div>
                  <label className={LABEL_CLS}>Last Review Date</label>
                  <input type="date" value={form.last_review_date} onChange={(e) => setForm({...form, last_review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
                <div>
                  <label className={LABEL_CLS}>Next Review Date</label>
                  <input type="date" value={form.next_review_date} onChange={(e) => setForm({...form, next_review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
                <div>
                  <label className={LABEL_CLS}>Expiry Date</label>
                  <input type="date" value={form.expiry_date} onChange={(e) => setForm({...form, expiry_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className={LABEL_CLS}>Department</label>
                  <SearchableSelect
                    className="mt-1"
                    options={deptOptions}
                    value={form.responsible_department}
                    onChange={(val) => setForm({...form, responsible_department: val})}
                    searchPlaceholder="Search departments..."
                  />
                </div>
                <div>
                  <label className={LABEL_CLS}>Policy Owner</label>
                  <SearchableSelect
                    className="mt-1"
                    options={ownerOptions}
                    value={form.policy_owner}
                    onChange={(val) => setForm({...form, policy_owner: val})}
                    searchPlaceholder="Search owners..."
                  />
                </div>
              </div>
              <label className="flex items-center gap-2 text-xs font-medium text-[#1C2026]">
                <input type="checkbox" checked={form.mandatory_acknowledgment} onChange={(e) => setForm({...form, mandatory_acknowledgment: e.target.checked})} />
                Require Mandatory Employee Acknowledgment
              </label>
              <div className="flex gap-2">
                <button type="submit" className={BTN_PRIMARY}>Preview Policy Before Saving</button>
                <button type="button" onClick={() => setTab('register')} className={BTN_SECONDARY}>Cancel</button>
              </div>
            </form>
          ) : (
            <div className="space-y-4">
              <div className="rounded-md border border-[#E6D9BD] bg-[#FCF9F1] px-3.5 py-2 text-xs text-[#6D5422]">
                Formatted Policy Preview — review before saving. New policies enter Draft or Under Review before publication.
              </div>
              <PolicyDocumentCard policy={previewDraft} />
              <div>
                <label className={LABEL_CLS}>Submission Notes (if submitting for approval)</label>
                <input value={subNotes} onChange={(e) => setSubNotes(e.target.value)} className={`mt-1 ${INPUT_CLS}`} />
              </div>
              <div className="flex flex-wrap gap-2">
                <button onClick={() => setPreviewDraft(null)} className={BTN_SECONDARY}>&larr; Back to Edit</button>
                <button onClick={() => handleSavePolicy(false)} className={BTN_CHAMPAGNE}>Save as Draft</button>
                <button onClick={() => handleSavePolicy(true)} className={BTN_PRIMARY}>Submit for Approval</button>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'edit' && canEdit && (
        <form onSubmit={handleEditSave} className="space-y-4 rounded-lg border border-[#E6E2D8] bg-white p-5">
          <div>
            <label className={LABEL_CLS}>Select Policy to Edit</label>
            <SearchableSelect
              className="mt-1"
              options={editablePolicyOptions}
              value={String(editId)}
              onChange={(val) => {
                const id = Number(val);
                setEditId(id);
                setEditForm(data.policies.find((p) => p.id === id) || {});
              }}
              searchPlaceholder="Search policies..."
            />
          </div>
          {editForm.status === 'Published' && (
            <div className="rounded-md border border-[#E6D9BD] bg-[#FCF9F1] px-3.5 py-2 text-xs text-[#6D5422]">
              Editing a Published policy records an immutable snapshot in Version History. Leave "Submit Revision for Approval" unchecked to preserve Published status on direct metadata/date updates, or check it to trigger a formal approval cycle.
            </div>
          )}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className={LABEL_CLS}>Title</label>
              <input value={editForm.title || ''} onChange={(e) => setEditForm({...editForm, title: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
            </div>
            <div>
              <label className={LABEL_CLS}>Department</label>
              <SearchableSelect
                className="mt-1"
                options={deptOptions}
                value={editForm.responsible_department || ''}
                onChange={(val) => setEditForm({...editForm, responsible_department: val})}
                searchPlaceholder="Search departments..."
              />
            </div>
            <div>
              <label className={LABEL_CLS}>Policy Owner</label>
              <SearchableSelect
                className="mt-1"
                options={ownerOptions}
                value={editForm.policy_owner || ''}
                onChange={(val) => setEditForm({...editForm, policy_owner: val})}
                searchPlaceholder="Search owners..."
              />
            </div>
          </div>
          <div>
            <label className={LABEL_CLS}>Change Summary (Required)*</label>
            <input required value={editSummary} onChange={(e) => setEditSummary(e.target.value)} className={`mt-1 ${INPUT_CLS}`} placeholder="Describe revision reason" />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className={LABEL_CLS}>Description</label>
              <textarea rows={2} value={editForm.description || ''} onChange={(e) => setEditForm({...editForm, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
            </div>
            <div>
              <label className={LABEL_CLS}>Policy Statements</label>
              <textarea rows={2} value={editForm.policy_statements || ''} onChange={(e) => setEditForm({...editForm, policy_statements: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div>
              <label className={LABEL_CLS}>Effective Date</label>
              <input type="date" value={editForm.effective_date || ''} onChange={(e) => setEditForm({...editForm, effective_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
            </div>
            <div>
              <label className={LABEL_CLS}>Last Review Date</label>
              <input type="date" value={editForm.last_review_date || ''} onChange={(e) => setEditForm({...editForm, last_review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
            </div>
            <div>
              <label className={LABEL_CLS}>Next Review Date</label>
              <input type="date" value={editForm.next_review_date || editForm.review_date || ''} onChange={(e) => setEditForm({...editForm, next_review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
            </div>
            <div>
              <label className={LABEL_CLS}>Expiry Date</label>
              <input type="date" value={editForm.expiry_date || ''} onChange={(e) => setEditForm({...editForm, expiry_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} />
            </div>
          </div>
          <div className="flex flex-wrap gap-4 text-xs font-medium text-[#1C2026]">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={Boolean(editForm.mandatory_acknowledgment)} onChange={(e) => setEditForm({...editForm, mandatory_acknowledgment: e.target.checked})} />
              Mandatory Acknowledgment
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={editMajor} onChange={(e) => setEditMajor(e.target.checked)} />
              Major Version Bump (requires employee re-acknowledgment)
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={editSubmit} onChange={(e) => setEditSubmit(e.target.checked)} />
              Submit Revision for Approval
            </label>
          </div>
          <div className="flex gap-2">
            <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            <button type="button" onClick={() => setTab('register')} className={BTN_SECONDARY}>Cancel</button>
          </div>
        </form>
      )}

      {tab === 'acks' && (
        <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase tracking-wider text-[#5F6876]">
              <tr>
                <th className="px-3.5 py-2.5">Username</th>
                <th className="px-3.5 py-2.5">Full Name</th>
                <th className="px-3.5 py-2.5">Policy</th>
                <th className="px-3.5 py-2.5">Version</th>
                <th className="px-3.5 py-2.5">Status</th>
                <th className="px-3.5 py-2.5">Context</th>
                <th className="px-3.5 py-2.5">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE4]">
              {data.acknowledgments.length === 0 ? (
                <tr><td colSpan={7} className="px-3.5 py-4 text-[#5F6876]">No employee acknowledgments recorded yet.</td></tr>
              ) : (
                data.acknowledgments.map((a, i) => (
                  <tr key={i}>
                    <td className="px-3.5 py-2 font-mono">{a.username}</td>
                    <td className="px-3.5 py-2">{a.full_name}</td>
                    <td className="px-3.5 py-2 font-medium text-[#0F1D32]">{a.policy_title}</td>
                    <td className="px-3.5 py-2 font-mono">v{a.policy_version}</td>
                    <td className="px-3.5 py-2"><StatusDot status={a.acknowledgment_status} /></td>
                    <td className="px-3.5 py-2 text-[#5F6876]">{a.acknowledgment_context}</td>
                    <td className="px-3.5 py-2 font-mono text-[11px] text-[#5F6876] tabular-nums">{a.acknowledged_at}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'versions' && (
        <div className="space-y-4">
          <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase tracking-wider text-[#5F6876]">
                <tr>
                  <th className="px-3.5 py-2.5">Policy</th>
                  <th className="px-3.5 py-2.5">Version</th>
                  <th className="px-3.5 py-2.5">Status</th>
                  <th className="px-3.5 py-2.5">Change Summary</th>
                  <th className="px-3.5 py-2.5">By</th>
                  <th className="px-3.5 py-2.5">Timestamp</th>
                  <th className="px-3.5 py-2.5 text-right">Snapshot</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFECE4]">
                {data.versions.map((v) => (
                  <tr key={v.id}>
                    <td className="px-3.5 py-2 font-medium text-[#0F1D32]">{v.policy_code} — {v.title}</td>
                    <td className="px-3.5 py-2 font-mono">v{v.version_number}</td>
                    <td className="px-3.5 py-2"><StatusDot status={v.approval_status} /></td>
                    <td className="px-3.5 py-2 text-[#5F6876]">{v.change_summary}</td>
                    <td className="px-3.5 py-2 font-mono text-[11px]">{v.changed_by_username || 'Migration'}</td>
                    <td className="px-3.5 py-2 font-mono text-[11px] text-[#5F6876] tabular-nums">{v.changed_at}</td>
                    <td className="px-3.5 py-2 text-right">
                      <button onClick={() => setSnapJson(JSON.parse(v.snapshot_json))} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {snapJson && <PolicyDocumentCard policy={snapJson} />}
        </div>
      )}

      <DetailModal
        open={Boolean(detailPol)}
        title={detailPol ? `${detailPol.policy_code} — ${detailPol.title}` : ''}
        subtitle={detailPol ? `Version ${detailPol.version_number} · ${detailPol.status}` : ''}
        onClose={() => setDetailPol(null)}
      >
        {detailPol && <PolicyDocumentCard policy={detailPol} />}
      </DetailModal>

      <ConfirmDeleteModal
        open={Boolean(deleteTarget)}
        title="Delete Governance Policy"
        itemLabel={deleteTarget ? `${deleteTarget.policy_code} — ${deleteTarget.title}` : ''}
        busy={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={handleDeletePolicy}
      />
    </div>
  );
}

// ===================================================================
// CONTROL MANAGEMENT CENTER
// ===================================================================
export function ControlManagementView({user}: {user: User}) {
  const [data, setData] = useState<any>(null);
  const [tab, setTab] = useState<'register' | 'create' | 'edit' | 'versions'>('register');
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);
  const [detailCtrl, setDetailCtrl] = useState<Control | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Control | null>(null);
  const [deleting, setDeleting] = useState(false);

  // Register filters/search/sort
  const [search, setSearch] = useState('');
  const [nistFilter, setNistFilter] = useState('All');
  const [testFilter, setTestFilter] = useState('All');
  const [sortKey, setSortKey] = useState('control_code');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');

  const [preview, setPreview] = useState<Partial<Control> | null>(null);
  const [form, setForm] = useState({
    control_code: '',
    title: '',
    description: '',
    control_objective: '',
    nist_function: 'Protect',
    cis_mapping: '',
    policy_id: 0,
    asset_ids: [] as string[],
    risk_addressed: '',
    implementation_steps: '',
    required_evidence: '',
    responsible_department: 'IT Security',
    control_owner: 'IT Security',
    implementation_date: '',
    last_tested_date: '',
    next_testing_date: '',
    review_due_date: '',
  });
  const [linkAssetId, setLinkAssetId] = useState<string>('');
  const [linkControlId, setLinkControlId] = useState<string>('');
  const [editId, setEditId] = useState<number>(0);
  const [editForm, setEditForm] = useState<any>({});
  const [editSummary, setEditSummary] = useState('');
  const [editSubmit, setEditSubmit] = useState(false);

  const load = () => {
    apiRequest('/api/controls')
      .then((d) => {
        setData(d);
        if (d.policies?.length && !form.policy_id) setForm((f) => ({...f, policy_id: d.policies[0].id}));
        if (d.assets?.length && !linkAssetId) setLinkAssetId(String(d.assets[0].id));
        if (d.controls?.length && !linkControlId) setLinkControlId(String(d.controls[0].id));
        if (d.controls?.length && !editId) {
          const first = d.controls[0];
          setEditId(first.id);
          setEditForm(first);
        }
      })
      .catch((e) => setMsg({type: 'err', text: e.message}));
  };

  useEffect(() => {
    load();
  }, []);

  const policyOptions = useMemo<SelectOption[]>(
    () =>
      (data?.policies || []).map((p: Policy) => ({
        value: String(p.id),
        label: `${p.policy_code} — ${p.title}`,
        meta: p.status,
      })),
    [data],
  );

  const assetOptions = useMemo<SelectOption[]>(
    () =>
      (data?.assets || []).map((a: any) => ({
        value: String(a.id),
        label: a.name,
        meta: [a.department, a.criticality].filter(Boolean).join(' · '),
      })),
    [data],
  );

  const controlSelectOptions = useMemo<SelectOption[]>(
    () =>
      (data?.controls || []).map((c: Control) => ({
        value: String(c.id),
        label: `${c.control_code} — ${c.title}`,
        meta: `${c.nist_function} · ${c.status}`,
      })),
    [data],
  );

  const deptOptions = useMemo<SelectOption[]>(() => {
    const names = new Set<string>(data?.departments || []);
    for (const c of data?.controls || []) {
      if (c.responsible_department) names.add(c.responsible_department);
    }
    return Array.from(names).map((n) => ({value: n, label: n}));
  }, [data]);

  const ownerOptions = useMemo<SelectOption[]>(() => {
    const base = (data?.owners || []).map((o: any) => ({value: o.name, label: o.name, meta: o.meta}));
    const seen = new Set(base.map((b: SelectOption) => b.value));
    for (const c of data?.controls || []) {
      if (c.control_owner && !seen.has(c.control_owner)) {
        seen.add(c.control_owner);
        base.push({value: c.control_owner, label: c.control_owner, meta: 'Recorded Owner'});
      }
    }
    return base;
  }, [data]);

  const filteredControls = useMemo(() => {
    if (!data) return [];
    const q = search.trim().toLowerCase();
    const list = (data.controls as Control[]).filter((c) => {
      if (nistFilter !== 'All' && c.nist_function !== nistFilter) return false;
      const latest = c.latest_assessment_result || 'Untested';
      if (testFilter === 'Tested' && latest === 'Untested') return false;
      if (testFilter === 'Untested' && latest !== 'Untested') return false;
      if (testFilter === 'PASS' && latest !== 'PASS') return false;
      if (testFilter === 'FAIL' && latest !== 'FAIL') return false;
      if (q) {
        const hay = `${c.control_code} ${c.title} ${c.nist_function} ${c.cis_mapping || ''} ${c.control_owner || ''} ${c.policy_code || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      let cmp = 0;
      if (sortKey === 'title') cmp = String(a.title || '').localeCompare(String(b.title || ''));
      else if (sortKey === 'nist_function') cmp = String(a.nist_function || '').localeCompare(String(b.nist_function || ''));
      else if (sortKey === 'next_testing_date')
        cmp = String(a.next_testing_date || '9999').localeCompare(String(b.next_testing_date || '9999'));
      else cmp = String(a.control_code || '').localeCompare(String(b.control_code || ''));
      return sortDir === 'asc' ? cmp : -cmp;
    });
  }, [data, search, nistFilter, testFilter, sortKey, sortDir]);

  if (!data) return <LoadingState label="Loading Security Controls..." />;

  const canCreate = user.permissions.includes('control.create');
  const canEdit = user.permissions.includes('control.edit');
  const canSubmit = user.permissions.includes('control.submit');
  const canPublish = user.permissions.includes('control.publish');
  const canArchive = user.permissions.includes('control.archive');
  const canLink = user.permissions.includes('asset.manage');

  const saveControl = async (submit: boolean) => {
    if (!preview) return;
    setMsg(null);
    try {
      const payload = {
        ...preview,
        asset_ids: form.asset_ids.map(Number),
        implementation_date: preview.implementation_date || null,
        last_tested_date: preview.last_tested_date || null,
        next_testing_date: preview.next_testing_date || null,
        review_due_date: preview.review_due_date || null,
      };
      const c = await apiRequest<Control>('/api/controls', {
        method: 'POST',
        body: JSON.stringify({data: payload, submit_for_approval: submit}),
      });
      setPreview(null);
      setForm({...form, control_code: '', title: '', description: '', asset_ids: []});
      setMsg({type: 'ok', text: `Control '${c.control_code}' saved (${c.status}).`});
      setTab('register');
      load();
    } catch (e: any) {
      setMsg({type: 'err', text: e.message});
    }
  };

  const handleLink = async (e: FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await apiRequest('/api/control-assets', {
        method: 'POST',
        body: JSON.stringify({control_id: Number(linkControlId), asset_id: Number(linkAssetId)}),
      });
      setMsg({type: 'ok', text: 'Asset mapped to security control.'});
      load();
    } catch (err: any) {
      setMsg({type: 'err', text: err.message});
    }
  };

  const handleUnlink = async (controlId: number, assetId: number, label: string) => {
    setMsg(null);
    try {
      await apiRequest(`/api/control-assets?control_id=${controlId}&asset_id=${assetId}`, {method: 'DELETE'});
      setMsg({type: 'ok', text: `Unlinked ${label}.`});
      load();
    } catch (err: any) {
      setMsg({type: 'err', text: err.message});
    }
  };

  const handleEditControl = async (e: FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      const upd = await apiRequest<Control>(`/api/controls/${editId}`, {
        method: 'PUT',
        body: JSON.stringify({
          data: {
            ...editForm,
            implementation_date: editForm.implementation_date || null,
            last_tested_date: editForm.last_tested_date || null,
            next_testing_date: editForm.next_testing_date || null,
            review_due_date: editForm.review_due_date || null,
          },
          change_summary: editSummary,
          submit_for_approval: editSubmit,
          preserve_status: !editSubmit,
        }),
      });
      setEditSummary('');
      setMsg({type: 'ok', text: `Control '${upd.control_code}' updated (v${upd.version_number} · ${upd.status}).`});
      setTab('register');
      load();
    } catch (err: any) {
      setMsg({type: 'err', text: err.message});
    }
  };

  const handleDeleteControl = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    setMsg(null);
    try {
      await apiRequest(`/api/controls/${deleteTarget.id}`, {method: 'DELETE'});
      setMsg({type: 'ok', text: `Control '${deleteTarget.control_code}' deleted and recorded in Audit Trail.`});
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
    <div className="space-y-5">
      <WorkspacePageIntro
        title="Security Controls"
        subtitle="NIST CSF 2.0 & CIS mapping, asset linkages, and governance vs. testing status"
        actions={
          canCreate ? (
            <button onClick={() => setTab('create')} className={BTN_PRIMARY}>
              <Plus className="h-3.5 w-3.5 text-[#C6AD78]" /> New Control
            </button>
          ) : undefined
        }
      />

      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      <div className="flex flex-wrap gap-2 border-b border-[#E6E2D8] pb-3">
        {[
          {id: 'register', label: `Control Register (${data.controls.length})`},
          ...(canCreate ? [{id: 'create', label: 'Create Control'}] : []),
          ...(canEdit ? [{id: 'edit', label: 'Edit & Version Control'}] : []),
          {id: 'versions', label: 'Version History'},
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

      {tab === 'register' && (
        <div className="space-y-5">
          <div className="rounded-lg border border-[#E6D9BD] bg-[#FCF9F1] px-4 py-3 text-xs text-[#6D5422]">
            <strong className="text-[#0F1D32]">Governance Status vs. Technical Verification:</strong>{' '}
            <span className="font-medium">Published</span>, <span className="font-medium">Approved</span>, and{' '}
            <span className="font-medium">Under Review</span> indicate governance document lifecycle approval only —
            never proof that a control passed technical testing. Review both <strong>Latest Test</strong> and{' '}
            <strong>Open Exceptions</strong> alongside Governance Status.
          </div>
          <div className="overflow-hidden rounded-lg border border-[#E6E2D8] bg-white">
            <TableToolbar
              searchValue={search}
              onSearchChange={setSearch}
              searchPlaceholder="Search control code, title, CIS, owner..."
              filters={[
                {label: 'NIST', value: nistFilter, options: ['All', ...NIST_FUNCTIONS], onChange: setNistFilter},
                {label: 'Testing', value: testFilter, options: ['All', 'Tested', 'Untested', 'PASS', 'FAIL'], onChange: setTestFilter},
              ]}
              sortOptions={[
                {value: 'control_code', label: 'Control Code'},
                {value: 'title', label: 'Title'},
                {value: 'nist_function', label: 'NIST Function'},
                {value: 'next_testing_date', label: 'Next Testing'},
              ]}
              sortKey={sortKey}
              onSortKeyChange={setSortKey}
              sortDir={sortDir}
              onSortDirToggle={() => setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))}
              totalCount={data.controls.length}
              filteredCount={filteredControls.length}
            />
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase tracking-wider text-[#5F6876]">
                  <tr>
                    <th className="px-3.5 py-2.5">Code</th>
                    <th className="px-3.5 py-2.5">Title &amp; Policy</th>
                    <th className="px-3.5 py-2.5">NIST CSF 2.0</th>
                    <th className="px-3.5 py-2.5">Gov Status</th>
                    <th className="px-3.5 py-2.5">Latest Test &amp; Exceptions</th>
                    <th className="px-3.5 py-2.5">Assessment Date</th>
                    <th className="px-3.5 py-2.5">Linked Evidence</th>
                    <th className="px-3.5 py-2.5">Next Test</th>
                    <th className="px-3.5 py-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFECE4]">
                  {filteredControls.map((c: Control) => (
                    <tr key={c.id} className="hover:bg-[#FAF8F4]/70">
                      <td className="px-3.5 py-2.5 font-mono font-semibold text-[#8A6D33]">{c.control_code}</td>
                      <td className="px-3.5 py-2.5">
                        <div className="font-medium text-[#0F1D32]">{c.title}</div>
                        <div className="text-[11px] text-[#5F6876]">
                          {c.policy_code ? `${c.policy_code} · ` : ''}{c.cis_mapping || '—'}
                        </div>
                      </td>
                      <td className="px-3.5 py-2.5">{c.nist_function}</td>
                      <td className="px-3.5 py-2.5">
                        <StatusDot status={c.status} />
                      </td>
                      <td className="px-3.5 py-2.5">
                        <StatusDot status={c.latest_assessment_result || 'Untested'} />
                        {c.open_exceptions && (
                          <div className="mt-1 inline-flex items-center gap-1 rounded border border-[#E4C2C2] bg-[#FDF4F4] px-1.5 py-0.5 text-[10px] font-medium text-[#942626]">
                            <AlertTriangle className="h-3 w-3 shrink-0" />
                            {c.open_exceptions}
                          </div>
                        )}
                      </td>
                      <td className="px-3.5 py-2.5 font-mono text-[11px] text-[#5F6876] tabular-nums">
                        {c.latest_assessment_date || c.last_tested_date || '—'}
                      </td>
                      <td className="px-3.5 py-2.5 font-mono text-[11px] text-[#1F4B99]">
                        {c.linked_evidence || c.latest_evidence || 'None'}
                      </td>
                      <td className="px-3.5 py-2.5 font-mono text-[11px] text-[#5F6876] tabular-nums">
                        {c.next_testing_date || '—'}
                      </td>
                      <td className="px-3.5 py-2.5 text-right whitespace-nowrap space-x-1.5">
                        <button onClick={() => setDetailCtrl(c)} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                          <Eye className="h-3 w-3" /> View
                        </button>
                        {canEdit && c.status !== 'Archived' && (
                          <button
                            onClick={() => {
                              setEditId(c.id);
                              setEditForm(c);
                              setTab('edit');
                            }}
                            className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}
                          >
                            <Pencil className="h-3 w-3" /> Edit
                          </button>
                        )}
                        {c.status === 'Draft' && canSubmit && (
                          <button
                            onClick={async () => {
                              await apiRequest(`/api/controls/${c.id}/submit`, {method: 'POST', body: '{}'});
                              load();
                            }}
                            className={`${BTN_CHAMPAGNE} px-2 py-1 text-[11px]`}
                          >
                            Submit
                          </button>
                        )}
                        {c.status === 'Approved' && canPublish && (
                          <button
                            onClick={async () => {
                              await apiRequest(`/api/controls/${c.id}/publish`, {method: 'POST'});
                              load();
                            }}
                            className={`${BTN_PRIMARY} px-2 py-1 text-[11px]`}
                          >
                            Publish
                          </button>
                        )}
                        {canArchive && (
                          <button
                            onClick={() => setDeleteTarget(c)}
                            className={`${BTN_DANGER} px-2 py-1 text-[11px]`}
                          >
                            <Trash2 className="h-3 w-3" /> Delete
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {canLink && (
            <form onSubmit={handleLink} className="flex flex-wrap items-end gap-3 rounded-lg border border-[#E6E2D8] bg-white p-4">
              <div className="min-w-[220px] flex-1">
                <label className={LABEL_CLS}>Asset</label>
                <SearchableSelect
                  className="mt-1"
                  options={assetOptions}
                  value={linkAssetId}
                  onChange={setLinkAssetId}
                  searchPlaceholder="Search assets..."
                />
              </div>
              <div className="min-w-[260px] flex-1">
                <label className={LABEL_CLS}>Security Control</label>
                <SearchableSelect
                  className="mt-1"
                  options={controlSelectOptions}
                  value={linkControlId}
                  onChange={setLinkControlId}
                  searchPlaceholder="Search controls..."
                />
              </div>
              <button type="submit" className={BTN_PRIMARY}>
                <Link2 className="h-3.5 w-3.5 text-[#C6AD78]" /> Link Asset to Control
              </button>
            </form>
          )}

          <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
            <div className="border-b border-[#E6E2D8] bg-[#FAF8F4] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0F1D32]">
              Asset-Control Relationship Register ({data.links.length})
            </div>
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E6E2D8] text-[11px] uppercase text-[#5F6876]">
                <tr>
                  <th className="px-3.5 py-2">Asset</th>
                  <th className="px-3.5 py-2">Control</th>
                  <th className="px-3.5 py-2">NIST</th>
                  <th className="px-3.5 py-2">Policy</th>
                  <th className="px-3.5 py-2">Linked Date</th>
                  {canLink && <th className="px-3.5 py-2 text-right">Action</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFECE4]">
                {data.links.map((l: any, i: number) => (
                  <tr key={`${l.control_id}-${l.asset_id}-${i}`}>
                    <td className="px-3.5 py-2 font-medium text-[#0F1D32]">{l.asset}</td>
                    <td className="px-3.5 py-2">{l.control_code} — {l.control}</td>
                    <td className="px-3.5 py-2">{l.nist_function}</td>
                    <td className="px-3.5 py-2 text-[#5F6876]">{l.policy || '—'}</td>
                    <td className="px-3.5 py-2 font-mono text-[11px] text-[#5F6876] tabular-nums">{l.linked_date}</td>
                    {canLink && (
                      <td className="px-3.5 py-2 text-right">
                        <button
                          onClick={() => handleUnlink(l.control_id, l.asset_id, `${l.asset} ↔ ${l.control_code}`)}
                          className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}
                        >
                          <Unlink className="h-3 w-3" /> Unlink
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'create' && canCreate && (
        <div className="rounded-lg border border-[#E6E2D8] bg-white p-5">
          {!preview ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setPreview({...form, version_number: '1.0', status: 'Draft'});
              }}
              className="space-y-4"
            >
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div><label className={LABEL_CLS}>Control ID*</label><input required value={form.control_code} onChange={(e) => setForm({...form, control_code: e.target.value})} className={`mt-1 ${INPUT_CLS}`} placeholder="IA-AC-05" /></div>
                <div><label className={LABEL_CLS}>Control Title*</label><input required value={form.title} onChange={(e) => setForm({...form, title: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
                <div><label className={LABEL_CLS}>NIST CSF Function*</label><select value={form.nist_function} onChange={(e) => setForm({...form, nist_function: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>{NIST_FUNCTIONS.map((f) => <option key={f} value={f}>{f}</option>)}</select></div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div><label className={LABEL_CLS}>CIS Mapping</label><input value={form.cis_mapping} onChange={(e) => setForm({...form, cis_mapping: e.target.value})} className={`mt-1 ${INPUT_CLS}`} placeholder="CIS 5.2" /></div>
                <div>
                  <label className={LABEL_CLS}>Related Policy*</label>
                  <SearchableSelect
                    className="mt-1"
                    options={policyOptions}
                    value={String(form.policy_id)}
                    onChange={(val) => setForm({...form, policy_id: Number(val)})}
                    searchPlaceholder="Search policies..."
                  />
                </div>
                <div>
                  <label className={LABEL_CLS}>Linked Assets (Multi-Select)</label>
                  <SearchableMultiSelect
                    className="mt-1"
                    options={assetOptions}
                    values={form.asset_ids}
                    onChange={(vals) => setForm({...form, asset_ids: vals})}
                    placeholder="Select covered assets..."
                    searchPlaceholder="Search assets..."
                  />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className={LABEL_CLS}>Responsible Department</label>
                  <SearchableSelect
                    className="mt-1"
                    options={deptOptions}
                    value={form.responsible_department}
                    onChange={(val) => setForm({...form, responsible_department: val})}
                    searchPlaceholder="Search departments..."
                  />
                </div>
                <div>
                  <label className={LABEL_CLS}>Control Owner</label>
                  <SearchableSelect
                    className="mt-1"
                    options={ownerOptions}
                    value={form.control_owner}
                    onChange={(val) => setForm({...form, control_owner: val})}
                    searchPlaceholder="Search owners..."
                  />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div><label className={LABEL_CLS}>Description*</label><textarea required rows={2} value={form.description} onChange={(e) => setForm({...form, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
                <div><label className={LABEL_CLS}>Control Objective</label><textarea rows={2} value={form.control_objective} onChange={(e) => setForm({...form, control_objective: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div><label className={LABEL_CLS}>Risk Addressed</label><textarea rows={2} value={form.risk_addressed} onChange={(e) => setForm({...form, risk_addressed: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
                <div><label className={LABEL_CLS}>Implementation Steps</label><textarea rows={2} value={form.implementation_steps} onChange={(e) => setForm({...form, implementation_steps: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              </div>
              <div><label className={LABEL_CLS}>Required Evidence</label><input value={form.required_evidence} onChange={(e) => setForm({...form, required_evidence: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div><label className={LABEL_CLS}>Implementation Date</label><input type="date" value={form.implementation_date} onChange={(e) => setForm({...form, implementation_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
                <div><label className={LABEL_CLS}>Last Tested Date</label><input type="date" value={form.last_tested_date} onChange={(e) => setForm({...form, last_tested_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
                <div><label className={LABEL_CLS}>Next Testing Date</label><input type="date" value={form.next_testing_date} onChange={(e) => setForm({...form, next_testing_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
                <div><label className={LABEL_CLS}>Review Due Date</label><input type="date" value={form.review_due_date} onChange={(e) => setForm({...form, review_due_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              </div>
              <div className="flex gap-2">
                <button type="submit" className={BTN_PRIMARY}>Preview Control Before Saving</button>
                <button type="button" onClick={() => setTab('register')} className={BTN_SECONDARY}>Cancel</button>
              </div>
            </form>
          ) : (
            <div className="space-y-4">
              <ControlDocumentCard control={preview} />
              {form.asset_ids.length > 0 && (
                <div className="rounded-md border border-[#E6D9BD] bg-[#FCF9F1] px-3.5 py-2 text-xs text-[#6D5422]">
                  Linked Assets ({form.asset_ids.length}): {assetOptions.filter((a) => form.asset_ids.includes(a.value)).map((a) => a.label).join(', ')}
                </div>
              )}
              <div className="flex gap-2">
                <button onClick={() => setPreview(null)} className={BTN_SECONDARY}>&larr; Back to Edit</button>
                <button onClick={() => saveControl(false)} className={BTN_CHAMPAGNE}>Save as Draft</button>
                <button onClick={() => saveControl(true)} className={BTN_PRIMARY}>Submit for Approval</button>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'edit' && canEdit && (
        <form onSubmit={handleEditControl} className="space-y-4 rounded-lg border border-[#E6E2D8] bg-white p-5">
          <div>
            <label className={LABEL_CLS}>Select Control</label>
            <SearchableSelect
              className="mt-1"
              options={controlSelectOptions}
              value={String(editId)}
              onChange={(val) => {
                const id = Number(val);
                setEditId(id);
                setEditForm(data.controls.find((c: Control) => c.id === id) || {});
              }}
              searchPlaceholder="Search controls..."
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div><label className={LABEL_CLS}>Title</label><input value={editForm.title || ''} onChange={(e) => setEditForm({...editForm, title: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div>
              <label className={LABEL_CLS}>Related Policy</label>
              <SearchableSelect
                className="mt-1"
                options={policyOptions}
                value={editForm.policy_id ? String(editForm.policy_id) : ''}
                onChange={(val) => setEditForm({...editForm, policy_id: Number(val)})}
                searchPlaceholder="Search policies..."
              />
            </div>
            <div>
              <label className={LABEL_CLS}>Control Owner</label>
              <SearchableSelect
                className="mt-1"
                options={ownerOptions}
                value={editForm.control_owner || ''}
                onChange={(val) => setEditForm({...editForm, control_owner: val})}
                searchPlaceholder="Search owners..."
              />
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className={LABEL_CLS}>Responsible Department</label>
              <SearchableSelect
                className="mt-1"
                options={deptOptions}
                value={editForm.responsible_department || ''}
                onChange={(val) => setEditForm({...editForm, responsible_department: val})}
                searchPlaceholder="Search departments..."
              />
            </div>
            <div><label className={LABEL_CLS}>Change Summary*</label><input required value={editSummary} onChange={(e) => setEditSummary(e.target.value)} className={`mt-1 ${INPUT_CLS}`} placeholder="Reason for update" /></div>
          </div>
          <div><label className={LABEL_CLS}>Description</label><textarea rows={2} value={editForm.description || ''} onChange={(e) => setEditForm({...editForm, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div><label className={LABEL_CLS}>Implementation Date</label><input type="date" value={editForm.implementation_date || ''} onChange={(e) => setEditForm({...editForm, implementation_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Last Tested Date</label><input type="date" value={editForm.last_tested_date || ''} onChange={(e) => setEditForm({...editForm, last_tested_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Next Testing Date</label><input type="date" value={editForm.next_testing_date || ''} onChange={(e) => setEditForm({...editForm, next_testing_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Review Due Date</label><input type="date" value={editForm.review_due_date || ''} onChange={(e) => setEditForm({...editForm, review_due_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
          </div>
          <label className="flex items-center gap-2 text-xs font-medium text-[#1C2026]">
            <input type="checkbox" checked={editSubmit} onChange={(e) => setEditSubmit(e.target.checked)} />
            Submit revision for formal approval (leave unchecked to save direct metadata/schedule updates)
          </label>
          <div className="flex gap-2">
            <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            <button type="button" onClick={() => setTab('register')} className={BTN_SECONDARY}>Cancel</button>
          </div>
        </form>
      )}

      {tab === 'versions' && (
        <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E6E2D8] bg-[#FAF8F4] text-[11px] uppercase tracking-wider text-[#5F6876]">
              <tr>
                <th className="px-3.5 py-2.5">Control</th>
                <th className="px-3.5 py-2.5">Ver</th>
                <th className="px-3.5 py-2.5">Status</th>
                <th className="px-3.5 py-2.5">Change Summary</th>
                <th className="px-3.5 py-2.5">Changed By</th>
                <th className="px-3.5 py-2.5">Changed At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE4]">
              {data.versions.map((v: any) => (
                <tr key={v.id}>
                  <td className="px-3.5 py-2 font-medium text-[#0F1D32]">{v.control_code} — {v.title}</td>
                  <td className="px-3.5 py-2 font-mono">v{v.version_number}</td>
                  <td className="px-3.5 py-2"><StatusDot status={v.approval_status} /></td>
                  <td className="px-3.5 py-2 text-[#5F6876]">{v.change_summary}</td>
                  <td className="px-3.5 py-2 font-mono text-[11px]">{v.changed_by_username || 'Migration'}</td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#5F6876] tabular-nums">{v.changed_at}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <DetailModal
        open={Boolean(detailCtrl)}
        title={detailCtrl ? `${detailCtrl.control_code} — ${detailCtrl.title}` : ''}
        subtitle={detailCtrl ? `${detailCtrl.nist_function} · ${detailCtrl.status}` : ''}
        onClose={() => setDetailCtrl(null)}
      >
        {detailCtrl && <ControlDocumentCard control={detailCtrl} />}
      </DetailModal>

      <ConfirmDeleteModal
        open={Boolean(deleteTarget)}
        title="Delete Security Control"
        itemLabel={deleteTarget ? `${deleteTarget.control_code} — ${deleteTarget.title}` : ''}
        busy={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={handleDeleteControl}
      />
    </div>
  );
}

// ===================================================================
// APPROVALS & CHANGE MANAGEMENT
// ===================================================================
export function ApprovalsView({user}: {user: User}) {
  const [data, setData] = useState<any>(null);
  const [reasons, setReasons] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);
  const [crType, setCrType] = useState<'Policy' | 'Control'>('Policy');
  const [crRecordId, setCrRecordId] = useState<number>(0);
  const [crTitle, setCrTitle] = useState('');
  const [crSummary, setCrSummary] = useState('');

  const load = () => {
    apiRequest('/api/approvals')
      .then((d) => {
        setData(d);
        if (d.published_policies?.length && !crRecordId) setCrRecordId(d.published_policies[0].id);
      })
      .catch((e) => setMsg({type: 'err', text: e.message}));
  };

  useEffect(() => {
    load();
  }, []);

  if (!data) return <LoadingState label="Loading Approval & Change Queue..." />;

  const review = async (reqId: number, decision: 'Approved' | 'Rejected') => {
    setMsg(null);
    try {
      await apiRequest(`/api/approvals/${reqId}/review`, {
        method: 'POST',
        body: JSON.stringify({decision, reason: reasons[reqId] || ''}),
      });
      setMsg({type: 'ok', text: `Submission #${reqId} marked ${decision}.`});
      load();
    } catch (e: any) {
      setMsg({type: 'err', text: e.message});
    }
  };

  const submitCr = async (e: FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await apiRequest('/api/change-requests', {
        method: 'POST',
        body: JSON.stringify({
          record_type: crType,
          record_id: crRecordId,
          change_summary: crSummary,
          proposed_changes: crTitle ? {title: crTitle} : {},
        }),
      });
      setCrSummary('');
      setCrTitle('');
      setMsg({type: 'ok', text: 'Change request submitted for governance review.'});
      load();
    } catch (err: any) {
      setMsg({type: 'err', text: err.message});
    }
  };

  const canApprovePol = user.permissions.includes('policy.approve');
  const canApproveCtrl = user.permissions.includes('control.approve');
  const canCreateCr = user.permissions.includes('change_request.create');
  const canReviewCr = user.permissions.includes('change_request.review');
  const targetList = crType === 'Policy' ? data.published_policies : data.published_controls;
  const targetOptions: SelectOption[] = (targetList || []).map((r: any) => ({
    value: String(r.id),
    label: `${r.policy_code || r.control_code} — ${r.title}`,
    meta: `v${r.version_number}`,
  }));

  return (
    <div className="space-y-6">
      <WorkspacePageIntro title="Approvals & Changes" subtitle="Governance approval queue and formal change control log" />

      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      <div className="space-y-4">
        <h3 className="text-sm font-semibold text-[#0F1D32]">Pending Approval Queue ({data.pending.length})</h3>
        {data.pending.length === 0 ? (
          <div className="rounded-lg border border-[#E6E2D8] bg-white p-4 text-xs text-[#5F6876]">
            No pending submissions awaiting review.
          </div>
        ) : (
          data.pending.map((req: any) => {
            const allowed = req.entity_type === 'Policy' ? canApprovePol : canApproveCtrl;
            return (
              <div key={req.id} className="space-y-3 rounded-lg border border-[#E6E2D8] bg-white p-5">
                <div className="flex flex-wrap justify-between gap-2 text-xs text-[#5F6876]">
                  <span>
                    <strong className="text-[#0F1D32]">Submission #{req.id}</strong> · {req.entity_type} · Submitted by{' '}
                    <strong className="text-[#1C2026]">{req.submitter_name}</strong> (
                    <code className="font-mono">{req.submitter_username}</code>)
                  </span>
                  <span className="font-mono text-[11px] tabular-nums">
                    {req.submitted_at} · Prev v{req.previous_version || 'Initial'}
                  </span>
                </div>
                <div className="text-xs text-[#1C2026]">
                  <strong className="text-[#5F6876]">Submission Notes:</strong> {req.submission_notes || '—'}
                </div>
                {req.entity_detail &&
                  (req.entity_type === 'Policy' ? (
                    <PolicyDocumentCard policy={req.entity_detail} />
                  ) : (
                    <ControlDocumentCard control={req.entity_detail} />
                  ))}
                {allowed && (
                  <div className="flex flex-wrap items-center gap-3 pt-2">
                    <input
                      value={reasons[req.id] || ''}
                      onChange={(e) => setReasons({...reasons, [req.id]: e.target.value})}
                      placeholder="Review / Rejection reason (mandatory when rejecting)"
                      className={`min-w-[240px] flex-1 ${INPUT_CLS}`}
                    />
                    <button onClick={() => review(req.id, 'Approved')} className={BTN_PRIMARY}>
                      Approve
                    </button>
                    <button onClick={() => review(req.id, 'Rejected')} className={BTN_DANGER}>
                      Reject
                    </button>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>

      {canCreateCr && (
        <form onSubmit={submitCr} className="space-y-3.5 rounded-lg border border-[#E6E2D8] bg-white p-5">
          <h3 className="text-sm font-semibold text-[#0F1D32]">Submit Formal Change Request</h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className={LABEL_CLS}>Record Type</label>
              <select
                value={crType}
                onChange={(e) => {
                  const t = e.target.value as any;
                  setCrType(t);
                  const lst = t === 'Policy' ? data.published_policies : data.published_controls;
                  setCrRecordId(lst[0]?.id || 0);
                }}
                className={`mt-1 ${INPUT_CLS}`}
              >
                <option value="Policy">Policy</option>
                <option value="Control">Control</option>
              </select>
            </div>
            <div>
              <label className={LABEL_CLS}>Published Record</label>
              <SearchableSelect
                className="mt-1"
                options={targetOptions}
                value={String(crRecordId)}
                onChange={(val) => setCrRecordId(Number(val))}
                searchPlaceholder="Search published records..."
              />
            </div>
            <div>
              <label className={LABEL_CLS}>Proposed Title (optional)</label>
              <input value={crTitle} onChange={(e) => setCrTitle(e.target.value)} className={`mt-1 ${INPUT_CLS}`} />
            </div>
          </div>
          <div>
            <label className={LABEL_CLS}>Change Summary &amp; Justification*</label>
            <input required value={crSummary} onChange={(e) => setCrSummary(e.target.value)} className={`mt-1 ${INPUT_CLS}`} />
          </div>
          <button type="submit" className={BTN_PRIMARY}>Submit Change Request</button>
        </form>
      )}

      <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
        <div className="border-b border-[#E6E2D8] bg-[#FAF8F4] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0F1D32]">
          Change Requests ({data.change_requests.length})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E6E2D8] text-[11px] uppercase text-[#5F6876]">
            <tr>
              <th className="px-3.5 py-2">ID</th>
              <th className="px-3.5 py-2">Target</th>
              <th className="px-3.5 py-2">Version</th>
              <th className="px-3.5 py-2">Summary</th>
              <th className="px-3.5 py-2">Requester</th>
              <th className="px-3.5 py-2">Status</th>
              <th className="px-3.5 py-2 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EFECE4]">
            {data.change_requests.map((c: any) => (
              <tr key={c.id}>
                <td className="px-3.5 py-2 font-mono">#{c.id}</td>
                <td className="px-3.5 py-2">{c.record_type} #{c.record_id}</td>
                <td className="px-3.5 py-2 font-mono">v{c.current_version} &rarr; v{c.proposed_version}</td>
                <td className="px-3.5 py-2 text-[#5F6876]">{c.change_summary}</td>
                <td className="px-3.5 py-2 font-mono text-[11px]">{c.requester}</td>
                <td className="px-3.5 py-2"><StatusDot status={c.status} /></td>
                <td className="px-3.5 py-2 text-right">
                  {c.status === 'Pending' && canReviewCr && (
                    <div className="inline-flex gap-1.5">
                      <button
                        onClick={async () => {
                          try {
                            await apiRequest(`/api/change-requests/${c.id}/review`, {
                              method: 'POST',
                              body: JSON.stringify({decision: 'Approved', review_notes: 'Approved'}),
                            });
                            load();
                          } catch (e: any) {
                            setMsg({type: 'err', text: e.message});
                          }
                        }}
                        className={`${BTN_PRIMARY} px-2 py-1 text-[11px]`}
                      >
                        Approve
                      </button>
                      <button
                        onClick={async () => {
                          try {
                            await apiRequest(`/api/change-requests/${c.id}/review`, {
                              method: 'POST',
                              body: JSON.stringify({decision: 'Rejected', review_notes: 'Rejected after review'}),
                            });
                            load();
                          } catch (e: any) {
                            setMsg({type: 'err', text: e.message});
                          }
                        }}
                        className={`${BTN_DANGER} px-2 py-1 text-[11px]`}
                      >
                        Reject
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="overflow-x-auto rounded-lg border border-[#E6E2D8] bg-white">
        <div className="border-b border-[#E6E2D8] bg-[#FAF8F4] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0F1D32]">
          Approval History ({data.history.length})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E6E2D8] text-[11px] uppercase text-[#5F6876]">
            <tr>
              <th className="px-3.5 py-2">Entity</th>
              <th className="px-3.5 py-2">Action</th>
              <th className="px-3.5 py-2">Actor</th>
              <th className="px-3.5 py-2">Reason</th>
              <th className="px-3.5 py-2">Timestamp</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EFECE4]">
            {data.history.map((h: any) => (
              <tr key={h.id}>
                <td className="px-3.5 py-2">{h.entity_type} #{h.entity_id}</td>
                <td className="px-3.5 py-2"><StatusDot status={h.action} /></td>
                <td className="px-3.5 py-2 font-mono text-[11px]">{h.actor_username}</td>
                <td className="px-3.5 py-2 text-[#5F6876]">{h.decision_reason || '—'}</td>
                <td className="px-3.5 py-2 font-mono text-[11px] text-[#5F6876] tabular-nums">{h.created_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
