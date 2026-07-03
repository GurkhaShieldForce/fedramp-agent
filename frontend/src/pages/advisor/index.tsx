/**
 * Advisor pages for VulnRisk integration (reference implementation).
 */
import React, { useState } from 'react';
import { useAdvisor } from '../hooks/useAdvisor';

export const RuleLookup: React.FC = () => {
  const [ruleId, setRuleId] = useState('VDR-CSO-DET');
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const { lookupRule } = useAdvisor();

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-4">FedRAMP Rule Lookup</h1>
      <input
        className="border p-2 mr-2"
        value={ruleId}
        onChange={(e) => setRuleId(e.target.value)}
        placeholder="e.g. VDR-CSO-DET"
      />
      <button
        className="bg-blue-600 text-white px-4 py-2 rounded"
        onClick={async () => setResult(await lookupRule(ruleId) as unknown as Record<string, unknown>)}
      >
        Lookup
      </button>
      {result && (
        <pre className="mt-4 p-4 bg-gray-100 rounded text-sm overflow-auto">
          {JSON.stringify(result, null, 2)}
        </pre>
      )}
    </div>
  );
};

export const ScopeDecisionTree: React.FC = () => {
  const [answers, setAnswers] = useState<Record<string, string>>({ federal_data: 'Yes' });
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const { decideScope } = useAdvisor();

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-4">Scope Decision</h1>
      <label className="block mb-2">
        Federal data?
        <select
          className="ml-2 border p-1"
          value={answers.federal_data}
          onChange={(e) => setAnswers({ ...answers, federal_data: e.target.value })}
        >
          <option>Yes</option>
          <option>No</option>
          <option>Maybe</option>
        </select>
      </label>
      <button
        className="bg-blue-600 text-white px-4 py-2 rounded"
        onClick={async () => setResult(await decideScope(answers) as Record<string, unknown>)}
      >
        Decide
      </button>
      {result && <pre className="mt-4 p-4 bg-gray-100 rounded">{JSON.stringify(result, null, 2)}</pre>}
    </div>
  );
};

export const GapAnalysis: React.FC = () => {
  const { analyzeGap } = useAdvisor();
  const [result, setResult] = useState<Record<string, unknown> | null>(null);

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-4">Gap Analysis</h1>
      <input
        type="file"
        accept=".csv"
        onChange={async (e) => {
          const file = e.target.files?.[0];
          if (file) {
            setResult(await analyzeGap(file, { type: '20x', path: 'Program', class: 'B' }) as Record<string, unknown>);
          }
        }}
      />
      {result && <pre className="mt-4 p-4 bg-gray-100 rounded">{JSON.stringify(result, null, 2)}</pre>}
    </div>
  );
};

export const TimelinePlanner: React.FC = () => {
  const { planTimeline } = useAdvisor();
  const [result, setResult] = useState<Record<string, unknown> | null>(null);

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-4">Timeline Planner</h1>
      <button
        className="bg-blue-600 text-white px-4 py-2 rounded"
        onClick={async () =>
          setResult(await planTimeline({ type: '20x', path: 'Program', class: 'B' }) as Record<string, unknown>)
        }
      >
        Generate Plan
      </button>
      {result && <pre className="mt-4 p-4 bg-gray-100 rounded">{JSON.stringify(result, null, 2)}</pre>}
    </div>
  );
};

export const AdvisorChat: React.FC = () => {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const { query: ask } = useAdvisor();

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-4">Advisor Chat</h1>
      <textarea
        className="border p-2 w-full mb-2"
        rows={3}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <button
        className="bg-blue-600 text-white px-4 py-2 rounded"
        onClick={async () => setResult(await ask(query) as Record<string, unknown>)}
      >
        Ask
      </button>
      {result && <pre className="mt-4 p-4 bg-gray-100 rounded">{JSON.stringify(result, null, 2)}</pre>}
    </div>
  );
};
