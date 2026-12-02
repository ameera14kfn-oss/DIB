import {useState, type FormEvent} from 'react';
import {AlertTriangle, CheckCircle2, FileText, Lock, ShieldCheck, UserPlus} from 'lucide-react';
import {apiRequest, setAuthToken} from '../api';
import type {Policy, User} from '../types';
import {BTN_PRIMARY, BTN_SECONDARY, INPUT_CLS, LABEL_CLS, StatusDot} from './WorkspaceUI';

interface AuthGateProps {
  hasAdmin: boolean;
  departments: {id: number; name: string}[];
  mandatoryPolicyCount: number;
  pendingUser: User | null;
  pendingPolicies: Policy[];
  pendingToken: string | null;
  onAuthenticated: (user: User, token: string) => void;
  onRequirePolicyAck: (user: User, policies: Policy[], pendingToken: string) => void;
  onCancelPending: () => void;
}

export function PolicyDocumentCard({policy}: {policy: Partial<Policy>}) {
  const nextRev = policy.next_review_date || policy.review_date;
  const dateMismatch = Boolean(policy.effective_date && nextRev && nextRev < policy.effective_date);
  return (
    <div className="rounded-lg border border-[#E2E7F0] bg-white">
      <div className="border-b border-[#E2E7F0] bg-[#F8FAFC] px-5 py-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="font-mono text-xs font-semibold text-[#1F4B99]">{policy.policy_code || 'NEW'}</span>
            <span className="text-[#D2DAE6]">|</span>
            <h3 className="text-sm font-semibold text-[#0B1528]">{policy.title}</h3>
          </div>
          <StatusDot status={policy.status || 'Draft'} />
        </div>
        {dateMismatch && (
          <div className="mt-2.5 flex items-center gap-2 rounded-md border border-[#E3BEBE] bg-[#FDF3F3] px-3 py-2 text-[11px] text-[#6E1818]">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-[#8C2323]" />
            <span>
              <strong>Date Inconsistency Flagged for Administrator Review:</strong> Next Review Date (
              <span className="font-mono">{nextRev}</span>) precedes Effective Date (
              <span className="font-mono">{policy.effective_date}</span>). Database dates are preserved untouched until manually corrected.
            </span>
          </div>
        )}
        <div className="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-1.5 text-[11px] text-[#5A6578] sm:grid-cols-3 lg:grid-cols-6">
          <div>
            <span className="text-[#8792A4]">Version:</span>{' '}
            <span className="font-mono font-medium text-[#161B26] tabular-nums">v{policy.version_number || '1.0'}</span>
          </div>
          <div>
            <span className="text-[#8792A4]">Effective:</span>{' '}
            <span className="font-mono text-[#161B26] tabular-nums">{policy.effective_date || '—'}</span>
          </div>
          <div>
            <span className="text-[#8792A4]">Last Review:</span>{' '}
            <span className="font-mono text-[#161B26] tabular-nums">{policy.last_review_date || '—'}</span>
          </div>
          <div>
            <span className="text-[#8792A4]">Next Review:</span>{' '}
            <span className={`font-mono tabular-nums ${dateMismatch ? 'font-semibold text-[#8C2323]' : 'text-[#161B26]'}`}>
              {nextRev || '—'}
            </span>
          </div>
          <div>
            <span className="text-[#8792A4]">Expiry:</span>{' '}
            <span className="font-mono text-[#161B26] tabular-nums">{policy.expiry_date || '—'}</span>
          </div>
          <div>
            <span className="text-[#8792A4]">Mandatory Ack:</span>{' '}
            <span className="font-medium text-[#161B26]">{policy.mandatory_acknowledgment ? 'Required' : 'Optional'}</span>
          </div>
        </div>
        <div className="mt-1.5 flex flex-wrap gap-x-5 text-[11px] text-[#5A6578]">
          <span>
            <strong className="font-medium text-[#161B26]">Department:</strong> {policy.responsible_department || 'IT Security'}
          </span>
          <span>
            <strong className="font-medium text-[#161B26]">Owner:</strong> {policy.policy_owner || '—'}
          </span>
        </div>
      </div>
      <div className="grid gap-3.5 p-5 text-xs leading-relaxed text-[#161B26]">
        <div>
          <div className={LABEL_CLS}>Description</div>
          <p className="mt-0.5 whitespace-pre-line">{policy.description || '—'}</p>
        </div>
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
          <div>
            <div className={LABEL_CLS}>Purpose</div>
            <p className="mt-0.5 whitespace-pre-line">{policy.purpose || '—'}</p>
          </div>
          <div>
            <div className={LABEL_CLS}>Scope</div>
            <p className="mt-0.5 whitespace-pre-line">{policy.scope || '—'}</p>
          </div>
        </div>
        <div>
          <div className={LABEL_CLS}>Policy Statements</div>
          <p className="mt-0.5 whitespace-pre-line">{policy.policy_statements || '—'}</p>
        </div>
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
          <div>
            <div className={LABEL_CLS}>Responsibilities</div>
            <p className="mt-0.5 whitespace-pre-line">{policy.responsibilities || '—'}</p>
          </div>
          <div>
            <div className={LABEL_CLS}>Enforcement</div>
            <p className="mt-0.5 whitespace-pre-line">{policy.enforcement || '—'}</p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function AuthGate({
  hasAdmin,
  departments,
  mandatoryPolicyCount,
  pendingUser,
  pendingPolicies,
  pendingToken,
  onAuthenticated,
  onRequirePolicyAck,
  onCancelPending,
}: AuthGateProps) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Bootstrap Admin state
  const [bName, setBName] = useState('');
  const [bUser, setBUser] = useState('');
  const [bEmail, setBEmail] = useState('');
  const [bDept, setBDept] = useState<number>(departments[0]?.id || 1);
  const [bPw1, setBPw1] = useState('');
  const [bPw2, setBPw2] = useState('');

  // Login state
  const [lUser, setLUser] = useState('');
  const [lPw, setLPw] = useState('');

  // Register state
  const [rName, setRName] = useState('');
  const [rUser, setRUser] = useState('');
  const [rEmail, setREmail] = useState('');
  const [rDept, setRDept] = useState<number>(departments[0]?.id || 1);
  const [rTitle, setRTitle] = useState('Money Transfer Operations Specialist');
  const [rPw1, setRPw1] = useState('');
  const [rPw2, setRPw2] = useState('');

  // Mandatory Policy Acknowledgment Gate
  if (pendingUser && pendingToken && pendingPolicies.length > 0) {
    const handleAcknowledge = async (policyId: number) => {
      setBusy(true);
      setError(null);
      try {
        const res = await apiRequest(
          '/api/auth/acknowledge',
          {
            method: 'POST',
            body: JSON.stringify({
              policy_id: policyId,
              context:
                pendingUser.registration_status === 'Pending Policy Acknowledgment' ? 'Registration' : 'Policy Update',
            }),
          },
          pendingToken,
        );
        if (res.remaining_mandatory_count === 0 && res.token && res.user) {
          setAuthToken(res.token);
          onAuthenticated(res.user, res.token);
        } else {
          const next = await apiRequest('/api/auth/pending-policies', {}, pendingToken);
          onRequirePolicyAck(next.user, next.pending_policies, pendingToken);
        }
      } catch (err: any) {
        setError(err.message);
      } finally {
        setBusy(false);
      }
    };

    return (
      <div className="mx-auto max-w-4xl space-y-5 py-2">
        <div className="rounded-lg border border-[#C5D5EE] bg-[#F2F6FC] p-4 text-xs text-[#163673]">
          <div className="flex items-center gap-2 text-sm font-semibold text-[#0B1528]">
            <AlertTriangle className="h-4 w-4 text-[#A86D1A]" />
            Mandatory Policy Acknowledgment Required Before Access Activation
          </div>
          <p className="mt-1.5 leading-relaxed">
            Account <strong className="text-[#0B1528]">{pendingUser.full_name}</strong> (
            <code className="font-mono">{pendingUser.username}</code>) · Status:{' '}
            <strong>{pendingUser.registration_status}</strong>. Review and formally acknowledge all{' '}
            <strong>{pendingPolicies.length}</strong> mandatory policy document(s) below.
          </p>
        </div>

        {error && (
          <div className="rounded-md border border-[#E3BEBE] bg-[#FDF3F3] px-4 py-2.5 text-xs text-[#6E1818]">
            {error}
          </div>
        )}

        {pendingPolicies.map((pol) => (
          <div key={pol.id} className="space-y-3 rounded-lg border border-[#E2E7F0] bg-white p-5">
            <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.1em] text-[#1F4B99]">
              <FileText className="h-3.5 w-3.5" />
              Mandatory Security Policy Document
            </div>
            <PolicyDocumentCard policy={pol} />
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E2E7F0] pt-3">
              <span className="text-xs text-[#5A6578]">
                Confirming records an immutable acknowledgment entry in the organizational audit ledger.
              </span>
              <button
                disabled={busy}
                onClick={() => handleAcknowledge(pol.id)}
                className={BTN_PRIMARY}
              >
                <CheckCircle2 className="h-3.5 w-3.5 text-[#9EB0CB]" />
                Formally Acknowledge Policy (v{pol.version_number || '1.0'})
              </button>
            </div>
          </div>
        ))}

        <div>
          <button onClick={onCancelPending} className={BTN_SECONDARY}>
            Cancel &amp; Return to Sign In
          </button>
        </div>
      </div>
    );
  }

  // First-Run Administrator Setup
  if (!hasAdmin) {
    const handleBootstrap = async (e: FormEvent) => {
      e.preventDefault();
      setError(null);
      if (bPw1 !== bPw2) {
        setError('Passwords do not match.');
        return;
      }
      setBusy(true);
      try {
        const res = await apiRequest('/api/auth/bootstrap-admin', {
          method: 'POST',
          body: JSON.stringify({
            full_name: bName,
            username: bUser,
            email: bEmail,
            department_id: bDept,
            password: bPw1,
          }),
        });
        setAuthToken(res.token);
        onAuthenticated(res.user, res.token);
      } catch (err: any) {
        setError(err.message);
      } finally {
        setBusy(false);
      }
    };

    return (
      <div className="mx-auto max-w-xl rounded-lg border border-[#E2E7F0] bg-white p-6">
        <div className="flex items-center gap-2.5 text-base font-semibold text-[#0B1528]">
          <ShieldCheck className="h-5 w-5 text-[#1F4B99]" />
          Initial Administrator Account Setup
        </div>
        <p className="mt-1.5 text-xs leading-relaxed text-[#5A6578]">
          No active Administrator account exists yet in this SQLite workspace. Create the initial Administrator to unlock
          governance controls. Existing organizational records remain untouched, and this setup locks permanently once claimed.
        </p>

        {error && (
          <div className="mt-4 rounded-md border border-[#E3BEBE] bg-[#FDF3F3] px-3 py-2 text-xs text-[#6E1818]">
            {error}
          </div>
        )}

        <form onSubmit={handleBootstrap} className="mt-4 space-y-3.5">
          <div>
            <label className={LABEL_CLS}>Full Name</label>
            <input
              required
              value={bName}
              onChange={(e) => setBName(e.target.value)}
              className={`mt-1 ${INPUT_CLS}`}
              placeholder="Full name"
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className={LABEL_CLS}>Username</label>
              <input
                required
                value={bUser}
                onChange={(e) => setBUser(e.target.value)}
                className={`mt-1 ${INPUT_CLS}`}
                placeholder="admin"
              />
            </div>
            <div>
              <label className={LABEL_CLS}>Work Email</label>
              <input
                required
                type="email"
                value={bEmail}
                onChange={(e) => setBEmail(e.target.value)}
                className={`mt-1 ${INPUT_CLS}`}
                placeholder="admin@dib-sim.local"
              />
            </div>
          </div>
          <div>
            <label className={LABEL_CLS}>Department</label>
            <select value={bDept} onChange={(e) => setBDept(Number(e.target.value))} className={`mt-1 ${INPUT_CLS}`}>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className={LABEL_CLS}>Password (10+ chars, upper/lower/digit/symbol)</label>
              <input
                required
                type="password"
                value={bPw1}
                onChange={(e) => setBPw1(e.target.value)}
                className={`mt-1 ${INPUT_CLS}`}
              />
            </div>
            <div>
              <label className={LABEL_CLS}>Confirm Password</label>
              <input
                required
                type="password"
                value={bPw2}
                onChange={(e) => setBPw2(e.target.value)}
                className={`mt-1 ${INPUT_CLS}`}
              />
            </div>
          </div>
          <button disabled={busy} type="submit" className={`${BTN_PRIMARY} w-full justify-center py-2`}>
            {busy ? 'Initializing Workspace...' : 'Initialize Administrator Account'}
          </button>
        </form>
      </div>
    );
  }

  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setBusy(true);
    try {
      const res = await apiRequest('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({username: lUser, password: lPw}),
      });
      if (res.status === 'authenticated' && res.token) {
        setAuthToken(res.token);
        onAuthenticated(res.user, res.token);
      } else if (res.status === 'pending_policies' && res.pending_token) {
        onRequirePolicyAck(res.user, res.pending_policies, res.pending_token);
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleRegister = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    if (rPw1 !== rPw2) {
      setError('Passwords do not match.');
      return;
    }
    setBusy(true);
    try {
      const res = await apiRequest('/api/auth/register', {
        method: 'POST',
        body: JSON.stringify({
          full_name: rName,
          username: rUser,
          email: rEmail,
          department_id: rDept,
          job_title: rTitle,
          password: rPw1,
        }),
      });
      if (res.pending_policies && res.pending_policies.length > 0) {
        onRequirePolicyAck(res.user, res.pending_policies, res.pending_token);
      } else {
        setInfo('Account registered. Contact an Administrator if activation is required.');
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto grid max-w-5xl grid-cols-1 gap-6 lg:grid-cols-12">
      <div className="rounded-lg border border-[#E2E7F0] bg-white p-6 lg:col-span-8">
        <div className="flex border-b border-[#E2E7F0]">
          <button
            onClick={() => {
              setMode('login');
              setError(null);
            }}
            className={`flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-semibold cursor-pointer ${
              mode === 'login' ? 'border-[#0B1528] text-[#0B1528]' : 'border-transparent text-[#5A6578] hover:text-[#161B26]'
            }`}
          >
            <Lock className="h-3.5 w-3.5" /> Sign In
          </button>
          <button
            onClick={() => {
              setMode('register');
              setError(null);
            }}
            className={`flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-semibold cursor-pointer ${
              mode === 'register'
                ? 'border-[#0B1528] text-[#0B1528]'
                : 'border-transparent text-[#5A6578] hover:text-[#161B26]'
            }`}
          >
            <UserPlus className="h-3.5 w-3.5" /> New Employee Registration
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-md border border-[#E3BEBE] bg-[#FDF3F3] px-3 py-2 text-xs text-[#6E1818]">
            {error}
          </div>
        )}
        {info && (
          <div className="mt-4 rounded-md border border-[#B8D0C3] bg-[#EEF5F1] px-3 py-2 text-xs text-[#0B1528]">
            {info}
          </div>
        )}

        {mode === 'login' ? (
          <form onSubmit={handleLogin} className="mt-5 space-y-4">
            <div>
              <label className={LABEL_CLS}>Username</label>
              <input
                required
                value={lUser}
                onChange={(e) => setLUser(e.target.value)}
                className={`mt-1 ${INPUT_CLS}`}
              />
            </div>
            <div>
              <label className={LABEL_CLS}>Password</label>
              <input
                required
                type="password"
                value={lPw}
                onChange={(e) => setLPw(e.target.value)}
                className={`mt-1 ${INPUT_CLS}`}
              />
            </div>
            <button disabled={busy} type="submit" className={`${BTN_PRIMARY} px-5 py-2`}>
              {busy ? 'Authenticating...' : 'Sign In to Workspace'}
            </button>
          </form>
        ) : (
          <form onSubmit={handleRegister} className="mt-5 space-y-3.5">
            <div className="rounded-md border border-[#C5D5EE] bg-[#F2F6FC] px-3 py-2 text-xs text-[#163673]">
              Step 1 of 2: Enter employee information. Step 2 requires reviewing and acknowledging{' '}
              <strong>{mandatoryPolicyCount} mandatory security policy document(s)</strong> prior to activation.
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className={LABEL_CLS}>Full Name</label>
                <input required value={rName} onChange={(e) => setRName(e.target.value)} className={`mt-1 ${INPUT_CLS}`} />
              </div>
              <div>
                <label className={LABEL_CLS}>Username</label>
                <input required value={rUser} onChange={(e) => setRUser(e.target.value)} className={`mt-1 ${INPUT_CLS}`} />
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label className={LABEL_CLS}>Corporate Email</label>
                <input
                  required
                  type="email"
                  value={rEmail}
                  onChange={(e) => setREmail(e.target.value)}
                  className={`mt-1 ${INPUT_CLS}`}
                />
              </div>
              <div>
                <label className={LABEL_CLS}>Department</label>
                <select value={rDept} onChange={(e) => setRDept(Number(e.target.value))} className={`mt-1 ${INPUT_CLS}`}>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className={LABEL_CLS}>Job Title</label>
                <input value={rTitle} onChange={(e) => setRTitle(e.target.value)} className={`mt-1 ${INPUT_CLS}`} />
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className={LABEL_CLS}>Password (10+ chars, upper/lower/digit/symbol)</label>
                <input
                  required
                  type="password"
                  value={rPw1}
                  onChange={(e) => setRPw1(e.target.value)}
                  className={`mt-1 ${INPUT_CLS}`}
                />
              </div>
              <div>
                <label className={LABEL_CLS}>Confirm Password</label>
                <input
                  required
                  type="password"
                  value={rPw2}
                  onChange={(e) => setRPw2(e.target.value)}
                  className={`mt-1 ${INPUT_CLS}`}
                />
              </div>
            </div>
            <button disabled={busy} type="submit" className={`${BTN_PRIMARY} px-5 py-2`}>
              {busy ? 'Creating Pending Account...' : 'Continue to Mandatory Policy Acknowledgment'}
            </button>
          </form>
        )}
      </div>

      <aside className="rounded-lg border border-[#E2E7F0] bg-white p-5 lg:col-span-4">
        <div className="text-[11px] font-semibold uppercase tracking-[0.1em] text-[#1F4B99]">Governance Model</div>
        <h3 className="mt-1 text-sm font-semibold text-[#0B1528]">Role-Based Access Control</h3>
        <div className="mt-3.5 space-y-3 divide-y divide-[#EDF1F7] text-xs leading-relaxed text-[#5A6578]">
          <div className="pt-0">
            <strong className="block text-[#0B1528]">Administrator</strong>
            Full governance, user &amp; role provisioning, publish/archive authority, database backups, and audit inspection.
          </div>
          <div className="pt-2.5">
            <strong className="block text-[#0B1528]">Security Manager</strong>
            Reviews &amp; approves policies/controls, manages enterprise risks, and authorizes remediation closures.
          </div>
          <div className="pt-2.5">
            <strong className="block text-[#0B1528]">Employee</strong>
            Reads &amp; acknowledges mandatory security policies and inspects personal compliance records.
          </div>
          <div className="pt-2.5">
            <strong className="block text-[#0B1528]">Auditor</strong>
            Independent read-only inspection across policies, controls, evidence hashes, findings, and audit diffs.
          </div>
        </div>
      </aside>
    </div>
  );
}
