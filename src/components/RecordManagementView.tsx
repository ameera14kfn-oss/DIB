import {useEffect, useState, type FormEvent} from 'react';
import {Eye, Pencil, Search} from 'lucide-react';
import {apiRequest} from '../api';
import type {User} from '../types';
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  DetailModal,
  FeedbackBanner,
  INPUT_CLS,
  LABEL_CLS,
  LoadingState,
  StatusDot,
  WorkspacePageIntro,
} from './WorkspaceUI';

type EntityKey =
  | 'organizations'
  | 'departments'
  | 'assets'
  | 'policies'
  | 'controls'
  | 'evidence'
  | 'assessments'
  | 'risks'
  | 'findings'
  | 'incidents'
  | 'corrective_actions'
  | 'retests';

const ENTITY_TABS: {key: EntityKey; label: string}[] = [
  {key: 'organizations', label: 'Organizations'},
  {key: 'departments', label: 'Departments'},
  {key: 'assets', label: 'Assets'},
  {key: 'policies', label: 'Policies'},
  {key: 'controls', label: 'Controls'},
  {key: 'evidence', label: 'Evidence'},
  {key: 'assessments', label: 'Assessments'},
  {key: 'risks', label: 'Risks'},
  {key: 'findings', label: 'Findings'},
  {key: 'incidents', label: 'Incidents'},
  {key: 'corrective_actions', label: 'Corrective Actions'},
  {key: 'retests', label: 'Retests'},
];

export default function RecordManagementView({user}: {user: User}) {
  const [activeEntity, setActiveEntity] = useState<EntityKey>('assets');
  const [search, setSearch] = useState('');
  const [datasets, setDatasets] = useState<Record<string, any[]>>({});
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);
  const [detailRow, setDetailRow] = useState<any | null>(null);
  const [editRow, setEditRow] = useState<any | null>(null);
  const [editSummary, setEditSummary] = useState('Direct Record Management workbench update');

  const loadAll = async () => {
    setLoading(true);
    try {
      const [orgAssets, pols, ctrls, evAss, risks, finds, incs, rem] = await Promise.all([
        apiRequest('/api/org-assets'),
        apiRequest('/api/policies'),
        apiRequest('/api/controls'),
        apiRequest('/api/evidence-assessments'),
        apiRequest('/api/risks'),
        apiRequest('/api/findings'),
        apiRequest('/api/incidents'),
        apiRequest('/api/remediation'),
      ]);
      setDatasets({
        organizations: orgAssets.organizations || [],
        departments: orgAssets.departments || [],
        assets: orgAssets.assets || [],
        policies: pols.policies || [],
        controls: ctrls.controls || [],
        evidence: evAss.evidence || [],
        assessments: evAss.assessments || [],
        risks: risks.risks || [],
        findings: finds.findings || [],
        incidents: incs.incidents || [],
        corrective_actions: rem.actions || [],
        retests: rem.retests || [],
      });
    } catch (e: any) {
      setMsg({type: 'err', text: e.message});
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  if (loading && Object.keys(datasets).length === 0) {
    return <LoadingState label="Synchronizing 12-Entity Record Management Workbench..." />;
  }

  const rows = (datasets[activeEntity] || []).filter((r) => {
    if (!search.trim()) return true;
    const hay = JSON.stringify(r).toLowerCase();
    return hay.includes(search.trim().toLowerCase());
  });

  const canEditEntity = (k: EntityKey) => {
    if (k === 'organizations' || k === 'departments') return user.permissions.includes('org.manage');
    if (k === 'assets') return user.permissions.includes('asset.manage');
    if (k === 'policies') return user.permissions.includes('policy.edit');
    if (k === 'controls') return user.permissions.includes('control.edit');
    if (k === 'evidence') return user.permissions.includes('evidence.upload');
    if (k === 'assessments') return user.permissions.includes('assessment.run');
    if (k === 'risks') return user.permissions.includes('risk.manage') || user.permissions.includes('finding.manage');
    if (k === 'findings') return user.permissions.includes('finding.manage');
    if (k === 'incidents') return user.permissions.includes('incident.manage');
    if (k === 'corrective_actions' || k === 'retests') return user.permissions.includes('remediation.manage');
    return false;
  };

  const handleSaveEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!editRow) return;
    setMsg(null);
    try {
      const id = editRow.id;
      const cleanDate = (v: any) => (v && String(v).trim() ? String(v).trim() : null);

      if (activeEntity === 'organizations') {
        await apiRequest(`/api/organizations/${id}`, {method: 'PUT', body: JSON.stringify(editRow)});
      } else if (activeEntity === 'departments') {
        await apiRequest(`/api/departments/${id}`, {method: 'PUT', body: JSON.stringify(editRow)});
      } else if (activeEntity === 'assets') {
        await apiRequest(`/api/assets/${id}`, {
          method: 'PUT',
          body: JSON.stringify({
            ...editRow,
            acquisition_date: cleanDate(editRow.acquisition_date),
            last_review_date: cleanDate(editRow.last_review_date),
            next_review_date: cleanDate(editRow.next_review_date),
          }),
        });
      } else if (activeEntity === 'policies') {
        await apiRequest(`/api/policies/${id}`, {
          method: 'PUT',
          body: JSON.stringify({
            data: {
              ...editRow,
              effective_date: cleanDate(editRow.effective_date),
              last_review_date: cleanDate(editRow.last_review_date),
              next_review_date: cleanDate(editRow.next_review_date),
              review_date: cleanDate(editRow.next_review_date || editRow.review_date),
              expiry_date: cleanDate(editRow.expiry_date),
            },
            change_summary: editSummary || 'Record Management metadata update',
            submit_for_approval: false,
            preserve_status: true,
          }),
        });
      } else if (activeEntity === 'controls') {
        await apiRequest(`/api/controls/${id}`, {
          method: 'PUT',
          body: JSON.stringify({
            data: {
              ...editRow,
              implementation_date: cleanDate(editRow.implementation_date),
              last_tested_date: cleanDate(editRow.last_tested_date),
              next_testing_date: cleanDate(editRow.next_testing_date),
              review_due_date: cleanDate(editRow.review_due_date),
            },
            change_summary: editSummary || 'Record Management metadata update',
            submit_for_approval: false,
            preserve_status: true,
          }),
        });
      } else if (activeEntity === 'evidence') {
        await apiRequest(`/api/evidence/${id}`, {
          method: 'PUT',
          body: JSON.stringify({
            ...editRow,
            asset_id: editRow.asset_id ? Number(editRow.asset_id) : null,
            control_id: editRow.control_id ? Number(editRow.control_id) : null,
            collection_date: cleanDate(editRow.collection_date),
            last_review_date: cleanDate(editRow.last_review_date),
            next_review_date: cleanDate(editRow.next_review_date),
          }),
        });
      } else if (activeEntity === 'assessments') {
        await apiRequest(`/api/assessments/${id}`, {
          method: 'PUT',
          body: JSON.stringify({
            ...editRow,
            assessment_date: cleanDate(editRow.assessment_date),
            testing_start_date: cleanDate(editRow.testing_start_date),
            testing_completion_date: cleanDate(editRow.testing_completion_date),
          }),
        });
      } else if (activeEntity === 'risks') {
        await apiRequest(`/api/risks/${id}`, {
          method: 'PUT',
          body: JSON.stringify({
            ...editRow,
            asset_id: editRow.asset_id ? Number(editRow.asset_id) : null,
            control_id: editRow.control_id ? Number(editRow.control_id) : null,
            identified_date: cleanDate(editRow.identified_date),
            review_date: cleanDate(editRow.review_date),
            target_resolution_date: cleanDate(editRow.target_resolution_date),
          }),
        });
      } else if (activeEntity === 'findings') {
        await apiRequest(`/api/findings/${id}`, {
          method: 'PUT',
          body: JSON.stringify({
            ...editRow,
            discovery_date: cleanDate(editRow.discovery_date),
            due_date: cleanDate(editRow.due_date),
            closure_date: cleanDate(editRow.closure_date),
          }),
        });
      } else if (activeEntity === 'incidents') {
        await apiRequest(`/api/incidents/${id}`, {
          method: 'PUT',
          body: JSON.stringify({
            ...editRow,
            incident_date: cleanDate(editRow.incident_date),
            detection_date: cleanDate(editRow.detection_date),
            resolution_date: cleanDate(editRow.resolution_date),
            closure_date: cleanDate(editRow.closure_date),
          }),
        });
      } else if (activeEntity === 'corrective_actions') {
        await apiRequest(`/api/corrective-actions/${id}`, {
          method: 'PUT',
          body: JSON.stringify({
            ...editRow,
            assigned_date: cleanDate(editRow.assigned_date),
            due_date: cleanDate(editRow.due_date),
            completion_date: cleanDate(editRow.completion_date),
          }),
        });
      } else if (activeEntity === 'retests') {
        await apiRequest(`/api/retests/${id}`, {
          method: 'PUT',
          body: JSON.stringify({
            ...editRow,
            retest_date: cleanDate(editRow.retest_date),
            next_retest_date: cleanDate(editRow.next_retest_date),
          }),
        });
      }

      setEditRow(null);
      setMsg({type: 'ok', text: `Saved changes to ${activeEntity.replace('_', ' ')} #${id} with audit diff.`});
      await loadAll();
    } catch (err: any) {
      setMsg({type: 'err', text: err.message});
    }
  };

  const renderPrimaryLabel = (r: any) =>
    r.title || r.name || r.filename || r.action_description || r.finding || `${activeEntity} #${r.id}`;
  const renderCode = (r: any) =>
    r.policy_code || r.control_code || r.evidence_code || r.risk_code || r.finding_code || r.incident_code || `#${r.id}`;
  const renderStatus = (r: any) => r.status || r.result || r.criticality || 'Recorded';
  const renderOwner = (r: any) =>
    r.owner || r.policy_owner || r.control_owner || r.assigned_owner || r.assigned_to || r.uploaded_by || r.head_of_department || '—';

  return (
    <div className="space-y-5">
      <WorkspacePageIntro
        title="Record Management"
        subtitle="12-entity register"
      />

      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      {/* Entity Switcher */}
      <div className="flex flex-wrap gap-1.5 border-b border-[#E2E7F0] pb-3">
        {ENTITY_TABS.map((t) => {
          const count = (datasets[t.key] || []).length;
          const active = activeEntity === t.key;
          return (
            <button
              key={t.key}
              onClick={() => {
                setActiveEntity(t.key);
                setSearch('');
              }}
              className={`rounded-md px-3 py-1.5 text-xs font-medium cursor-pointer ${
                active
                  ? 'bg-[#0B1528] text-white'
                  : 'border border-[#E2E7F0] bg-white text-[#5A6578] hover:text-[#0B1528]'
              }`}
            >
              {t.label} <span className="ml-1 font-mono text-[10px] opacity-80">({count})</span>
            </button>
          );
        })}
      </div>

      {/* Search bar + Table */}
      <div className="rounded-lg border border-[#E2E7F0] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-3">
          <div className="text-xs font-semibold text-[#0B1528]">
            {ENTITY_TABS.find((t) => t.key === activeEntity)?.label} ({rows.length})
          </div>
          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#8792A4]" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter records..."
              className="w-full rounded-md border border-[#D2DAE6] bg-white py-1.5 pl-8 pr-3 text-xs text-[#161B26] focus:border-[#0B1528] focus:outline-none"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E2E7F0] text-[11px] uppercase tracking-wider text-[#5A6578]">
              <tr>
                <th className="px-3.5 py-2.5">Code / ID</th>
                <th className="px-3.5 py-2.5">Record Title / Name</th>
                <th className="px-3.5 py-2.5">Custodian / Owner</th>
                <th className="px-3.5 py-2.5">Status / Result</th>
                <th className="px-3.5 py-2.5">Updated</th>
                <th className="px-3.5 py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDF1F7]">
              {rows.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-3.5 py-6 text-center text-[#5A6578]">
                    No matching records in this entity.
                  </td>
                </tr>
              ) : (
                rows.map((r) => (
                  <tr key={r.id} className="hover:bg-[#F8FAFC]/60">
                    <td className="px-3.5 py-2 font-mono font-semibold text-[#1F4B99]">{renderCode(r)}</td>
                    <td className="px-3.5 py-2 font-medium text-[#0B1528]">{renderPrimaryLabel(r)}</td>
                    <td className="px-3.5 py-2 text-[#5A6578]">{renderOwner(r)}</td>
                    <td className="px-3.5 py-2"><StatusDot status={renderStatus(r)} /></td>
                    <td className="px-3.5 py-2 font-mono text-[11px] text-[#5A6578] tabular-nums">
                      {r.updated_at || r.created_at || r.upload_date || '—'}
                    </td>
                    <td className="px-3.5 py-2 text-right whitespace-nowrap space-x-1.5">
                      <button onClick={() => setDetailRow(r)} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                        <Eye className="h-3 w-3" /> View Details
                      </button>
                      {canEditEntity(activeEntity) && !(activeEntity === 'policies' && r.status === 'Archived') && !(activeEntity === 'controls' && r.status === 'Archived') && (
                        <button onClick={() => setEditRow({...r})} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                          <Pencil className="h-3 w-3" /> Edit
                        </button>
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
        open={Boolean(detailRow)}
        title={detailRow ? renderPrimaryLabel(detailRow) : ''}
        subtitle={detailRow ? `${activeEntity.replace('_', ' ').toUpperCase()} · ${renderCode(detailRow)}` : ''}
        onClose={() => setDetailRow(null)}
      >
        {detailRow && (
          <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
            {Object.entries(detailRow).map(([k, v]) => (
              <div key={k} className="rounded border border-[#EDF1F7] bg-[#F8FAFC] p-2.5">
                <div className={LABEL_CLS}>{k.replace(/_/g, ' ')}</div>
                <div className="mt-1 break-words font-mono text-[11px] text-[#161B26]">
                  {v === null || v === undefined || v === '' ? '—' : String(v)}
                </div>
              </div>
            ))}
          </div>
        )}
      </DetailModal>

      {/* Dynamic Edit Modal */}
      <DetailModal
        open={Boolean(editRow)}
        title={editRow ? `Edit ${activeEntity.replace('_', ' ')} #${editRow.id}` : ''}
        subtitle="Preserves primary ID, SHA-256 digests, and NULL dates unless explicitly populated."
        onClose={() => setEditRow(null)}
      >
        {editRow && (
          <form onSubmit={handleSaveEdit} className="space-y-3">
            {Object.entries(editRow)
              .filter(([k]) =>
                ![
                  'id',
                  'created_at',
                  'updated_at',
                  'sha256_hash',
                  'file_size_bytes',
                  'upload_date',
                  'uploaded_by',
                  'organization',
                  'department',
                  'related_policy',
                  'related_asset',
                  'related_control',
                  'control_title',
                  'asset_name',
                  'asset',
                  'evidence',
                  'affected_asset',
                  'event_evidence',
                  'finding',
                  'finding_code',
                  'finding_status',
                  'risk_score',
                  'risk_level',
                  'risk_level_computed',
                  'filename',
                  'evidence_type',
                  'assessment_mode',
                ].includes(k),
              )
              .map(([k, val]) => {
                const isDate = k.endsWith('_date');
                const isLong =
                  ['description', 'purpose', 'scope', 'policy_statements', 'responsibilities', 'enforcement', 'control_objective', 'risk_addressed', 'implementation_steps', 'required_evidence', 'notes', 'progress_notes', 'response_actions', 'action_description', 'corrective_action'].includes(
                    k,
                  );
                const isNum = ['likelihood', 'impact', 'organization_id', 'department_id', 'asset_id', 'control_id', 'evidence_id', 'finding_id', 'policy_id', 'mandatory_acknowledgment'].includes(k);

                if (k === 'status' && activeEntity === 'policies') return null;
                if (k === 'status' && activeEntity === 'controls') return null;

                return (
                  <div key={k}>
                    <label className={LABEL_CLS}>{k.replace(/_/g, ' ')}</label>
                    {isLong ? (
                      <textarea
                        rows={2}
                        value={val === null || val === undefined ? '' : String(val)}
                        onChange={(e) => setEditRow({...editRow, [k]: e.target.value})}
                        className={`mt-1 ${INPUT_CLS}`}
                      />
                    ) : isDate ? (
                      <input
                        type="date"
                        value={val ? String(val).slice(0, 10) : ''}
                        onChange={(e) => setEditRow({...editRow, [k]: e.target.value})}
                        className={`mt-1 ${INPUT_CLS}`}
                      />
                    ) : isNum ? (
                      <input
                        type="number"
                        value={val === null || val === undefined ? '' : Number(val)}
                        onChange={(e) => setEditRow({...editRow, [k]: e.target.value === '' ? null : Number(e.target.value)})}
                        className={`mt-1 ${INPUT_CLS}`}
                      />
                    ) : (
                      <input
                        value={val === null || val === undefined ? '' : String(val)}
                        onChange={(e) => setEditRow({...editRow, [k]: e.target.value})}
                        className={`mt-1 ${INPUT_CLS}`}
                      />
                    )}
                  </div>
                );
              })}

            {(activeEntity === 'policies' || activeEntity === 'controls') && (
              <div>
                <label className={LABEL_CLS}>Audit Change Summary</label>
                <input required value={editSummary} onChange={(e) => setEditSummary(e.target.value)} className={`mt-1 ${INPUT_CLS}`} />
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditRow(null)} className={BTN_SECONDARY}>
                Cancel
              </button>
              <button type="submit" className={BTN_PRIMARY}>
                Save Changes
              </button>
            </div>
          </form>
        )}
      </DetailModal>
    </div>
  );
}
