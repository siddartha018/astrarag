'use client';

import { useEffect, useState } from 'react';
import api from '@/lib/api';

interface EvalDetail {
  query: string;
  expected_source: string;
  answer: string;
  latency_ms: number;
  recall_hit: boolean;
  faithfulness_score: number;
  faithfulness_explanation: string;
  relevance_score: number;
  relevance_explanation: string;
}

interface EvalResultSummary {
  avg_latency_ms: number;
  faithfulness_score: number;
  relevance_score: number;
  recall_rate: number;
  hallucination_rate: number;
  details: EvalDetail[];
}

interface EvaluationRun {
  id: string;
  name: string;
  status: string;
  config: { dataset_size?: number };
  results?: EvalResultSummary;
  created_at: string;
}

import { useAuthStore } from '@/store/authStore';

export default function EvaluationPage() {
  const { user } = useAuthStore();
  const [history, setHistory] = useState<EvaluationRun[]>([]);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [selectedRun, setSelectedRun] = useState<EvaluationRun | null>(null);

  const fetchHistory = async () => {
    setLoading(true);
    try {
      const { data } = await api.get<EvaluationRun[]>('/evaluation/history');
      setHistory(data);
      if (data.length > 0 && !selectedRun) {
        setSelectedRun(data[0]); // Select latest run by default
      }
    } catch (err) {
      console.error('Failed to load evaluation logs:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user?.role === 'admin') {
      fetchHistory();
    }
  }, [user]);

  if (user && user.role !== 'admin') {
    return (
      <div className="glass-card p-12 text-center max-w-xl mx-auto mt-12 border border-error/25 bg-error/5">
        <div className="text-4xl mb-4">⚠️</div>
        <h3 className="text-lg font-bold text-error mb-2">Access Restrained</h3>
        <p className="text-text-secondary text-sm">
          The evaluation telemetry dashboard is restricted to system administrators only. Please contact your company's administrator for permission.
        </p>
      </div>
    );
  }

  const triggerEvaluation = async () => {
    if (running) return;
    setRunning(true);
    try {
      const { data } = await api.post('/evaluation/run');
      await fetchHistory();
      if (data.results) {
        // Find the newly created run to display it
        setSelectedRun(data);
      }
    } catch (err) {
      alert('Error triggering evaluation suite. Please check server logs.');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-text-primary bg-gradient-to-r from-white via-text-primary to-text-muted bg-clip-text text-transparent">
            Quality Assurance & Evaluation Dashboard
          </h1>
          <p className="text-text-secondary text-sm mt-1">
            Analyze retrieval performance, response faithfulness, and context recall accuracy.
          </p>
        </div>
        <button
          onClick={triggerEvaluation}
          disabled={running}
          className={`btn-primary px-5 py-2.5 flex items-center gap-2 text-sm font-medium transition-all ${
            running ? 'opacity-80 cursor-wait' : 'shadow-glow hover:scale-[1.02]'
          }`}
        >
          {running ? (
            <>
              <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              <span>Scanning Pipeline...</span>
            </>
          ) : (
            <>
              <span>⚡ Start Evaluation Run</span>
            </>
          )}
        </button>
      </div>

      {running && (
        <div className="glass-card p-6 border-primary/30 bg-primary/5 flex flex-col items-center text-center space-y-4 animate-pulse">
          <div className="relative w-16 h-16 flex items-center justify-center">
            <div className="absolute inset-0 border-4 border-primary/20 border-t-primary rounded-full animate-spin" />
            <span className="text-xl">📊</span>
          </div>
          <div>
            <h4 className="font-bold text-text-primary">Evaluation Suite is Running</h4>
            <p className="text-xs text-text-muted mt-1 max-w-md">
              AstraRAG is querying vector databases, fetching context passages, synthesizing answers, and invoking Gemini LLM metrics evaluators. This will take about 15-20 seconds.
            </p>
          </div>
        </div>
      )}

      {loading && history.length === 0 ? (
        <div className="py-20 flex justify-center">
          <div className="w-8 h-8 border-4 border-primary/20 border-t-primary rounded-full animate-spin" />
        </div>
      ) : history.length === 0 ? (
        <div className="glass-card p-12 text-center">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-success/15 to-accent/15 mx-auto mb-4 flex items-center justify-center">
            <span className="text-3xl">📈</span>
          </div>
          <h3 className="text-lg font-bold text-text-primary">No evaluation reports generated yet</h3>
          <p className="text-text-secondary text-sm max-w-sm mx-auto mt-2">
            Click the button above to run our automated testing suite and measure Naive vs Hybrid vs Graph RAG quality benchmarks!
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* History Sidebar */}
          <div className="glass-card p-4 space-y-3 lg:col-span-1 h-[fit-content]">
            <h3 className="font-semibold text-text-primary text-sm uppercase tracking-wider text-text-muted px-1">
              Historical Audits
            </h3>
            <div className="space-y-2 max-h-[500px] overflow-y-auto pr-1">
              {history.map((run) => (
                <button
                  key={run.id}
                  onClick={() => setSelectedRun(run)}
                  className={`w-full text-left p-3 rounded-xl border transition-all flex flex-col gap-1.5 ${
                    selectedRun?.id === run.id
                      ? 'bg-primary/10 border-primary/30 text-primary-light shadow-glow/10'
                      : 'bg-surface/50 border-border hover:bg-surface-elevated/50'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-xs text-text-primary truncate">{run.name}</span>
                    <span
                      className={`text-[9px] font-mono px-1.5 py-0.5 rounded uppercase ${
                        run.status === 'completed'
                          ? 'bg-success/25 text-success'
                          : 'bg-warning/25 text-warning'
                      }`}
                    >
                      {run.status}
                    </span>
                  </div>
                  {run.results && (
                    <div className="flex gap-3 text-[10px] text-text-muted font-mono mt-1">
                      <span>Recall: {Math.round(run.results.recall_rate * 100)}%</span>
                      <span>Faith: {Math.round(run.results.faithfulness_score * 100)}%</span>
                    </div>
                  )}
                  <span className="text-[9px] text-text-muted mt-0.5">
                    {new Date(run.created_at).toLocaleString()}
                  </span>
                </button>
              ))}
            </div>
          </div>

          {/* Selected Run Metrics Panel */}
          <div className="lg:col-span-2 space-y-6">
            {selectedRun && selectedRun.status === 'completed' && selectedRun.results ? (
              <>
                {/* Score Summary Metrics Grid */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  {/* Metric 1 */}
                  <div className="glass-card p-4 bg-gradient-to-b from-surface/50 to-surface/90 flex flex-col items-center justify-center text-center">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-text-muted mb-1">
                      Recall Accuracy
                    </span>
                    <span className="text-2xl font-mono font-bold text-accent">
                      {Math.round(selectedRun.results.recall_rate * 100)}%
                    </span>
                    <span className="text-[10px] text-text-muted mt-1">Recall@K Document Hits</span>
                  </div>

                  {/* Metric 2 */}
                  <div className="glass-card p-4 bg-gradient-to-b from-surface/50 to-surface/90 flex flex-col items-center justify-center text-center">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-text-muted mb-1">
                      Faithfulness
                    </span>
                    <span className="text-2xl font-mono font-bold text-success">
                      {Math.round(selectedRun.results.faithfulness_score * 100)}%
                    </span>
                    <span className="text-[10px] text-text-muted mt-1">No Hallucinations</span>
                  </div>

                  {/* Metric 3 */}
                  <div className="glass-card p-4 bg-gradient-to-b from-surface/50 to-surface/90 flex flex-col items-center justify-center text-center">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-text-muted mb-1">
                      Answer Relevance
                    </span>
                    <span className="text-2xl font-mono font-bold text-primary-light">
                      {Math.round(selectedRun.results.relevance_score * 100)}%
                    </span>
                    <span className="text-[10px] text-text-muted mt-1">Prompt Alignment</span>
                  </div>

                  {/* Metric 4 */}
                  <div className="glass-card p-4 bg-gradient-to-b from-surface/50 to-surface/90 flex flex-col items-center justify-center text-center">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-text-muted mb-1">
                      Avg Latency
                    </span>
                    <span className="text-2xl font-mono font-bold text-warning">
                      {selectedRun.results.avg_latency_ms}ms
                    </span>
                    <span className="text-[10px] text-text-muted mt-1">Total Pipeline Speed</span>
                  </div>
                </div>

                {/* Detail Breakdown Accordions */}
                <div className="space-y-4">
                  <h3 className="font-semibold text-text-primary text-sm uppercase tracking-wider text-text-muted px-1">
                    Evaluated Test Query Breakdown
                  </h3>
                  {selectedRun.results.details.map((detail, idx) => (
                    <div key={idx} className="glass-card p-4 border-border/80 hover:border-border/100 space-y-3">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <p className="text-xs text-text-muted uppercase tracking-wider font-mono">
                            Test Query {idx + 1}
                          </p>
                          <h4 className="font-bold text-text-primary text-sm mt-0.5">&ldquo;{detail.query}&rdquo;</h4>
                        </div>
                        <div className="flex gap-2 font-mono text-[10px]">
                          <span
                            className={`px-1.5 py-0.5 rounded ${
                              detail.recall_hit
                                ? 'bg-accent/20 text-accent-light'
                                : 'bg-error/20 text-error-light'
                            }`}
                          >
                            Recall: {detail.recall_hit ? 'HIT' : 'MISS'}
                          </span>
                        </div>
                      </div>

                      {/* Display response text */}
                      <div className="p-3 bg-surface/30 border border-border/40 rounded-lg text-xs text-text-secondary leading-relaxed">
                        <span className="font-semibold text-text-primary">Response:</span> {detail.answer}
                      </div>

                      {/* Scoring metrics detail */}
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1 text-xs">
                        <div className="p-2.5 bg-success/5 border border-success/15 rounded-lg flex flex-col gap-0.5">
                          <div className="flex justify-between items-center">
                            <span className="font-semibold text-success">Faithfulness: {Math.round(detail.faithfulness_score * 100)}%</span>
                          </div>
                          <p className="text-[11px] text-text-muted italic mt-0.5 leading-normal">
                            &ldquo;{detail.faithfulness_explanation}&rdquo;
                          </p>
                        </div>

                        <div className="p-2.5 bg-primary/5 border border-primary/15 rounded-lg flex flex-col gap-0.5">
                          <div className="flex justify-between items-center">
                            <span className="font-semibold text-primary-light">Relevance: {Math.round(detail.relevance_score * 100)}%</span>
                          </div>
                          <p className="text-[11px] text-text-muted italic mt-0.5 leading-normal">
                            &ldquo;{detail.relevance_explanation}&rdquo;
                          </p>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            ) : selectedRun && selectedRun.status === 'running' ? (
              <div className="py-20 flex flex-col items-center text-center justify-center space-y-3">
                <div className="w-8 h-8 border-4 border-primary/20 border-t-primary rounded-full animate-spin" />
                <p className="text-sm text-text-secondary">Evaluating system prompts... please wait</p>
              </div>
            ) : (
              <div className="py-20 text-center text-text-muted text-sm">
                Select an evaluation run from the sidebar to inspect metric diagnostics
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
