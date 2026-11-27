export interface Evidence { id: string; file_path: string; start_line: number; end_line: number; category: string; snippet: string; source_url: string | null; }
export interface ArchitectureNode { id: string; name: string; type: string; technology: string; module_path: string; evidence_status: string; evidence_ids: string[]; }
export interface Relationship { id: string; source: string; destination: string; relationship_type: string; protocol: string; evidence_status: string; evidence_ids: string[]; }
export interface Graph { nodes: ArchitectureNode[]; relationships: Relationship[]; evidence: Evidence[]; package_dependencies: {name: string; version: string; ecosystem: string; scope: string; manifest: string}[]; limitations: string[]; }
export interface Finding { rule_id: string; name: string; severity: string; status: string; description: string; recommendation: string; evidence_ids: string[]; }
export interface Report { compliance_score: number | null; verification_coverage: number | null; policy_status: string; findings: Finding[]; score_explanation: unknown; ai_review_status: string; }
export interface Scan {
  id: string; repository: string; source_kind: string; requested_ref: string | null; resolved_commit: string | null;
  architecture_profile: string; status: string; stage: string; message: string; revision: number;
  completed_stages: string[]; skipped_stages: string[]; warnings: string[]; error: string | null;
  created_at: string; started_at: string | null; completed_at: string | null; ai_status: string; tracing_status: string;
  trace_url: string | null; summary: {file_count?: number; node_count?: number; relationship_count?: number; package_count?: number; technologies?: string[]; limitations?: string[]};
  validation: {schema?: {status: string}; pattern?: {status: string}}; governance: Report;
}
export interface Artifact { id: string; filename: string; content_type: string; generator: string; sha256: string; }
export interface ScanEvent { revision: number; status: string; stage: string; message: string; created_at: string; }
export interface Review { strengths: string[]; weaknesses: string[]; recommendations: string[]; security: string[]; maintainability: string[]; scalability: string[]; limitations: string[]; }
export interface Results { artifacts: Artifact[]; graph: Graph | null; calm: unknown; report: Report | null; validation: unknown; review: Review | null; workflow: string; events: ScanEvent[]; }
export interface Answer { source: string; answer: string; reason?: string; evidence: Evidence[]; limitations?: string[]; trace?: {trace_url?: string}; }
export const isActive = (scan: Scan): boolean => ['QUEUED', 'RUNNING'].includes(scan.status);
