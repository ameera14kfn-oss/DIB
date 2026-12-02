import {useCallback, useEffect, useMemo, useState} from 'react';
import {
  Activity,
  AlertTriangle,
  Building2,
  CheckSquare,
  ClipboardCheck,
  Database,
  FileBarChart2,
  FileText,
  History,
  LayoutDashboard,
  Menu,
  Search,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Users,
  Wrench,
  X,
} from 'lucide-react';
import {apiRequest, setAuthToken} from './api';
import {
  AssuranceReportsView,
  AuditLogCenterView,
  UserGovernanceAdminView,
} from './components/AdminAndReportsViews';
import {
  EvidenceAssessmentsView,
  FindingsRisksView,
  MonitoringIncidentsView,
  OrgAssetsView,
  RemediationRetestingView,
} from './components/AssuranceViews';
import DashboardView from './components/DashboardView';
import {
  ApprovalsView,
  ControlManagementView,
  PolicyManagementView,
} from './components/GovernanceViews';
import RecordManagementView from './components/RecordManagementView';
import RiskRegisterView from './components/RiskRegisterView';
import type {GlobalSearchResult, User} from './types';

type PageId =
  | 'dashboard'
  | 'org-assets'
  | 'policies'
  | 'controls'
  | 'approvals'
  | 'evidence'
  | 'risks'
  | 'findings'
  | 'incidents'
  | 'remediation'
  | 'records'
  | 'reports'
  | 'audit-logs'
  | 'admin';

type NavGroup = 'Command' | 'Governance' | 'Assurance & Risk' | 'Intelligence & Admin';

interface NavItem {
  id: PageId;
  group: NavGroup;
  label: string;
  icon: typeof LayoutDashboard;
}

const ALL_NAV_ITEMS: NavItem[] = [
  {id: 'dashboard', group: 'Command', label: 'Executive Dashboard', icon: LayoutDashboard},

  {id: 'org-assets', group: 'Governance', label: 'Organization & Assets', icon: Building2},
  {id: 'policies', group: 'Governance', label: 'Policies & Governance', icon: FileText},
  {id: 'controls', group: 'Governance', label: 'Security Controls', icon: Shield},
  {id: 'approvals', group: 'Governance', label: 'Approvals & Changes', icon: CheckSquare},

  {id: 'evidence', group: 'Assurance & Risk', label: 'Evidence & Assessments', icon: ClipboardCheck},
  {id: 'risks', group: 'Assurance & Risk', label: 'Risk Register', icon: ShieldAlert},
  {id: 'findings', group: 'Assurance & Risk', label: 'Findings & Gaps', icon: AlertTriangle},
  {id: 'incidents', group: 'Assurance & Risk', label: 'Monitoring & Incidents', icon: Activity},
  {id: 'remediation', group: 'Assurance & Risk', label: 'Remediation & Retesting', icon: Wrench},

  {id: 'records', group: 'Intelligence & Admin', label: 'Record Management', icon: Database},
  {id: 'reports', group: 'Intelligence & Admin', label: 'Assurance Reports', icon: FileBarChart2},
  {id: 'audit-logs', group: 'Intelligence & Admin', label: 'Audit Trail', icon: History},
  {id: 'admin', group: 'Intelligence & Admin', label: 'User & Governance Admin', icon: Users},
];

const NAV_GROUPS: NavGroup[] = ['Command', 'Governance', 'Assurance & Risk', 'Intelligence & Admin'];

export default function App() {
  const [bootError, setBootError] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);

  const [activePage, setActivePage] = useState<PageId>('dashboard');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Global search state
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<GlobalSearchResult[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);

  const initDirectWorkspace = useCallback(async () => {
    setBootError(null);
    try {
      const res = await apiRequest<{token: string; user: User}>('/api/auth/auto-session', {method: 'POST'});
      setAuthToken(res.token);
      setUser(res.user);
      setActivePage('dashboard');
    } catch (err: any) {
      setBootError(err.message || 'Unable to connect to DIB Assurance Hub backend.');
    }
  }, []);

  useEffect(() => {
    initDirectWorkspace();
  }, [initDirectWorkspace]);

  const refreshMe = useCallback(async () => {
    try {
      const data = await apiRequest('/api/me');
      if (data.user) {
        setUser(data.user);
      }
    } catch {
      await initDirectWorkspace();
    }
  }, [initDirectWorkspace]);

  // Debounced Global Search
  useEffect(() => {
    const q = searchQuery.trim();
    if (!user || !q) {
      setSearchResults([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await apiRequest<GlobalSearchResult[]>(`/api/search?q=${encodeURIComponent(q)}`);
        setSearchResults(res || []);
        setSearchOpen(true);
      } catch {
        setSearchResults([]);
      }
    }, 200);
    return () => clearTimeout(timer);
  }, [searchQuery, user]);

  const navItems = useMemo(() => {
    if (!user) return [];
    if (user.role_name === 'Employee') {
      return ALL_NAV_ITEMS.filter((n) => n.id === 'dashboard');
    }
    if (user.role_name === 'Administrator') {
      return ALL_NAV_ITEMS;
    }
    return ALL_NAV_ITEMS.filter((n) => n.id !== 'admin');
  }, [user]);

  const handleNavigate = (page: PageId) => {
    setActivePage(page);
    setMobileMenuOpen(false);
    setSearchOpen(false);
    refreshMe();
  };

  if (bootError) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F5F7FA] p-6">
        <div className="max-w-md rounded-lg border border-[#E3BEBE] bg-white p-6 text-center">
          <AlertTriangle className="mx-auto h-7 w-7 text-[#8C2323]" />
          <h1 className="mt-2.5 text-base font-semibold text-[#0B1528]">DIB Assurance Hub Connection Error</h1>
          <p className="mt-2 text-xs text-[#5A6578]">{bootError}</p>
          <button
            onClick={initDirectWorkspace}
            className="mt-4 rounded-md bg-[#0B1528] px-4 py-2 text-xs font-semibold text-white hover:bg-[#13223D] cursor-pointer"
          >
            Retry Connection
          </button>
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F5F7FA] text-xs font-medium text-[#5A6578]">
        Loading DIB Assurance Hub...
      </div>
    );
  }

  const effectivePage: PageId = navItems.some((n) => n.id === activePage)
    ? activePage
    : navItems[0]?.id || 'dashboard';
  const currentMeta = ALL_NAV_ITEMS.find((n) => n.id === effectivePage) || ALL_NAV_ITEMS[0];
  const todayLabel = new Date().toLocaleDateString('en-US', {
    weekday: 'short',
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });

  const renderSidebarNav = () => (
    <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
      {NAV_GROUPS.map((group) => {
        const items = navItems.filter((item) => item.group === group);
        if (items.length === 0) return null;
        return (
          <div key={group}>
            <div className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-[#9EB0CB]">
              {group}
            </div>
            <div className="space-y-0.5">
              {items.map((item) => {
                const Icon = item.icon;
                const active = effectivePage === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => handleNavigate(item.id)}
                    className={`flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-left text-xs font-medium transition cursor-pointer ${
                      active
                        ? 'bg-[#13223D] text-white'
                        : 'text-[#D5DFEE] hover:bg-[#101D35] hover:text-white'
                    }`}
                  >
                    <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-[#7AA4F2]' : 'text-[#9EB0CB]'}`} />
                    <span className="truncate">{item.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        );
      })}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-[#F5F7FA] text-[#161B26]">
      {/* Midnight Sapphire Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-[#070E1C] bg-[#0B1528] text-white lg:flex">
        <div className="border-b border-[#1B2D4F] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-md border border-[#7AA4F2]/40 bg-[#101D35] text-[#7AA4F2]">
              <ShieldCheck className="h-4 w-4" />
            </div>
            <div>
              <span className="font-display block text-[15px] font-semibold tracking-tight text-white">DIB Assurance Hub</span>
              <span className="block text-[10px] uppercase tracking-[0.14em] text-[#7AA4F2]">
                Money Transfers GRC
              </span>
            </div>
          </div>
        </div>

        {renderSidebarNav()}

        <div className="border-t border-[#1B2D4F] px-5 py-3.5 text-[11px] text-[#9EB0CB]">
          DIB &middot; Information Assurance
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="flex w-72 flex-col bg-[#0B1528] text-white">
            <div className="flex items-center justify-between border-b border-[#1B2D4F] px-4 py-3.5">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-[#7AA4F2]" />
                <span className="font-display text-sm font-semibold">DIB Assurance Hub</span>
              </div>
              <button onClick={() => setMobileMenuOpen(false)} className="text-[#9EB0CB] hover:text-white cursor-pointer">
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderSidebarNav()}
            <div className="border-t border-[#1B2D4F] px-4 py-3 text-[11px] text-[#9EB0CB]">
              DIB &middot; Information Assurance
            </div>
          </div>
          <div className="flex-1 bg-black/40" onClick={() => setMobileMenuOpen(false)} />
        </div>
      )}

      {/* Main Workspace */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Refined Top Header */}
        <header className="sticky top-0 z-30 border-b border-[#E2E7F0] border-t-2 border-t-[#1F4B99] bg-white px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                onClick={() => setMobileMenuOpen(true)}
                className="rounded-md border border-[#D2DAE6] p-1.5 text-[#0B1528] hover:bg-[#F5F7FA] lg:hidden cursor-pointer"
                aria-label="Open navigation"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div className="flex items-center gap-2 text-sm font-semibold text-[#0B1528]">
                <span>{currentMeta.label}</span>
                <span className="hidden text-xs font-normal text-[#8792A4] sm:inline">/ {currentMeta.group}</span>
              </div>
            </div>

            <div className="flex flex-1 items-center justify-end gap-3">
              {/* Global Search */}
              <div className="relative hidden w-64 md:block lg:w-76">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#8792A4]" />
                <input
                  value={searchQuery}
                  onFocus={() => searchResults.length > 0 && setSearchOpen(true)}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search policies, controls, risks..."
                  className="w-full rounded-md border border-[#D2DAE6] bg-[#F8FAFC] py-1.5 pl-8 pr-7 text-xs text-[#161B26] placeholder:text-[#8792A4] focus:border-[#0B1528] focus:bg-white focus:outline-none"
                />
                {searchQuery && (
                  <button
                    onClick={() => {
                      setSearchQuery('');
                      setSearchResults([]);
                      setSearchOpen(false);
                    }}
                    className="absolute right-2 top-2 text-[#8792A4] hover:text-[#161B26] cursor-pointer"
                    aria-label="Clear search"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}

                {searchOpen && searchQuery.trim() && (
                  <div className="absolute right-0 top-9 z-40 max-h-80 w-96 overflow-y-auto rounded-lg border border-[#E2E7F0] bg-white p-2 shadow-lg">
                    {searchResults.length === 0 ? (
                      <div className="px-3 py-2 text-xs text-[#5A6578]">No matching records found.</div>
                    ) : (
                      searchResults.map((res, idx) => (
                        <button
                          key={`${res.module}-${res.id}-${idx}`}
                          onClick={() => handleNavigate(res.page as PageId)}
                          className="flex w-full items-start justify-between gap-2 rounded-md px-3 py-2 text-left text-xs hover:bg-[#F8FAFC] cursor-pointer"
                        >
                          <div>
                            <div className="font-medium text-[#0B1528]">
                              <span className="font-mono text-[11px] text-[#1F4B99]">{res.code}</span> · {res.title}
                            </div>
                            <div className="text-[11px] text-[#5A6578]">{res.meta}</div>
                          </div>
                          <span className="shrink-0 font-mono text-[10px] uppercase text-[#5A6578]">{res.module}</span>
                        </button>
                      ))
                    )}
                  </div>
                )}
              </div>

              <span className="hidden font-mono text-[11px] text-[#5A6578] tabular-nums xl:inline">{todayLabel}</span>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          {effectivePage === 'dashboard' && <DashboardView user={user} onNavigate={(p) => handleNavigate(p as PageId)} />}
          {effectivePage === 'org-assets' && <OrgAssetsView user={user} />}
          {effectivePage === 'policies' && <PolicyManagementView user={user} />}
          {effectivePage === 'controls' && <ControlManagementView user={user} />}
          {effectivePage === 'approvals' && <ApprovalsView user={user} />}
          {effectivePage === 'evidence' && <EvidenceAssessmentsView user={user} />}
          {effectivePage === 'risks' && <RiskRegisterView user={user} />}
          {effectivePage === 'findings' && <FindingsRisksView user={user} />}
          {effectivePage === 'incidents' && <MonitoringIncidentsView user={user} />}
          {effectivePage === 'remediation' && <RemediationRetestingView user={user} />}
          {effectivePage === 'records' && <RecordManagementView user={user} />}
          {effectivePage === 'reports' && <AssuranceReportsView />}
          {effectivePage === 'audit-logs' && <AuditLogCenterView />}
          {effectivePage === 'admin' && <UserGovernanceAdminView />}

          <footer className="mt-8 rounded-lg border border-[#E2E7F0] bg-white px-4 py-3 text-[11px] text-[#5A6578]">
            <strong className="font-semibold text-[#0B1528]">Academic Simulation Disclaimer:</strong>{' '}
            CYBR201 Information Assurance Case Study — Dubai Islamic Bank (DIB) Money Transfers Service. All records,
            controls, evidence artifacts, findings, risks, and incidents represent a simulated environment with no live
            bank systems or customer data. Documented policies or controls alone do not verify compliance without
            evidence-based testing and remediation closure.
          </footer>
        </main>
      </div>
    </div>
  );
}
