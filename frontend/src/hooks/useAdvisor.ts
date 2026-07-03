/**
 * VulnRisk integration hook for FedRAMP Advisor Agent.
 * Copy to VulnRisk: frontend/src/hooks/useAdvisor.ts
 */

const API_BASE = import.meta.env.VITE_ADVISOR_API_URL || 'http://localhost:8000/api/v1';

export interface CertificationProfile {
  type: string;
  path: string;
  class: string;
}

export interface AdvisorResponse {
  id: string;
  rules_version: string;
  confidence: string;
  answer: string;
  evidence: Record<string, unknown>;
  audit_trail_url: string;
  data?: Record<string, unknown>;
}

function getAuth0Token(): string {
  return localStorage.getItem('auth0_token') || '';
}

function authHeaders(): HeadersInit {
  return {
    Authorization: `Bearer ${getAuth0Token()}`,
    'Content-Type': 'application/json',
  };
}

export const useAdvisor = () => {
  const lookupRule = async (ruleId: string, persona = 'csp-engineer'): Promise<AdvisorResponse> => {
    const res = await fetch(`${API_BASE}/rules/${encodeURIComponent(ruleId)}?persona=${persona}`, {
      headers: authHeaders(),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  };

  const searchRules = async (q: string) => {
    const res = await fetch(`${API_BASE}/rules?q=${encodeURIComponent(q)}`, { headers: authHeaders() });
    return res.json();
  };

  const decideScope = async (answers: Record<string, string>, persona = 'csp-engineer') => {
    const res = await fetch(`${API_BASE}/scope/decide`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ answers, persona }),
    });
    return res.json();
  };

  const analyzeGap = async (file: File, profile: CertificationProfile) => {
    const form = new FormData();
    form.append('file', file);
    form.append('profile', JSON.stringify(profile));
    const res = await fetch(`${API_BASE}/gap/analyze`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${getAuth0Token()}` },
      body: form,
    });
    return res.json();
  };

  const planTimeline = async (profile: CertificationProfile & { team_engineers?: number }) => {
    const res = await fetch(`${API_BASE}/timeline/plan`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ ...profile, persona: 'csp-engineer' }),
    });
    return res.json();
  };

  const query = async (text: string, persona = 'csp-engineer') => {
    const res = await fetch(`${API_BASE}/query`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ query: text, persona }),
    });
    return res.json();
  };

  return { lookupRule, searchRules, decideScope, analyzeGap, planTimeline, query };
};
