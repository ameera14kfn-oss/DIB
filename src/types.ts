export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  department_id: number | null;
  department_name?: string;
  job_title: string;
  role_name: 'Administrator' | 'Security Manager' | 'Employee' | 'Auditor';
  permissions: string[];
  is_active: number;
  registration_status: string;
  policies_acknowledged: number;
  registration_date: string;
  last_login_date: string | null;
}

export interface Organization {
  id: number;
  name: string;
  description: string | null;
  industry: string | null;
  country: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface Department {
  id: number;
  name: string;
  organization_id: number;
  organization?: string;
  head_of_department?: string | null;
  description?: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface Asset {
  id: number;
  name: string;
  department_id: number;
  department?: string;
  owner: string | null;
  classification: string | null;
  criticality: string | null;
  description: string | null;
  acquisition_date?: string | null;
  last_review_date?: string | null;
  next_review_date?: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface Policy {
  id: number;
  policy_code: string;
  title: string;
  version_number: string;
  description: string;
  purpose: string;
  scope: string;
  policy_statements: string;
  responsibilities: string;
  enforcement: string;
  effective_date: string | null;
  review_date: string | null;
  last_review_date?: string | null;
  next_review_date?: string | null;
  expiry_date?: string | null;
  responsible_department: string;
  policy_owner: string;
  mandatory_acknowledgment: number;
  status: 'Draft' | 'Under Review' | 'Approved' | 'Published' | 'Archived';
  created_at?: string;
  updated_at?: string | null;
}

export interface Control {
  id: number;
  control_code: string;
  title: string;
  description: string;
  nist_function: string;
  cis_mapping: string | null;
  policy_id: number | null;
  policy_code?: string | null;
  related_policy?: string;
  latest_assessment_result?: string | null;
  latest_assessment_date?: string | null;
  latest_assessment_mode?: string | null;
  latest_evidence?: string | null;
  linked_evidence?: string | null;
  open_exceptions?: string | null;
  version_number: string;
  control_objective: string;
  risk_addressed: string;
  implementation_steps: string;
  required_evidence: string;
  responsible_department: string;
  control_owner: string;
  status: 'Draft' | 'Under Review' | 'Approved' | 'Published' | 'Archived';
  implementation_date?: string | null;
  last_tested_date?: string | null;
  next_testing_date?: string | null;
  review_due_date?: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface EvidenceRecord {
  id: number;
  evidence_code: string | null;
  filename: string;
  evidence_type: string | null;
  asset_id: number | null;
  control_id: number | null;
  related_asset?: string | null;
  related_control?: string | null;
  collection_date?: string | null;
  upload_date: string | null;
  uploaded_by: string | null;
  file_size_bytes: number | null;
  sha256_hash: string | null;
  description: string | null;
  last_review_date?: string | null;
  next_review_date?: string | null;
  updated_at?: string | null;
}

export interface Assessment {
  id: number;
  control_id: number;
  evidence_id: number;
  control_code?: string;
  title?: string;
  filename?: string;
  result: string;
  assessment_mode?: string | null;
  assessment_date: string | null;
  testing_start_date?: string | null;
  testing_completion_date?: string | null;
  notes: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface RiskRecord {
  id: number;
  risk_code: string;
  title: string;
  description: string | null;
  category: string | null;
  asset_id: number | null;
  control_id: number | null;
  asset_name?: string | null;
  control_code?: string | null;
  control_title?: string | null;
  likelihood: number;
  impact: number;
  risk_score: number;
  risk_level: string;
  risk_level_computed?: string;
  treatment_strategy: string | null;
  owner: string | null;
  status: string;
  identified_date: string | null;
  review_date: string | null;
  target_resolution_date: string | null;
  control_latest_result?: string | null;
  control_latest_date?: string | null;
  control_open_findings_count?: number;
  created_at?: string;
  updated_at?: string | null;
}

export interface Finding {
  id: number;
  finding_code: string | null;
  title: string;
  description: string | null;
  control_id: number;
  asset_id: number;
  evidence_id: number;
  control_code?: string;
  control_title?: string;
  asset?: string;
  evidence?: string;
  likelihood: number;
  impact: number;
  risk_score: number;
  risk_level?: string;
  risk_level_computed?: string;
  owner: string;
  status: string;
  corrective_action: string | null;
  discovery_date?: string | null;
  due_date: string | null;
  closure_date?: string | null;
  latest_control_result?: string | null;
  latest_control_assessment_date?: string | null;
  latest_control_assessment_notes?: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface Incident {
  id: number;
  incident_code: string;
  title: string;
  severity: string;
  status: string;
  asset_id: number;
  evidence_id: number;
  affected_asset?: string;
  event_evidence?: string;
  description: string | null;
  assigned_owner: string | null;
  response_actions: string | null;
  incident_date?: string | null;
  detection_date?: string | null;
  resolution_date?: string | null;
  closure_date?: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface CorrectiveAction {
  id: number;
  finding_id: number;
  finding_code?: string | null;
  finding?: string;
  action_description: string;
  assigned_to: string | null;
  status: string;
  assigned_date?: string | null;
  due_date: string | null;
  completion_date?: string | null;
  progress_notes: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface RetestRecord {
  id: number;
  finding_id: number;
  finding_code?: string | null;
  finding?: string;
  finding_status?: string;
  result: string;
  evidence_id: number;
  evidence?: string;
  retest_date: string | null;
  next_retest_date?: string | null;
  notes: string | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface ReviewAlertItem {
  module?: string;
  entity_type: string;
  record_id: number;
  code: string;
  title: string;
  date_type?: string;
  date_field: string;
  due_date: string;
  days_remaining: number;
  urgency: 'Overdue' | 'Expired' | 'Due Soon (7d)' | 'Due Soon (30d)' | 'Upcoming';
  owner: string;
  status: string;
}

export interface ControlTestingSummary {
  total_controls: number;
  tested_controls: number;
  untested_controls: number;
  passed_controls: number;
  failed_controls: number;
  control_pass_rate: number;
  coverage_pct: number;
  untested_control_codes: string[];
  published_untested_codes: string[];
  total_assessment_records: number;
  passed_assessment_records: number;
  failed_assessment_records: number;
}

export interface ValidationFlag {
  id: string;
  code: string;
  module: string;
  title: string;
  message: string;
  severity: 'Warning' | 'Info' | string;
}

export interface GlobalSearchResult {
  module: string;
  page: string;
  id: number;
  code: string;
  title: string;
  meta: string;
}
