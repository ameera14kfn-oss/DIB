import {Fragment, useEffect, useState, type ChangeEvent, type FormEvent} from 'react';
import {Eye, Pencil, Play} from 'lucide-react';
import {apiRequest} from '../api';
import type {User} from '../types';
import {
  BTN_CHAMPAGNE,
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

// ===================================================================
// ORGANIZATION & ASSETS
// ===================================================================
export function OrgAssetsView({user}: {user: User}) {
  const [data, setData] = useState<any>(null);
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);

  const [orgForm, setOrgForm] = useState({name: '', industry: 'Islamic Banking', country: 'UAE', description: ''});
  const [deptForm, setDeptForm] = useState({name: '', organization_id: 1, head_of_department: '', description: ''});
  const [assetForm, setAssetForm] = useState({
    name: '',
    owner: '',
    department_id: 1,
    classification: 'Internal',
    criticality: 'Medium',
    description: '',
    acquisition_date: '',
    last_review_date: '',
    next_review_date: '',
  });

  const [detailAsset, setDetailAsset] = useState<any | null>(null);
  const [editOrg, setEditOrg] = useState<any | null>(null);
  const [editDept, setEditDept] = useState<any | null>(null);
  const [editAsset, setEditAsset] = useState<any | null>(null);

  const load = () => {
    apiRequest('/api/org-assets')
      .then((d) => {
        setData(d);
        if (d.organizations?.length) setDeptForm((f) => ({...f, organization_id: d.organizations[0].id}));
        if (d.departments?.length) setAssetForm((f) => ({...f, department_id: d.departments[0].id}));
      })
      .catch((e) => setMsg({type: 'err', text: e.message}));
  };
  useEffect(() => {
    load();
  }, []);

  if (!data) return <LoadingState label="Loading Organization & Asset Register..." />;
  const canOrg = user.permissions.includes('org.manage');
  const canAsset = user.permissions.includes('asset.manage');

  return (
    <div className="space-y-6">
      <WorkspacePageIntro
        title="Organization & Assets"
      />
      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      {/* Organizations & Departments Lists */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-[#E2E7F0] bg-white">
          <div className="border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0B1528]">
            Organizations ({data.organizations.length})
          </div>
          <div className="divide-y divide-[#EDF1F7]">
            {data.organizations.map((o: any) => (
              <div key={o.id} className="flex items-start justify-between gap-3 p-4 text-xs">
                <div>
                  <div className="font-semibold text-[#0B1528]">{o.name}</div>
                  <div className="mt-0.5 text-[11px] text-[#1F4B99]">
                    {o.industry || 'Financial Services'} · {o.country || 'UAE'}
                  </div>
                  <p className="mt-1 text-[#5A6578]">{o.description || '—'}</p>
                </div>
                {canOrg && (
                  <button onClick={() => setEditOrg({...o})} className={`${BTN_SECONDARY} shrink-0 px-2 py-1 text-[11px]`}>
                    <Pencil className="h-3 w-3" /> Edit
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-[#E2E7F0] bg-white">
          <div className="border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0B1528]">
            Departments ({data.departments.length})
          </div>
          <div className="divide-y divide-[#EDF1F7]">
            {data.departments.map((d: any) => (
              <div key={d.id} className="flex items-start justify-between gap-3 p-4 text-xs">
                <div>
                  <div className="font-semibold text-[#0B1528]">{d.name}</div>
                  <div className="mt-0.5 text-[11px] text-[#5A6578]">
                    {d.organization} {d.head_of_department ? `· Head: ${d.head_of_department}` : ''}
                  </div>
                  {d.description && <p className="mt-1 text-[#5A6578]">{d.description}</p>}
                </div>
                {canOrg && (
                  <button onClick={() => setEditDept({...d})} className={`${BTN_SECONDARY} shrink-0 px-2 py-1 text-[11px]`}>
                    <Pencil className="h-3 w-3" /> Edit
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>

      {canOrg && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest('/api/organizations', {method: 'POST', body: JSON.stringify(orgForm)});
                setOrgForm({...orgForm, name: '', description: ''});
                setMsg({type: 'ok', text: 'Organization registered.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-4"
          >
            <h3 className="text-sm font-semibold text-[#0B1528]">Add Organization</h3>
            <input required value={orgForm.name} onChange={(e) => setOrgForm({...orgForm, name: e.target.value})} placeholder="Organization name*" className={INPUT_CLS} />
            <div className="grid grid-cols-2 gap-2">
              <input value={orgForm.industry} onChange={(e) => setOrgForm({...orgForm, industry: e.target.value})} placeholder="Industry" className={INPUT_CLS} />
              <input value={orgForm.country} onChange={(e) => setOrgForm({...orgForm, country: e.target.value})} placeholder="Country" className={INPUT_CLS} />
            </div>
            <textarea rows={2} value={orgForm.description} onChange={(e) => setOrgForm({...orgForm, description: e.target.value})} placeholder="Description" className={INPUT_CLS} />
            <button type="submit" className={BTN_PRIMARY}>Save Organization</button>
          </form>

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest('/api/departments', {method: 'POST', body: JSON.stringify(deptForm)});
                setDeptForm({...deptForm, name: '', head_of_department: '', description: ''});
                setMsg({type: 'ok', text: 'Department added.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-4"
          >
            <h3 className="text-sm font-semibold text-[#0B1528]">Add Department</h3>
            <input required value={deptForm.name} onChange={(e) => setDeptForm({...deptForm, name: e.target.value})} placeholder="Department name*" className={INPUT_CLS} />
            <div className="grid grid-cols-2 gap-2">
              <select value={deptForm.organization_id} onChange={(e) => setDeptForm({...deptForm, organization_id: Number(e.target.value)})} className={INPUT_CLS}>
                {data.organizations.map((o: any) => <option key={o.id} value={o.id}>{o.name}</option>)}
              </select>
              <input value={deptForm.head_of_department} onChange={(e) => setDeptForm({...deptForm, head_of_department: e.target.value})} placeholder="Head of Department" className={INPUT_CLS} />
            </div>
            <textarea rows={2} value={deptForm.description} onChange={(e) => setDeptForm({...deptForm, description: e.target.value})} placeholder="Department scope" className={INPUT_CLS} />
            <button type="submit" className={BTN_PRIMARY}>Add Department</button>
          </form>
        </div>
      )}

      {canAsset && (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await apiRequest('/api/assets', {
                method: 'POST',
                body: JSON.stringify({
                  ...assetForm,
                  acquisition_date: assetForm.acquisition_date || null,
                  last_review_date: assetForm.last_review_date || null,
                  next_review_date: assetForm.next_review_date || null,
                }),
              });
              setAssetForm({...assetForm, name: '', owner: '', description: '', acquisition_date: '', last_review_date: '', next_review_date: ''});
              setMsg({type: 'ok', text: 'Asset registered in inventory.'});
              load();
            } catch (err: any) {
              setMsg({type: 'err', text: err.message});
            }
          }}
          className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-5"
        >
          <h3 className="text-sm font-semibold text-[#0B1528]">Register System or Information Asset</h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <input required value={assetForm.name} onChange={(e) => setAssetForm({...assetForm, name: e.target.value})} placeholder="Asset name*" className={INPUT_CLS} />
            <input value={assetForm.owner} onChange={(e) => setAssetForm({...assetForm, owner: e.target.value})} placeholder="Custodian / Owner" className={INPUT_CLS} />
            <select value={assetForm.department_id} onChange={(e) => setAssetForm({...assetForm, department_id: Number(e.target.value)})} className={INPUT_CLS}>
              {data.departments.map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <select value={assetForm.classification} onChange={(e) => setAssetForm({...assetForm, classification: e.target.value})} className={INPUT_CLS}>
              {['Public', 'Internal', 'Confidential', 'Highly Confidential', 'Restricted'].map((c) => <option key={c}>{c}</option>)}
            </select>
            <select value={assetForm.criticality} onChange={(e) => setAssetForm({...assetForm, criticality: e.target.value})} className={INPUT_CLS}>
              {['Low', 'Medium', 'High', 'Critical'].map((c) => <option key={c}>{c}</option>)}
            </select>
            <input value={assetForm.description} onChange={(e) => setAssetForm({...assetForm, description: e.target.value})} placeholder="Business purpose" className={INPUT_CLS} />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div><label className={LABEL_CLS}>Acquisition Date</label><input type="date" value={assetForm.acquisition_date} onChange={(e) => setAssetForm({...assetForm, acquisition_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Last Review Date</label><input type="date" value={assetForm.last_review_date} onChange={(e) => setAssetForm({...assetForm, last_review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Next Review Date</label><input type="date" value={assetForm.next_review_date} onChange={(e) => setAssetForm({...assetForm, next_review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
          </div>
          <button type="submit" className={BTN_PRIMARY}>Add Asset</button>
        </form>
      )}

      <div className="overflow-x-auto rounded-lg border border-[#E2E7F0] bg-white">
        <div className="border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0B1528]">
          Asset Inventory ({data.assets.length})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E2E7F0] text-[11px] uppercase tracking-wider text-[#5A6578]">
            <tr>
              <th className="px-3.5 py-2.5">ID</th>
              <th className="px-3.5 py-2.5">Name</th>
              <th className="px-3.5 py-2.5">Department</th>
              <th className="px-3.5 py-2.5">Owner</th>
              <th className="px-3.5 py-2.5">Classification</th>
              <th className="px-3.5 py-2.5">Criticality</th>
              <th className="px-3.5 py-2.5">Next Review</th>
              <th className="px-3.5 py-2.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EDF1F7]">
            {data.assets.map((a: any) => (
              <tr key={a.id} className="hover:bg-[#F8FAFC]/60">
                <td className="px-3.5 py-2 font-mono text-[#1F4B99] tabular-nums">#{a.id}</td>
                <td className="px-3.5 py-2 font-semibold text-[#0B1528]">{a.name}</td>
                <td className="px-3.5 py-2">{a.department}</td>
                <td className="px-3.5 py-2 text-[#5A6578]">{a.owner || '—'}</td>
                <td className="px-3.5 py-2">{a.classification || '—'}</td>
                <td className="px-3.5 py-2"><StatusDot status={a.criticality || 'Medium'} /></td>
                <td className="px-3.5 py-2 font-mono text-[11px] text-[#5A6578] tabular-nums">{a.next_review_date || '—'}</td>
                <td className="px-3.5 py-2 text-right whitespace-nowrap space-x-1.5">
                  <button onClick={() => setDetailAsset(a)} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                    <Eye className="h-3 w-3" /> View
                  </button>
                  {canAsset && (
                    <button onClick={() => setEditAsset({...a})} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                      <Pencil className="h-3 w-3" /> Edit
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* View Asset Modal */}
      <DetailModal open={Boolean(detailAsset)} title={detailAsset?.name || ''} subtitle={detailAsset?.department} onClose={() => setDetailAsset(null)}>
        {detailAsset && (
          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
            <div><div className={LABEL_CLS}>Owner</div><div className="mt-1">{detailAsset.owner || '—'}</div></div>
            <div><div className={LABEL_CLS}>Classification</div><div className="mt-1">{detailAsset.classification || '—'}</div></div>
            <div><div className={LABEL_CLS}>Criticality</div><div className="mt-1"><StatusDot status={detailAsset.criticality || 'Medium'} /></div></div>
            <div><div className={LABEL_CLS}>Acquisition Date</div><div className="mt-1 font-mono">{detailAsset.acquisition_date || '—'}</div></div>
            <div><div className={LABEL_CLS}>Last Review Date</div><div className="mt-1 font-mono">{detailAsset.last_review_date || '—'}</div></div>
            <div><div className={LABEL_CLS}>Next Review Date</div><div className="mt-1 font-mono">{detailAsset.next_review_date || '—'}</div></div>
            <div className="col-span-full"><div className={LABEL_CLS}>Description</div><p className="mt-1 text-[#161B26]">{detailAsset.description || '—'}</p></div>
          </div>
        )}
      </DetailModal>

      {/* Edit Organization Modal */}
      <DetailModal open={Boolean(editOrg)} title={`Edit Organization #${editOrg?.id || ''}`} onClose={() => setEditOrg(null)}>
        {editOrg && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/api/organizations/${editOrg.id}`, {method: 'PUT', body: JSON.stringify(editOrg)});
                setEditOrg(null);
                setMsg({type: 'ok', text: 'Organization updated.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3"
          >
            <div><label className={LABEL_CLS}>Name*</label><input required value={editOrg.name || ''} onChange={(e) => setEditOrg({...editOrg, name: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="grid grid-cols-2 gap-3">
              <div><label className={LABEL_CLS}>Industry</label><input value={editOrg.industry || ''} onChange={(e) => setEditOrg({...editOrg, industry: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Country</label><input value={editOrg.country || ''} onChange={(e) => setEditOrg({...editOrg, country: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div><label className={LABEL_CLS}>Description</label><textarea rows={3} value={editOrg.description || ''} onChange={(e) => setEditOrg({...editOrg, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditOrg(null)} className={BTN_SECONDARY}>Cancel</button>
              <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            </div>
          </form>
        )}
      </DetailModal>

      {/* Edit Department Modal */}
      <DetailModal open={Boolean(editDept)} title={`Edit Department #${editDept?.id || ''}`} onClose={() => setEditDept(null)}>
        {editDept && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/api/departments/${editDept.id}`, {method: 'PUT', body: JSON.stringify(editDept)});
                setEditDept(null);
                setMsg({type: 'ok', text: 'Department updated.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3"
          >
            <div><label className={LABEL_CLS}>Department Name*</label><input required value={editDept.name || ''} onChange={(e) => setEditDept({...editDept, name: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className={LABEL_CLS}>Organization</label>
                <select value={editDept.organization_id} onChange={(e) => setEditDept({...editDept, organization_id: Number(e.target.value)})} className={`mt-1 ${INPUT_CLS}`}>
                  {data.organizations.map((o: any) => <option key={o.id} value={o.id}>{o.name}</option>)}
                </select>
              </div>
              <div><label className={LABEL_CLS}>Head of Department</label><input value={editDept.head_of_department || ''} onChange={(e) => setEditDept({...editDept, head_of_department: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div><label className={LABEL_CLS}>Description</label><textarea rows={2} value={editDept.description || ''} onChange={(e) => setEditDept({...editDept, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditDept(null)} className={BTN_SECONDARY}>Cancel</button>
              <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            </div>
          </form>
        )}
      </DetailModal>

      {/* Edit Asset Modal */}
      <DetailModal open={Boolean(editAsset)} title={`Edit Asset #${editAsset?.id || ''}`} onClose={() => setEditAsset(null)}>
        {editAsset && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/api/assets/${editAsset.id}`, {
                  method: 'PUT',
                  body: JSON.stringify({
                    ...editAsset,
                    acquisition_date: editAsset.acquisition_date || null,
                    last_review_date: editAsset.last_review_date || null,
                    next_review_date: editAsset.next_review_date || null,
                  }),
                });
                setEditAsset(null);
                setMsg({type: 'ok', text: 'Asset record updated.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div><label className={LABEL_CLS}>Asset Name*</label><input required value={editAsset.name || ''} onChange={(e) => setEditAsset({...editAsset, name: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Owner</label><input value={editAsset.owner || ''} onChange={(e) => setEditAsset({...editAsset, owner: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Department</label><select value={editAsset.department_id} onChange={(e) => setEditAsset({...editAsset, department_id: Number(e.target.value)})} className={`mt-1 ${INPUT_CLS}`}>{data.departments.map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></div>
              <div><label className={LABEL_CLS}>Classification</label><select value={editAsset.classification || 'Internal'} onChange={(e) => setEditAsset({...editAsset, classification: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>{['Public', 'Internal', 'Confidential', 'Highly Confidential', 'Restricted'].map((c) => <option key={c}>{c}</option>)}</select></div>
              <div><label className={LABEL_CLS}>Criticality</label><select value={editAsset.criticality || 'Medium'} onChange={(e) => setEditAsset({...editAsset, criticality: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>{['Low', 'Medium', 'High', 'Critical'].map((c) => <option key={c}>{c}</option>)}</select></div>
            </div>
            <div><label className={LABEL_CLS}>Description</label><textarea rows={2} value={editAsset.description || ''} onChange={(e) => setEditAsset({...editAsset, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Acquisition Date</label><input type="date" value={editAsset.acquisition_date || ''} onChange={(e) => setEditAsset({...editAsset, acquisition_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Last Review Date</label><input type="date" value={editAsset.last_review_date || ''} onChange={(e) => setEditAsset({...editAsset, last_review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Next Review Date</label><input type="date" value={editAsset.next_review_date || ''} onChange={(e) => setEditAsset({...editAsset, next_review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditAsset(null)} className={BTN_SECONDARY}>Cancel</button>
              <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            </div>
          </form>
        )}
      </DetailModal>
    </div>
  );
}

// ===================================================================
// EVIDENCE & ASSESSMENTS
// ===================================================================
export function EvidenceAssessmentsView({user}: {user: User}) {
  const [data, setData] = useState<any>(null);
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);
  const [autoOut, setAutoOut] = useState<any>(null);
  const [evAssetId, setEvAssetId] = useState<string>('');
  const [evCtrlId, setEvCtrlId] = useState<string>('');
  const [evCollDate, setEvCollDate] = useState<string>('');
  const [evDesc, setEvDesc] = useState('');

  const [manForm, setManForm] = useState({
    control_id: 0,
    evidence_id: 0,
    result: 'PASS',
    assessment_date: '',
    testing_start_date: '',
    testing_completion_date: '',
    notes: '',
  });

  const [detailEv, setDetailEv] = useState<any | null>(null);
  const [editEv, setEditEv] = useState<any | null>(null);
  const [editAssess, setEditAssess] = useState<any | null>(null);

  const load = () => {
    apiRequest('/api/evidence-assessments')
      .then((d) => {
        setData(d);
        setManForm((f) => ({
          ...f,
          control_id: f.control_id || d.controls[0]?.id || 0,
          evidence_id: f.evidence_id || d.evidence[0]?.id || 0,
        }));
      })
      .catch((e) => setMsg({type: 'err', text: e.message}));
  };
  useEffect(() => {
    load();
  }, []);

  if (!data) return <LoadingState label="Loading Evidence Vault & Assessment Engine..." />;
  const canUpload = user.permissions.includes('evidence.upload');
  const canAssess = user.permissions.includes('assessment.run');

  const handleFileUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setMsg(null);
    const reader = new FileReader();
    reader.onload = async () => {
      const b64 = String(reader.result || '').split(',')[1] || '';
      try {
        const res = await apiRequest('/api/evidence', {
          method: 'POST',
          body: JSON.stringify({
            filename: file.name,
            content_b64: b64,
            asset_id: evAssetId ? Number(evAssetId) : null,
            control_id: evCtrlId ? Number(evCtrlId) : null,
            collection_date: evCollDate || null,
            description: evDesc,
          }),
        });
        setEvDesc('');
        setEvCollDate('');
        setMsg({type: 'ok', text: `Uploaded '${res.filename}' (SHA-256: ${String(res.sha256_hash).slice(0, 14)}...).`});
        load();
      } catch (err: any) {
        setMsg({type: 'err', text: err.message});
      }
    };
    reader.readAsDataURL(file);
  };

  return (
    <div className="space-y-6">
      <WorkspacePageIntro
        title="Evidence & Assessments"
        actions={
          canAssess ? (
            <button
              onClick={async () => {
                try {
                  const r = await apiRequest('/api/assessments/run-automated', {method: 'POST'});
                  setAutoOut(r);
                  load();
                } catch (err: any) {
                  setMsg({type: 'err', text: err.message});
                }
              }}
              className={BTN_PRIMARY}
            >
              <Play className="h-3.5 w-3.5 text-[#4A7BD0]" /> Run Automated Checks
            </button>
          ) : undefined
        }
      />

      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      {autoOut && (
        <div className="space-y-2 rounded-lg border border-[#E2E7F0] bg-white p-4 text-xs">
          <div className="font-semibold text-[#0B1528]">
            Automated Run Summary — Passed: {autoOut.passed} · Failed: {autoOut.failed} · Skipped: {autoOut.skipped}
          </div>
          {autoOut.outcomes.map((o: any, idx: number) => (
            <div key={idx} className="flex flex-wrap items-center justify-between gap-2 border-t border-[#EDF1F7] pt-2">
              <div>
                <span className="font-mono font-semibold text-[#0B1528]">{o.control}</span> ({o.title}) —{' '}
                <span className="text-[#5A6578]">{o.notes}</span>
              </div>
              <StatusDot status={o.result} />
            </div>
          ))}
        </div>
      )}

      {canUpload && (
        <div className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-5">
          <h3 className="text-sm font-semibold text-[#0B1528]">Upload Genuine Evidence (CSV, TXT, JSON, LOG · Max 5 MB)</h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <select value={evAssetId} onChange={(e) => setEvAssetId(e.target.value)} className={INPUT_CLS}>
              <option value="">Related Asset (Optional)</option>
              {data.assets.map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
            <select value={evCtrlId} onChange={(e) => setEvCtrlId(e.target.value)} className={INPUT_CLS}>
              <option value="">Related Control (Optional)</option>
              {data.controls.map((c: any) => <option key={c.id} value={c.id}>{c.control_code} — {c.title}</option>)}
            </select>
            <input type="date" value={evCollDate} onChange={(e) => setEvCollDate(e.target.value)} title="Collection date" className={INPUT_CLS} />
            <input value={evDesc} onChange={(e) => setEvDesc(e.target.value)} placeholder="Artifact description" className={INPUT_CLS} />
          </div>
          <input
            type="file"
            accept=".csv,.txt,.json,.log"
            onChange={handleFileUpload}
            className="block text-xs text-[#5A6578] file:mr-3 file:rounded-md file:border-0 file:bg-[#0B1528] file:px-3.5 file:py-1.5 file:text-xs file:font-semibold file:text-white cursor-pointer"
          />
        </div>
      )}

      {data.control_testing && (
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-3">
          <div className="rounded-lg border border-[#E2E7F0] bg-white p-4">
            <div className={LABEL_CLS}>Latest Control Verification</div>
            <div className="mt-1 font-mono text-xl font-semibold text-[#0B1528] tabular-nums">
              {data.control_testing.tested_controls} / {data.control_testing.total_controls} Tested
            </div>
            <div className="mt-0.5 text-[11px] text-[#5A6578]">
              {data.control_testing.passed_controls} latest PASS · {data.control_testing.failed_controls} latest FAIL ·{' '}
              {data.control_testing.untested_controls} untested
            </div>
          </div>
          <div className="rounded-lg border border-[#E2E7F0] bg-white p-4">
            <div className={LABEL_CLS}>Latest Pass Rate &amp; Coverage</div>
            <div className="mt-1 font-mono text-xl font-semibold text-[#175237] tabular-nums">
              {data.control_testing.control_pass_rate}% PASS
            </div>
            <div className="mt-0.5 text-[11px] text-[#5A6578]">
              Calculated on unique tested controls · {data.control_testing.coverage_pct}% overall testing coverage
            </div>
          </div>
          <div className="rounded-lg border border-[#E2E7F0] bg-white p-4">
            <div className={LABEL_CLS}>Historical Assessment Records</div>
            <div className="mt-1 font-mono text-xl font-semibold text-[#0B1528] tabular-nums">
              {data.control_testing.total_assessment_records} Runs
            </div>
            <div className="mt-0.5 text-[11px] text-[#5A6578]">
              {data.control_testing.passed_assessment_records} PASS · {data.control_testing.failed_assessment_records}{' '}
              historical FAIL (preserved in ledger)
            </div>
          </div>
        </div>
      )}

      {/* Historical vs Latest Control Comparison */}
      <div className="overflow-x-auto rounded-lg border border-[#E2E7F0] bg-white">
        <div className="border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0B1528]">
          Control Governance Status vs. Latest Verification, History &amp; Open Exceptions
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E2E7F0] text-[11px] uppercase tracking-wider text-[#5A6578]">
            <tr>
              <th className="px-3.5 py-2">Control</th>
              <th className="px-3.5 py-2">NIST</th>
              <th className="px-3.5 py-2">Gov Status</th>
              <th className="px-3.5 py-2">Runs</th>
              <th className="px-3.5 py-2">Prior Result</th>
              <th className="px-3.5 py-2">Latest Result</th>
              <th className="px-3.5 py-2">Latest Date &amp; Evidence</th>
              <th className="px-3.5 py-2">Scope &amp; Open Exceptions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EDF1F7]">
            {data.comparison.map((r: any) => (
              <tr key={r.control_code}>
                <td className="px-3.5 py-2">
                  <div className="font-mono font-semibold text-[#0B1528]">{r.control_code}</div>
                  <div className="text-[11px] text-[#5A6578]">{r.control_title}</div>
                </td>
                <td className="px-3.5 py-2">{r.nist_function}</td>
                <td className="px-3.5 py-2"><StatusDot status={r.control_governance_status} /></td>
                <td className="px-3.5 py-2 font-mono tabular-nums">{r.total_assessments}</td>
                <td className="px-3.5 py-2">{r.previous_result ? <StatusDot status={r.previous_result} /> : '—'}</td>
                <td className="px-3.5 py-2"><StatusDot status={r.latest_result || 'NOT ASSESSED'} /></td>
                <td className="px-3.5 py-2 text-[11px] text-[#5A6578]">
                  <div className="font-mono tabular-nums">{r.latest_date || '—'}</div>
                  <div className="font-mono text-[#1F4B99]">{r.latest_evidence || '—'}</div>
                </td>
                <td className="px-3.5 py-2 text-[11px] text-[#5A6578]">
                  <div>{r.latest_notes || 'Not yet tested.'}</div>
                  {r.open_exceptions_summary && (
                    <div className="mt-1 rounded border border-[#E3BEBE] bg-[#FDF3F3] px-2 py-0.5 text-[10px] font-medium text-[#6E1818]">
                      Open Exception(s): {r.open_exceptions_summary} — partial PASS scope does not close finding
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Record Manual Assessment */}
      {canAssess && data.controls.length > 0 && data.evidence.length > 0 && (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await apiRequest('/api/assessments/manual', {
                method: 'POST',
                body: JSON.stringify({
                  ...manForm,
                  assessment_date: manForm.assessment_date || null,
                  testing_start_date: manForm.testing_start_date || null,
                  testing_completion_date: manForm.testing_completion_date || null,
                }),
              });
              setManForm({...manForm, notes: '', assessment_date: '', testing_start_date: '', testing_completion_date: ''});
              setMsg({type: 'ok', text: 'Manual assessment recorded.'});
              load();
            } catch (err: any) {
              setMsg({type: 'err', text: err.message});
            }
          }}
          className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-5"
        >
          <h3 className="text-sm font-semibold text-[#0B1528]">Record Manual Assessment</h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <select value={manForm.control_id} onChange={(e) => setManForm({...manForm, control_id: Number(e.target.value)})} className={INPUT_CLS}>
              {data.controls.map((c: any) => <option key={c.id} value={c.id}>{c.control_code} — {c.title}</option>)}
            </select>
            <select value={manForm.evidence_id} onChange={(e) => setManForm({...manForm, evidence_id: Number(e.target.value)})} className={INPUT_CLS}>
              {data.evidence.map((ev: any) => <option key={ev.id} value={ev.id}>{ev.filename}</option>)}
            </select>
            <select value={manForm.result} onChange={(e) => setManForm({...manForm, result: e.target.value})} className={INPUT_CLS}>
              {['PASS', 'FAIL', 'NOT ASSESSED', 'NOT APPLICABLE'].map((r) => <option key={r}>{r}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div><label className={LABEL_CLS}>Assessment Date</label><input type="date" value={manForm.assessment_date} onChange={(e) => setManForm({...manForm, assessment_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Testing Start</label><input type="date" value={manForm.testing_start_date} onChange={(e) => setManForm({...manForm, testing_start_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Testing Completion</label><input type="date" value={manForm.testing_completion_date} onChange={(e) => setManForm({...manForm, testing_completion_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
          </div>
          <input value={manForm.notes} onChange={(e) => setManForm({...manForm, notes: e.target.value})} placeholder="Assessment notes" className={INPUT_CLS} />
          <button type="submit" className={BTN_PRIMARY}>Save Assessment</button>
        </form>
      )}

      {/* Assessment Records Table */}
      <div className="overflow-x-auto rounded-lg border border-[#E2E7F0] bg-white">
        <div className="border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0B1528]">
          Historical Assessment Ledger ({data.assessments.length} records — includes preserved historical FAIL runs)
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E2E7F0] text-[11px] uppercase text-[#5A6578]">
            <tr>
              <th className="px-3.5 py-2">ID</th>
              <th className="px-3.5 py-2">Control</th>
              <th className="px-3.5 py-2">Evidence</th>
              <th className="px-3.5 py-2">Result</th>
              <th className="px-3.5 py-2">Date</th>
              <th className="px-3.5 py-2">Notes</th>
              <th className="px-3.5 py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EDF1F7]">
            {data.assessments.map((a: any) => {
              const compRow = (data.comparison || []).find((c: any) => c.control_code === a.control_code);
              const isHistoricalFail =
                String(a.result).toUpperCase() === 'FAIL' && compRow && String(compRow.latest_result).toUpperCase() === 'PASS';
              return (
                <tr key={a.id}>
                  <td className="px-3.5 py-2 font-mono text-[#1F4B99]">#{a.id}</td>
                  <td className="px-3.5 py-2 font-mono font-semibold text-[#0B1528]">{a.control_code || a.control_id}</td>
                  <td className="px-3.5 py-2">{a.filename || `#${a.evidence_id}`}</td>
                  <td className="px-3.5 py-2">
                    <StatusDot status={a.result} />
                    {isHistoricalFail && (
                      <div className="mt-0.5 text-[10px] font-medium text-[#7C4F10]">
                        Historical FAIL (retested {compRow.latest_date})
                      </div>
                    )}
                  </td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#5A6578] tabular-nums">{a.assessment_date || '—'}</td>
                  <td className="px-3.5 py-2 text-[#5A6578]">{a.notes || '—'}</td>
                  <td className="px-3.5 py-2 text-right">
                    {canAssess && (
                      <button onClick={() => setEditAssess({...a})} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                        <Pencil className="h-3 w-3" /> Edit
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Evidence Repository Table */}
      <div className="overflow-x-auto rounded-lg border border-[#E2E7F0] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-2.5 text-[11px] text-[#5A6578]">
          <span className="font-semibold uppercase tracking-wider text-[#0B1528]">
            Evidence Repository ({data.evidence.length} SHA-256 hashed artifacts)
          </span>
          <span>SHA-256 digests are computed at upload (hashed record; runtime file re-verification is not performed).</span>
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E2E7F0] text-[11px] uppercase text-[#5A6578]">
            <tr>
              <th className="px-3.5 py-2">Code</th>
              <th className="px-3.5 py-2">Filename</th>
              <th className="px-3.5 py-2">Type</th>
              <th className="px-3.5 py-2">Asset / Control</th>
              <th className="px-3.5 py-2">SHA-256 (Hashed)</th>
              <th className="px-3.5 py-2">Next Review</th>
              <th className="px-3.5 py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EDF1F7]">
            {data.evidence.map((e: any) => (
              <tr key={e.id}>
                <td className="px-3.5 py-2 font-mono text-[#1F4B99]">{e.evidence_code || `EV-${e.id}`}</td>
                <td className="px-3.5 py-2 font-medium text-[#0B1528]">{e.filename}</td>
                <td className="px-3.5 py-2 uppercase text-[#5A6578]">{e.evidence_type}</td>
                <td className="px-3.5 py-2 text-[#5A6578]">{e.related_asset || '—'} · {e.related_control || '—'}</td>
                <td className="px-3.5 py-2 font-mono text-[11px] text-[#5A6578]">
                  {e.sha256_hash ? `SHA-256 hashed: ${String(e.sha256_hash).slice(0, 12)}...` : '—'}
                </td>
                <td className="px-3.5 py-2 font-mono text-[11px] text-[#5A6578] tabular-nums">{e.next_review_date || '—'}</td>
                <td className="px-3.5 py-2 text-right whitespace-nowrap space-x-1.5">
                  <button onClick={() => setDetailEv(e)} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                    <Eye className="h-3 w-3" /> View
                  </button>
                  {canUpload && (
                    <button onClick={() => setEditEv({...e})} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}>
                      <Pencil className="h-3 w-3" /> Edit
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* View Evidence Modal */}
      <DetailModal open={Boolean(detailEv)} title={detailEv?.filename || ''} subtitle={detailEv?.evidence_code || ''} onClose={() => setDetailEv(null)}>
        {detailEv && (
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div><div className={LABEL_CLS}>Uploaded By</div><div className="mt-1">{detailEv.uploaded_by || '—'}</div></div>
            <div><div className={LABEL_CLS}>Upload Date</div><div className="mt-1 font-mono">{detailEv.upload_date || '—'}</div></div>
            <div><div className={LABEL_CLS}>Collection Date</div><div className="mt-1 font-mono">{detailEv.collection_date || '—'}</div></div>
            <div><div className={LABEL_CLS}>Next Review Date</div><div className="mt-1 font-mono">{detailEv.next_review_date || '—'}</div></div>
            <div className="col-span-2"><div className={LABEL_CLS}>SHA-256 Digest</div><div className="mt-1 break-all font-mono text-[11px] text-[#0B1528]">{detailEv.sha256_hash || '—'}</div></div>
            <div className="col-span-2"><div className={LABEL_CLS}>Description</div><p className="mt-1">{detailEv.description || '—'}</p></div>
          </div>
        )}
      </DetailModal>

      {/* Edit Evidence Metadata Modal (SHA-256 preserved) */}
      <DetailModal open={Boolean(editEv)} title={`Edit Evidence Metadata — ${editEv?.filename || ''}`} subtitle="File bytes and SHA-256 cryptographic digest remain untouched." onClose={() => setEditEv(null)}>
        {editEv && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/api/evidence/${editEv.id}`, {
                  method: 'PUT',
                  body: JSON.stringify({
                    ...editEv,
                    asset_id: editEv.asset_id ? Number(editEv.asset_id) : null,
                    control_id: editEv.control_id ? Number(editEv.control_id) : null,
                    collection_date: editEv.collection_date || null,
                    last_review_date: editEv.last_review_date || null,
                    next_review_date: editEv.next_review_date || null,
                  }),
                });
                setEditEv(null);
                setMsg({type: 'ok', text: 'Evidence metadata updated (SHA-256 intact).'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Evidence Code</label><input value={editEv.evidence_code || ''} onChange={(e) => setEditEv({...editEv, evidence_code: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Asset</label><select value={editEv.asset_id || ''} onChange={(e) => setEditEv({...editEv, asset_id: e.target.value})} className={`mt-1 ${INPUT_CLS}`}><option value="">Unlinked</option>{data.assets.map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}</select></div>
              <div><label className={LABEL_CLS}>Control</label><select value={editEv.control_id || ''} onChange={(e) => setEditEv({...editEv, control_id: e.target.value})} className={`mt-1 ${INPUT_CLS}`}><option value="">Unlinked</option>{data.controls.map((c: any) => <option key={c.id} value={c.id}>{c.control_code} — {c.title}</option>)}</select></div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Collection Date</label><input type="date" value={editEv.collection_date || ''} onChange={(e) => setEditEv({...editEv, collection_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Last Review Date</label><input type="date" value={editEv.last_review_date || ''} onChange={(e) => setEditEv({...editEv, last_review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Next Review Date</label><input type="date" value={editEv.next_review_date || ''} onChange={(e) => setEditEv({...editEv, next_review_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div><label className={LABEL_CLS}>Description</label><textarea rows={2} value={editEv.description || ''} onChange={(e) => setEditEv({...editEv, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditEv(null)} className={BTN_SECONDARY}>Cancel</button>
              <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            </div>
          </form>
        )}
      </DetailModal>

      {/* Edit Assessment Modal */}
      <DetailModal open={Boolean(editAssess)} title={`Edit Assessment #${editAssess?.id || ''}`} onClose={() => setEditAssess(null)}>
        {editAssess && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/api/assessments/${editAssess.id}`, {
                  method: 'PUT',
                  body: JSON.stringify({
                    ...editAssess,
                    assessment_date: editAssess.assessment_date || null,
                    testing_start_date: editAssess.testing_start_date || null,
                    testing_completion_date: editAssess.testing_completion_date || null,
                  }),
                });
                setEditAssess(null);
                setMsg({type: 'ok', text: 'Assessment record updated.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Control</label><select value={editAssess.control_id} onChange={(e) => setEditAssess({...editAssess, control_id: Number(e.target.value)})} className={`mt-1 ${INPUT_CLS}`}>{data.controls.map((c: any) => <option key={c.id} value={c.id}>{c.control_code} — {c.title}</option>)}</select></div>
              <div><label className={LABEL_CLS}>Evidence</label><select value={editAssess.evidence_id} onChange={(e) => setEditAssess({...editAssess, evidence_id: Number(e.target.value)})} className={`mt-1 ${INPUT_CLS}`}>{data.evidence.map((ev: any) => <option key={ev.id} value={ev.id}>{ev.filename}</option>)}</select></div>
              <div><label className={LABEL_CLS}>Result</label><select value={editAssess.result} onChange={(e) => setEditAssess({...editAssess, result: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>{['PASS', 'FAIL', 'NOT ASSESSED', 'NOT APPLICABLE'].map((r) => <option key={r}>{r}</option>)}</select></div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Assessment Date</label><input type="date" value={editAssess.assessment_date || ''} onChange={(e) => setEditAssess({...editAssess, assessment_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Testing Start</label><input type="date" value={editAssess.testing_start_date || ''} onChange={(e) => setEditAssess({...editAssess, testing_start_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Testing Completion</label><input type="date" value={editAssess.testing_completion_date || ''} onChange={(e) => setEditAssess({...editAssess, testing_completion_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div><label className={LABEL_CLS}>Notes</label><textarea rows={2} value={editAssess.notes || ''} onChange={(e) => setEditAssess({...editAssess, notes: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditAssess(null)} className={BTN_SECONDARY}>Cancel</button>
              <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            </div>
          </form>
        )}
      </DetailModal>
    </div>
  );
}

// ===================================================================
// FINDINGS & REMEDIATION TRACKER (5x5 MATRIX)
// ===================================================================
export function FindingsRisksView({user}: {user: User}) {
  const [data, setData] = useState<any>(null);
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);
  const [form, setForm] = useState({
    title: '',
    description: '',
    control_id: 0,
    asset_id: 0,
    evidence_id: 0,
    likelihood: 3,
    impact: 3,
    owner: 'IT Security',
    discovery_date: '',
    due_date: '',
    corrective_action: '',
  });
  const [detailFinding, setDetailFinding] = useState<any | null>(null);
  const [editFinding, setEditFinding] = useState<any | null>(null);

  const load = () => {
    apiRequest('/api/findings')
      .then((d) => {
        setData(d);
        setForm((f) => ({
          ...f,
          control_id: f.control_id || d.controls[0]?.id || 0,
          asset_id: f.asset_id || d.assets[0]?.id || 0,
          evidence_id: f.evidence_id || d.evidence[0]?.id || 0,
        }));
      })
      .catch((e) => setMsg({type: 'err', text: e.message}));
  };
  useEffect(() => {
    load();
  }, []);

  if (!data) return <LoadingState label="Loading Findings & Risk Matrix..." />;
  const canManage = user.permissions.includes('finding.manage');
  const th = data.thresholds;

  const cellColor = (score: number) => {
    if (score >= th.critical) return 'bg-[#FDF3F3] border-[#E3BEBE] text-[#6E1818]';
    if (score >= th.high) return 'bg-[#FBF6EC] border-[#E3C796] text-[#7C4F10]';
    if (score >= th.medium) return 'bg-[#FAF6EB] border-[#DFCFA9] text-[#163673]';
    return 'bg-[#EEF5F1] border-[#B8D0C3] text-[#175237]';
  };

  return (
    <div className="space-y-6">
      <WorkspacePageIntro
        title="Findings & Gaps"
        subtitle={`Thresholds: Medium >=${th.medium}, High >=${th.high}, Critical >=${th.critical}`}
      />
      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      <div className="rounded-lg border border-[#E2E7F0] bg-white p-5">
        <h3 className="text-sm font-semibold text-[#0B1528]">5×5 Finding Risk Distribution</h3>
        <div className="mt-3 grid grid-cols-6 gap-1.5 text-center text-xs">
          <div className="py-2 text-[11px] font-semibold text-[#5A6578]">Lik \ Imp</div>
          {[1, 2, 3, 4, 5].map((i) => <div key={i} className="py-2 text-[11px] font-semibold text-[#0B1528]">Impact {i}</div>)}
          {[5, 4, 3, 2, 1].map((l) => (
            <Fragment key={l}>
              <div className="flex items-center justify-center text-[11px] font-semibold text-[#0B1528]">Lik {l}</div>
              {[1, 2, 3, 4, 5].map((i) => {
                const sc = l * i;
                const cnt = data.findings.filter((f: any) => Number(f.likelihood) === l && Number(f.impact) === i).length;
                return (
                  <div key={`${l}-${i}`} className={`rounded border py-2.5 font-mono text-xs font-semibold tabular-nums ${cellColor(sc)}`}>
                    {sc}{cnt > 0 ? ` (${cnt})` : ''}
                  </div>
                );
              })}
            </Fragment>
          ))}
        </div>
      </div>

      {canManage && data.controls.length > 0 && data.assets.length > 0 && data.evidence.length > 0 && (
        <form
          onSubmit={async (e: FormEvent) => {
            e.preventDefault();
            try {
              await apiRequest('/api/findings', {
                method: 'POST',
                body: JSON.stringify({
                  ...form,
                  discovery_date: form.discovery_date || null,
                  due_date: form.due_date || null,
                }),
              });
              setForm({...form, title: '', description: '', corrective_action: '', discovery_date: '', due_date: ''});
              setMsg({type: 'ok', text: 'Verified finding registered.'});
              load();
            } catch (err: any) {
              setMsg({type: 'err', text: err.message});
            }
          }}
          className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-5"
        >
          <h3 className="text-sm font-semibold text-[#0B1528]">Register Verified Finding</h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input required value={form.title} onChange={(e) => setForm({...form, title: e.target.value})} placeholder="Finding title*" className={INPUT_CLS} />
            <input required value={form.owner} onChange={(e) => setForm({...form, owner: e.target.value})} placeholder="Responsible owner*" className={INPUT_CLS} />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <select value={form.control_id} onChange={(e) => setForm({...form, control_id: Number(e.target.value)})} className={INPUT_CLS}>{data.controls.map((c: any) => <option key={c.id} value={c.id}>{c.control_code} — {c.title}</option>)}</select>
            <select value={form.asset_id} onChange={(e) => setForm({...form, asset_id: Number(e.target.value)})} className={INPUT_CLS}>{data.assets.map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}</select>
            <select value={form.evidence_id} onChange={(e) => setForm({...form, evidence_id: Number(e.target.value)})} className={INPUT_CLS}>{data.evidence.map((ev: any) => <option key={ev.id} value={ev.id}>{ev.filename}</option>)}</select>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-5">
            <div><label className={LABEL_CLS}>Likelihood: {form.likelihood}</label><input type="range" min={1} max={5} value={form.likelihood} onChange={(e) => setForm({...form, likelihood: Number(e.target.value)})} className="mt-2 w-full accent-[#0B1528]" /></div>
            <div><label className={LABEL_CLS}>Impact: {form.impact}</label><input type="range" min={1} max={5} value={form.impact} onChange={(e) => setForm({...form, impact: Number(e.target.value)})} className="mt-2 w-full accent-[#0B1528]" /></div>
            <div><label className={LABEL_CLS}>Discovery Date</label><input type="date" value={form.discovery_date} onChange={(e) => setForm({...form, discovery_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Due Date</label><input type="date" value={form.due_date} onChange={(e) => setForm({...form, due_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="flex items-end font-mono text-sm font-semibold text-[#0B1528] tabular-nums">Score: {form.likelihood * form.impact}/25</div>
          </div>
          <input value={form.corrective_action} onChange={(e) => setForm({...form, corrective_action: e.target.value})} placeholder="Planned corrective action" className={INPUT_CLS} />
          <button type="submit" className={BTN_PRIMARY}>Save Finding</button>
        </form>
      )}

      <div className="rounded-lg border border-[#E6D9BD] bg-[#FCF9F1] px-4 py-3 text-xs text-[#6D5422]">
        <strong className="text-[#0B1528]">Partial Control Assessment Outcomes:</strong>{' '}
        A <span className="font-semibold text-[#175237]">PASS</span> result on a control applies only to its tested
        scope and never automatically closes unresolved findings. <strong>FND-002</strong> remains{' '}
        <strong>Open</strong> despite <span className="font-mono">IA-AC-04</span> PASS (standard checker/admin
        separation tested; Batch Queue maker-checker gap unresolved), and <strong>FND-003</strong> remains{' '}
        <strong>In Remediation</strong> despite <span className="font-mono">IA-DP-01</span> PASS (restricted data
        controls tested; monthly beneficiary export recertification incomplete).
      </div>

      <div className="overflow-x-auto rounded-lg border border-[#E2E7F0] bg-white">
        <div className="border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0B1528]">
          Findings Ledger ({data.findings.length})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E2E7F0] text-[11px] uppercase text-[#5A6578]">
            <tr>
              <th className="px-3.5 py-2">Code</th>
              <th className="px-3.5 py-2">Title</th>
              <th className="px-3.5 py-2">Control / Latest Test</th>
              <th className="px-3.5 py-2">Score</th>
              <th className="px-3.5 py-2">Owner</th>
              <th className="px-3.5 py-2">Due Date</th>
              <th className="px-3.5 py-2">Status</th>
              <th className="px-3.5 py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EDF1F7]">
            {data.findings.map((f: any) => (
              <tr key={f.id}>
                <td className="px-3.5 py-2 font-mono text-[#1F4B99]">{f.finding_code || `FND-${f.id}`}</td>
                <td className="px-3.5 py-2">
                  <div className="font-semibold text-[#0B1528]">{f.title}</div>
                  {f.status !== 'Closed' && f.latest_control_result === 'PASS' && (
                    <div className="mt-0.5 text-[10px] font-medium text-[#7C4F10]">
                      Control {f.control_code} latest test PASS ({f.latest_control_assessment_date}) covers partial scope only — exception remains {f.status}.
                    </div>
                  )}
                </td>
                <td className="px-3.5 py-2 text-[#5A6578]">
                  <div>{f.control_code} · {f.asset}</div>
                  {f.latest_control_result && (
                    <div className="mt-0.5"><StatusDot status={f.latest_control_result} /></div>
                  )}
                </td>
                <td className="px-3.5 py-2 font-mono tabular-nums">{f.likelihood}×{f.impact} = <strong>{f.risk_score}</strong> ({f.risk_level_computed})</td>
                <td className="px-3.5 py-2">{f.owner}</td>
                <td className="px-3.5 py-2 font-mono text-[11px] text-[#5A6578] tabular-nums">{f.due_date || '—'}</td>
                <td className="px-3.5 py-2"><StatusDot status={f.status} /></td>
                <td className="px-3.5 py-2 text-right whitespace-nowrap space-x-1.5">
                  <button onClick={() => setDetailFinding(f)} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}><Eye className="h-3 w-3" /> View</button>
                  {canManage && <button onClick={() => setEditFinding({...f})} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}><Pencil className="h-3 w-3" /> Edit</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <DetailModal open={Boolean(detailFinding)} title={detailFinding?.title || ''} subtitle={detailFinding?.finding_code || ''} onClose={() => setDetailFinding(null)}>
        {detailFinding && (
          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
            <div><div className={LABEL_CLS}>Status</div><div className="mt-1"><StatusDot status={detailFinding.status} /></div></div>
            <div><div className={LABEL_CLS}>Risk Score</div><div className="mt-1 font-mono font-semibold">{detailFinding.risk_score}/25 ({detailFinding.risk_level_computed})</div></div>
            <div><div className={LABEL_CLS}>Owner</div><div className="mt-1">{detailFinding.owner}</div></div>
            <div><div className={LABEL_CLS}>Discovery Date</div><div className="mt-1 font-mono">{detailFinding.discovery_date || '—'}</div></div>
            <div><div className={LABEL_CLS}>Due Date</div><div className="mt-1 font-mono">{detailFinding.due_date || '—'}</div></div>
            <div><div className={LABEL_CLS}>Closure Date</div><div className="mt-1 font-mono">{detailFinding.closure_date || '—'}</div></div>
            {detailFinding.latest_control_result && (
              <div className="col-span-full rounded border border-[#E6D9BD] bg-[#FCF9F1] p-2.5 text-[11px] text-[#6D5422]">
                <strong>Related Control Check ({detailFinding.control_code}):</strong>{' '}
                {detailFinding.latest_control_result} on {detailFinding.latest_control_assessment_date || '—'}.{' '}
                {detailFinding.latest_control_assessment_notes || ''}
                {detailFinding.status !== 'Closed' && (
                  <span>
                    {' '}
                    Because this assessment tested a narrower scope, finding {detailFinding.finding_code} remains{' '}
                    <strong>{detailFinding.status}</strong> until full remediation &amp; authorized retest closure.
                  </span>
                )}
              </div>
            )}
            <div className="col-span-full"><div className={LABEL_CLS}>Description</div><p className="mt-1">{detailFinding.description || '—'}</p></div>
            <div className="col-span-full"><div className={LABEL_CLS}>Corrective Action Plan</div><p className="mt-1">{detailFinding.corrective_action || '—'}</p></div>
          </div>
        )}
      </DetailModal>

      <DetailModal open={Boolean(editFinding)} title={`Edit Finding ${editFinding?.finding_code || ''}`} onClose={() => setEditFinding(null)}>
        {editFinding && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/api/findings/${editFinding.id}`, {
                  method: 'PUT',
                  body: JSON.stringify({
                    ...editFinding,
                    discovery_date: editFinding.discovery_date || null,
                    due_date: editFinding.due_date || null,
                    closure_date: editFinding.closure_date || null,
                  }),
                });
                setEditFinding(null);
                setMsg({type: 'ok', text: 'Finding updated.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div><label className={LABEL_CLS}>Title*</label><input required value={editFinding.title || ''} onChange={(e) => setEditFinding({...editFinding, title: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Owner*</label><input required value={editFinding.owner || ''} onChange={(e) => setEditFinding({...editFinding, owner: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Likelihood (1-5)</label><input type="number" min={1} max={5} value={editFinding.likelihood} onChange={(e) => setEditFinding({...editFinding, likelihood: Number(e.target.value)})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Impact (1-5)</label><input type="number" min={1} max={5} value={editFinding.impact} onChange={(e) => setEditFinding({...editFinding, impact: Number(e.target.value)})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Status</label><select value={editFinding.status || 'Open'} onChange={(e) => setEditFinding({...editFinding, status: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>{['Open', 'In Remediation', 'Closed'].map((s) => <option key={s}>{s}</option>)}</select></div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Discovery Date</label><input type="date" value={editFinding.discovery_date || ''} onChange={(e) => setEditFinding({...editFinding, discovery_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Due Date</label><input type="date" value={editFinding.due_date || ''} onChange={(e) => setEditFinding({...editFinding, due_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Closure Date</label><input type="date" value={editFinding.closure_date || ''} onChange={(e) => setEditFinding({...editFinding, closure_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div><label className={LABEL_CLS}>Corrective Action</label><textarea rows={2} value={editFinding.corrective_action || ''} onChange={(e) => setEditFinding({...editFinding, corrective_action: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditFinding(null)} className={BTN_SECONDARY}>Cancel</button>
              <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            </div>
          </form>
        )}
      </DetailModal>
    </div>
  );
}

// ===================================================================
// MONITORING & INCIDENTS
// ===================================================================
export function MonitoringIncidentsView({user}: {user: User}) {
  const [data, setData] = useState<any>(null);
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);
  const [form, setForm] = useState({
    incident_code: 'IR-002',
    title: '',
    severity: 'Medium',
    status: 'Open',
    asset_id: 0,
    evidence_id: 0,
    assigned_owner: 'IT Security',
    description: '',
    response_actions: '',
    incident_date: '',
    detection_date: '',
  });
  const [selIncId, setSelIncId] = useState<number>(0);
  const [tlStatus, setTlStatus] = useState('Investigating');
  const [tlAction, setTlAction] = useState('');
  const [editInc, setEditInc] = useState<any | null>(null);

  const load = () => {
    apiRequest('/api/incidents')
      .then((d) => {
        setData(d);
        setForm((f) => ({...f, asset_id: f.asset_id || d.assets[0]?.id || 0, evidence_id: f.evidence_id || d.evidence[0]?.id || 0}));
        if (d.incidents?.length && !selIncId) setSelIncId(d.incidents[0].id);
      })
      .catch((e) => setMsg({type: 'err', text: e.message}));
  };
  useEffect(() => {
    load();
  }, []);

  if (!data) return <LoadingState label="Loading Incident Monitoring..." />;
  const canManage = user.permissions.includes('incident.manage');
  const timelines = data.timelines.filter((t: any) => t.incident_id === selIncId);

  return (
    <div className="space-y-6">
      <WorkspacePageIntro
        title="Monitoring & Incidents"
      />
      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />

      {canManage && data.assets.length > 0 && data.evidence.length > 0 && (
        <form
          onSubmit={async (e: FormEvent) => {
            e.preventDefault();
            try {
              await apiRequest('/api/incidents', {
                method: 'POST',
                body: JSON.stringify({
                  ...form,
                  incident_date: form.incident_date || null,
                  detection_date: form.detection_date || null,
                }),
              });
              setForm({...form, title: '', description: '', response_actions: '', incident_date: '', detection_date: ''});
              setMsg({type: 'ok', text: 'Security incident logged.'});
              load();
            } catch (err: any) {
              setMsg({type: 'err', text: err.message});
            }
          }}
          className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-5"
        >
          <h3 className="text-sm font-semibold text-[#0B1528]">Create Security Incident</h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <input required value={form.incident_code} onChange={(e) => setForm({...form, incident_code: e.target.value})} placeholder="Incident Code" className={INPUT_CLS} />
            <select value={form.severity} onChange={(e) => setForm({...form, severity: e.target.value})} className={INPUT_CLS}>{['Low', 'Medium', 'High', 'Critical'].map((s) => <option key={s}>{s}</option>)}</select>
            <select value={form.status} onChange={(e) => setForm({...form, status: e.target.value})} className={INPUT_CLS}>{['Open', 'Investigating', 'Contained', 'Resolved', 'Closed'].map((s) => <option key={s}>{s}</option>)}</select>
            <input value={form.assigned_owner} onChange={(e) => setForm({...form, assigned_owner: e.target.value})} placeholder="Assigned owner" className={INPUT_CLS} />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <input required value={form.title} onChange={(e) => setForm({...form, title: e.target.value})} placeholder="Incident title*" className={INPUT_CLS} />
            <select value={form.asset_id} onChange={(e) => setForm({...form, asset_id: Number(e.target.value)})} className={INPUT_CLS}>{data.assets.map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}</select>
            <select value={form.evidence_id} onChange={(e) => setForm({...form, evidence_id: Number(e.target.value)})} className={INPUT_CLS}>{data.evidence.map((ev: any) => <option key={ev.id} value={ev.id}>{ev.filename}</option>)}</select>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div><label className={LABEL_CLS}>Incident Date</label><input type="date" value={form.incident_date} onChange={(e) => setForm({...form, incident_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Detection Date</label><input type="date" value={form.detection_date} onChange={(e) => setForm({...form, detection_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
          </div>
          <textarea rows={2} value={form.description} onChange={(e) => setForm({...form, description: e.target.value})} placeholder="Description & initial indicators" className={INPUT_CLS} />
          <button type="submit" className={BTN_PRIMARY}>Create Incident</button>
        </form>
      )}

      <div className="overflow-x-auto rounded-lg border border-[#E2E7F0] bg-white">
        <div className="border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0B1528]">
          Incident Register ({data.incidents.length})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E2E7F0] text-[11px] uppercase text-[#5A6578]">
            <tr>
              <th className="px-3.5 py-2">Code</th>
              <th className="px-3.5 py-2">Title</th>
              <th className="px-3.5 py-2">Severity</th>
              <th className="px-3.5 py-2">Status</th>
              <th className="px-3.5 py-2">Asset</th>
              <th className="px-3.5 py-2">Detected</th>
              <th className="px-3.5 py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EDF1F7]">
            {data.incidents.map((i: any) => (
              <tr key={i.id} onClick={() => setSelIncId(i.id)} className={`cursor-pointer ${selIncId === i.id ? 'bg-[#F8FAFC]' : 'hover:bg-[#F8FAFC]/60'}`}>
                <td className="px-3.5 py-2 font-mono font-semibold text-[#1F4B99]">{i.incident_code}</td>
                <td className="px-3.5 py-2 font-medium text-[#0B1528]">{i.title}</td>
                <td className="px-3.5 py-2"><StatusDot status={i.severity} /></td>
                <td className="px-3.5 py-2"><StatusDot status={i.status} /></td>
                <td className="px-3.5 py-2 text-[#5A6578]">{i.affected_asset}</td>
                <td className="px-3.5 py-2 font-mono text-[11px] text-[#5A6578] tabular-nums">{i.detection_date || '—'}</td>
                <td className="px-3.5 py-2 text-right">
                  {canManage && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setEditInc({...i});
                      }}
                      className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}
                    >
                      <Pencil className="h-3 w-3" /> Edit
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {data.incidents.length > 0 && (
        <div className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-5">
          <h3 className="text-sm font-semibold text-[#0B1528]">Incident Timeline (Incident #{selIncId})</h3>
          {canManage && (
            <form
              onSubmit={async (e: FormEvent) => {
                e.preventDefault();
                try {
                  await apiRequest(`/api/incidents/${selIncId}/timeline`, {
                    method: 'POST',
                    body: JSON.stringify({new_status: tlStatus, timeline_action: tlAction}),
                  });
                  setTlAction('');
                  setMsg({type: 'ok', text: 'Timeline updated.'});
                  load();
                } catch (err: any) {
                  setMsg({type: 'err', text: err.message});
                }
              }}
              className="flex flex-wrap gap-2"
            >
              <select value={tlStatus} onChange={(e) => setTlStatus(e.target.value)} className="rounded-md border border-[#D2DAE6] px-3 py-1.5 text-xs">
                {['Open', 'Investigating', 'Contained', 'Resolved', 'Closed'].map((s) => <option key={s}>{s}</option>)}
              </select>
              <input required value={tlAction} onChange={(e) => setTlAction(e.target.value)} placeholder="Analyst action / timeline note*" className={`min-w-[220px] flex-1 ${INPUT_CLS}`} />
              <button type="submit" className={BTN_PRIMARY}>Add Timeline Event</button>
            </form>
          )}
          <div className="divide-y divide-[#EDF1F7] text-xs">
            {timelines.length === 0 ? (
              <p className="py-2 text-[#5A6578]">No timeline events logged yet.</p>
            ) : (
              timelines.map((t: any) => (
                <div key={t.id} className="py-2">
                  <span className="font-mono text-[11px] text-[#5A6578] tabular-nums">{t.event_time}</span> ·{' '}
                  <strong className="text-[#0B1528]">{t.actor_username || 'Analyst'}</strong>{' '}
                  {t.status_after ? `[${t.status_after}]` : ''}: {t.action}
                </div>
              ))
            )}
          </div>
        </div>
      )}

      <DetailModal open={Boolean(editInc)} title={`Edit Incident ${editInc?.incident_code || ''}`} onClose={() => setEditInc(null)}>
        {editInc && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/api/incidents/${editInc.id}`, {
                  method: 'PUT',
                  body: JSON.stringify({
                    ...editInc,
                    incident_date: editInc.incident_date || null,
                    detection_date: editInc.detection_date || null,
                    resolution_date: editInc.resolution_date || null,
                    closure_date: editInc.closure_date || null,
                  }),
                });
                setEditInc(null);
                setMsg({type: 'ok', text: 'Incident updated.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Code*</label><input required value={editInc.incident_code || ''} onChange={(e) => setEditInc({...editInc, incident_code: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Severity</label><select value={editInc.severity} onChange={(e) => setEditInc({...editInc, severity: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>{['Low', 'Medium', 'High', 'Critical'].map((s) => <option key={s}>{s}</option>)}</select></div>
              <div><label className={LABEL_CLS}>Status</label><select value={editInc.status} onChange={(e) => setEditInc({...editInc, status: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>{['Open', 'Investigating', 'Contained', 'Resolved', 'Closed'].map((s) => <option key={s}>{s}</option>)}</select></div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div><label className={LABEL_CLS}>Title*</label><input required value={editInc.title || ''} onChange={(e) => setEditInc({...editInc, title: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Assigned Owner</label><input value={editInc.assigned_owner || ''} onChange={(e) => setEditInc({...editInc, assigned_owner: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div><label className={LABEL_CLS}>Incident Date</label><input type="date" value={editInc.incident_date || ''} onChange={(e) => setEditInc({...editInc, incident_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Detection Date</label><input type="date" value={editInc.detection_date || ''} onChange={(e) => setEditInc({...editInc, detection_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Resolution Date</label><input type="date" value={editInc.resolution_date || ''} onChange={(e) => setEditInc({...editInc, resolution_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Closure Date</label><input type="date" value={editInc.closure_date || ''} onChange={(e) => setEditInc({...editInc, closure_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div><label className={LABEL_CLS}>Description</label><textarea rows={2} value={editInc.description || ''} onChange={(e) => setEditInc({...editInc, description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div><label className={LABEL_CLS}>Response Actions</label><textarea rows={2} value={editInc.response_actions || ''} onChange={(e) => setEditInc({...editInc, response_actions: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditInc(null)} className={BTN_SECONDARY}>Cancel</button>
              <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            </div>
          </form>
        )}
      </DetailModal>
    </div>
  );
}

// ===================================================================
// REMEDIATION & RETESTING WORKFLOW
// ===================================================================
export function RemediationRetestingView({user}: {user: User}) {
  const [data, setData] = useState<any>(null);
  const [msg, setMsg] = useState<{type: 'ok' | 'err'; text: string} | null>(null);
  const [caForm, setCaForm] = useState({
    finding_id: 0,
    action_description: '',
    status: 'Planned',
    assigned_to: 'IT Security',
    assigned_date: '',
    due_date: '',
    completion_date: '',
    progress_notes: '',
  });
  const [rtForm, setRtForm] = useState({
    finding_id: 0,
    result: 'PASS',
    evidence_id: 0,
    retest_date: '',
    next_retest_date: '',
    notes: '',
    authorize_closure: false,
  });
  const [editCa, setEditCa] = useState<any | null>(null);
  const [editRt, setEditRt] = useState<any | null>(null);

  const load = () => {
    apiRequest('/api/remediation')
      .then((d) => {
        setData(d);
        setCaForm((f) => ({...f, finding_id: f.finding_id || d.findings[0]?.id || 0}));
        setRtForm((f) => ({...f, finding_id: f.finding_id || d.findings[0]?.id || 0, evidence_id: f.evidence_id || d.evidence[0]?.id || 0}));
      })
      .catch((e) => setMsg({type: 'err', text: e.message}));
  };
  useEffect(() => {
    load();
  }, []);

  if (!data) return <LoadingState label="Loading Remediation & Retesting..." />;
  const canRemediate = user.permissions.includes('remediation.manage');
  const canClose = user.permissions.includes('finding.close');
  const today = new Date().toISOString().slice(0, 10);
  const overdue = data.findings.filter((f: any) => String(f.status).toUpperCase() === 'OPEN' && f.due_date && f.due_date < today);

  return (
    <div className="space-y-6">
      <WorkspacePageIntro
        title="Remediation & Retesting"
      />
      <FeedbackBanner msg={msg} onDismiss={() => setMsg(null)} />
      {overdue.length > 0 && (
        <div className="rounded-md border border-[#E3BEBE] bg-[#FDF3F3] px-4 py-2.5 text-xs font-medium text-[#6E1818]">
          {overdue.length} Open Finding(s) have passed their remediation due date.
        </div>
      )}

      {canRemediate && data.findings.length > 0 && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <form
            onSubmit={async (e: FormEvent) => {
              e.preventDefault();
              try {
                await apiRequest('/api/corrective-actions', {
                  method: 'POST',
                  body: JSON.stringify({
                    ...caForm,
                    assigned_date: caForm.assigned_date || null,
                    due_date: caForm.due_date || null,
                    completion_date: caForm.completion_date || null,
                  }),
                });
                setCaForm({...caForm, action_description: '', progress_notes: '', assigned_date: '', due_date: '', completion_date: ''});
                setMsg({type: 'ok', text: 'Corrective action recorded.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-5"
          >
            <h3 className="text-sm font-semibold text-[#0B1528]">1. Assign Corrective Action</h3>
            <select value={caForm.finding_id} onChange={(e) => setCaForm({...caForm, finding_id: Number(e.target.value)})} className={INPUT_CLS}>
              {data.findings.map((f: any) => <option key={f.id} value={f.id}>#{f.id} — {f.title} ({f.status})</option>)}
            </select>
            <textarea required rows={2} value={caForm.action_description} onChange={(e) => setCaForm({...caForm, action_description: e.target.value})} placeholder="Corrective action plan*" className={INPUT_CLS} />
            <div className="grid grid-cols-3 gap-2">
              <input value={caForm.assigned_to} onChange={(e) => setCaForm({...caForm, assigned_to: e.target.value})} placeholder="Assignee" className={INPUT_CLS} />
              <input type="date" value={caForm.due_date} onChange={(e) => setCaForm({...caForm, due_date: e.target.value})} title="Due date" className={INPUT_CLS} />
              <select value={caForm.status} onChange={(e) => setCaForm({...caForm, status: e.target.value})} className={INPUT_CLS}>{['Planned', 'In Progress', 'Completed'].map((s) => <option key={s}>{s}</option>)}</select>
            </div>
            <button type="submit" className={BTN_PRIMARY}>Save Corrective Action</button>
          </form>

          {data.evidence.length > 0 && (
            <form
              onSubmit={async (e: FormEvent) => {
                e.preventDefault();
                try {
                  const r = await apiRequest('/api/retests', {
                    method: 'POST',
                    body: JSON.stringify({
                      ...rtForm,
                      retest_date: rtForm.retest_date || null,
                      next_retest_date: rtForm.next_retest_date || null,
                    }),
                  });
                  setRtForm({...rtForm, notes: '', retest_date: '', next_retest_date: ''});
                  setMsg({type: 'ok', text: `Retest recorded (${r.review_status}). Finding: ${r.finding_status}`});
                  load();
                } catch (err: any) {
                  setMsg({type: 'err', text: err.message});
                }
              }}
              className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-5"
            >
              <h3 className="text-sm font-semibold text-[#0B1528]">2. Record Retest &amp; Closure Authorization</h3>
              <select value={rtForm.finding_id} onChange={(e) => setRtForm({...rtForm, finding_id: Number(e.target.value)})} className={INPUT_CLS}>
                {data.findings.map((f: any) => <option key={f.id} value={f.id}>#{f.id} — {f.title} ({f.status})</option>)}
              </select>
              <div className="grid grid-cols-2 gap-2">
                <select value={rtForm.result} onChange={(e) => setRtForm({...rtForm, result: e.target.value})} className={INPUT_CLS}><option value="PASS">PASS</option><option value="FAIL">FAIL</option></select>
                <select value={rtForm.evidence_id} onChange={(e) => setRtForm({...rtForm, evidence_id: Number(e.target.value)})} className={INPUT_CLS}>{data.evidence.map((ev: any) => <option key={ev.id} value={ev.id}>{ev.filename}</option>)}</select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div><label className={LABEL_CLS}>Retest Date</label><input type="date" value={rtForm.retest_date} onChange={(e) => setRtForm({...rtForm, retest_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
                <div><label className={LABEL_CLS}>Next Retest Date</label><input type="date" value={rtForm.next_retest_date} onChange={(e) => setRtForm({...rtForm, next_retest_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              </div>
              <textarea rows={2} value={rtForm.notes} onChange={(e) => setRtForm({...rtForm, notes: e.target.value})} placeholder="Verification notes" className={INPUT_CLS} />
              {canClose && (
                <label className="flex items-center gap-2 text-xs font-medium text-[#161B26]">
                  <input type="checkbox" checked={rtForm.authorize_closure} onChange={(e) => setRtForm({...rtForm, authorize_closure: e.target.checked})} />
                  Authorize Finding Closure (if PASS)
                </label>
              )}
              <button type="submit" className={BTN_CHAMPAGNE}>Save Retest Result</button>
            </form>
          )}
        </div>
      )}

      {/* Corrective Actions Table */}
      <div className="overflow-x-auto rounded-lg border border-[#E2E7F0] bg-white">
        <div className="border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0B1528]">
          Corrective Actions ({data.actions.length})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E2E7F0] text-[11px] uppercase text-[#5A6578]">
            <tr>
              <th className="px-3.5 py-2">Finding</th>
              <th className="px-3.5 py-2">Action Plan</th>
              <th className="px-3.5 py-2">Assignee</th>
              <th className="px-3.5 py-2">Due Date</th>
              <th className="px-3.5 py-2">Status</th>
              <th className="px-3.5 py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EDF1F7]">
            {data.actions.map((a: any) => (
              <tr key={a.id}>
                <td className="px-3.5 py-2 font-medium text-[#0B1528]">{a.finding}</td>
                <td className="px-3.5 py-2">{a.action_description}</td>
                <td className="px-3.5 py-2 text-[#5A6578]">{a.assigned_to || '—'}</td>
                <td className="px-3.5 py-2 font-mono text-[11px] text-[#5A6578] tabular-nums">{a.due_date || '—'}</td>
                <td className="px-3.5 py-2"><StatusDot status={a.status} /></td>
                <td className="px-3.5 py-2 text-right whitespace-nowrap space-x-1.5">
                  {canRemediate && (
                    <button onClick={() => setEditCa({...a})} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}><Pencil className="h-3 w-3" /> Edit</button>
                  )}
                  {canRemediate && a.status !== 'Completed' && (
                    <button
                      onClick={async () => {
                        await apiRequest(`/api/corrective-actions/${a.id}`, {method: 'PUT', body: JSON.stringify({status: 'Completed'})});
                        load();
                      }}
                      className={`${BTN_PRIMARY} px-2 py-1 text-[11px]`}
                    >
                      Mark Completed
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Retests Table */}
      <div className="overflow-x-auto rounded-lg border border-[#E2E7F0] bg-white">
        <div className="border-b border-[#E2E7F0] bg-[#F8FAFC] px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#0B1528]">
          Verification Retests ({data.retests.length})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E2E7F0] text-[11px] uppercase text-[#5A6578]">
            <tr>
              <th className="px-3.5 py-2">Finding</th>
              <th className="px-3.5 py-2">Evidence</th>
              <th className="px-3.5 py-2">Result</th>
              <th className="px-3.5 py-2">Retest Date</th>
              <th className="px-3.5 py-2">Next Retest</th>
              <th className="px-3.5 py-2 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EDF1F7]">
            {data.retests.map((r: any) => (
              <tr key={r.id}>
                <td className="px-3.5 py-2 font-medium text-[#0B1528]">{r.finding}</td>
                <td className="px-3.5 py-2 text-[#5A6578]">{r.evidence || '—'}</td>
                <td className="px-3.5 py-2"><StatusDot status={r.result} /></td>
                <td className="px-3.5 py-2 font-mono text-[11px] tabular-nums">{r.retest_date || '—'}</td>
                <td className="px-3.5 py-2 font-mono text-[11px] tabular-nums">{r.next_retest_date || '—'}</td>
                <td className="px-3.5 py-2 text-right">
                  {canRemediate && (
                    <button onClick={() => setEditRt({...r})} className={`${BTN_SECONDARY} px-2 py-1 text-[11px]`}><Pencil className="h-3 w-3" /> Edit</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Edit Corrective Action Modal */}
      <DetailModal open={Boolean(editCa)} title={`Edit Corrective Action #${editCa?.id || ''}`} onClose={() => setEditCa(null)}>
        {editCa && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/api/corrective-actions/${editCa.id}`, {
                  method: 'PUT',
                  body: JSON.stringify({
                    ...editCa,
                    assigned_date: editCa.assigned_date || null,
                    due_date: editCa.due_date || null,
                    completion_date: editCa.completion_date || null,
                  }),
                });
                setEditCa(null);
                setMsg({type: 'ok', text: 'Corrective action updated.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3"
          >
            <div><label className={LABEL_CLS}>Action Description*</label><textarea required rows={2} value={editCa.action_description || ''} onChange={(e) => setEditCa({...editCa, action_description: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div><label className={LABEL_CLS}>Assigned To</label><input value={editCa.assigned_to || ''} onChange={(e) => setEditCa({...editCa, assigned_to: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Status</label><select value={editCa.status} onChange={(e) => setEditCa({...editCa, status: e.target.value})} className={`mt-1 ${INPUT_CLS}`}>{['Planned', 'In Progress', 'Completed'].map((s) => <option key={s}>{s}</option>)}</select></div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className={LABEL_CLS}>Assigned Date</label><input type="date" value={editCa.assigned_date || ''} onChange={(e) => setEditCa({...editCa, assigned_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Due Date</label><input type="date" value={editCa.due_date || ''} onChange={(e) => setEditCa({...editCa, due_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Completion Date</label><input type="date" value={editCa.completion_date || ''} onChange={(e) => setEditCa({...editCa, completion_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div><label className={LABEL_CLS}>Progress Notes</label><textarea rows={2} value={editCa.progress_notes || ''} onChange={(e) => setEditCa({...editCa, progress_notes: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditCa(null)} className={BTN_SECONDARY}>Cancel</button>
              <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            </div>
          </form>
        )}
      </DetailModal>

      {/* Edit Retest Modal */}
      <DetailModal open={Boolean(editRt)} title={`Edit Retest #${editRt?.id || ''}`} onClose={() => setEditRt(null)}>
        {editRt && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/api/retests/${editRt.id}`, {
                  method: 'PUT',
                  body: JSON.stringify({
                    ...editRt,
                    retest_date: editRt.retest_date || null,
                    next_retest_date: editRt.next_retest_date || null,
                  }),
                });
                setEditRt(null);
                setMsg({type: 'ok', text: 'Retest record updated.'});
                load();
              } catch (err: any) {
                setMsg({type: 'err', text: err.message});
              }
            }}
            className="space-y-3"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div><label className={LABEL_CLS}>Result</label><select value={editRt.result} onChange={(e) => setEditRt({...editRt, result: e.target.value})} className={`mt-1 ${INPUT_CLS}`}><option value="PASS">PASS</option><option value="FAIL">FAIL</option></select></div>
              <div><label className={LABEL_CLS}>Evidence</label><select value={editRt.evidence_id} onChange={(e) => setEditRt({...editRt, evidence_id: Number(e.target.value)})} className={`mt-1 ${INPUT_CLS}`}>{data.evidence.map((ev: any) => <option key={ev.id} value={ev.id}>{ev.filename}</option>)}</select></div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div><label className={LABEL_CLS}>Retest Date</label><input type="date" value={editRt.retest_date || ''} onChange={(e) => setEditRt({...editRt, retest_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
              <div><label className={LABEL_CLS}>Next Retest Date</label><input type="date" value={editRt.next_retest_date || ''} onChange={(e) => setEditRt({...editRt, next_retest_date: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            </div>
            <div><label className={LABEL_CLS}>Notes</label><textarea rows={2} value={editRt.notes || ''} onChange={(e) => setEditRt({...editRt, notes: e.target.value})} className={`mt-1 ${INPUT_CLS}`} /></div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditRt(null)} className={BTN_SECONDARY}>Cancel</button>
              <button type="submit" className={BTN_PRIMARY}>Save Changes</button>
            </div>
          </form>
        )}
      </DetailModal>
    </div>
  );
}
