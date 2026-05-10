'use client';

import { useEffect, useState } from 'react';
import { useAuthStore } from '@/store/authStore';
import api from '@/lib/api';

export default function DashboardPage() {
  const { user } = useAuthStore();
  const [docCount, setDocCount] = useState(0);
  const [convCount, setConvCount] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        const [d, c] = await Promise.allSettled([
          api.get('/documents'),
          api.get('/chat/history'),
        ]);
        if (d.status === 'fulfilled') setDocCount(d.value.data.total);
        if (c.status === 'fulfilled') setConvCount(c.value.data.total);
      } catch {} finally { setLoading(false); }
    };
    load();
  }, []);

  const cards = [
    { title: 'Documents', value: docCount, bg: 'bg-primary/10', icon: '📄' },
    { title: 'Conversations', value: convCount, bg: 'bg-accent/10', icon: '💬' },
    { title: 'Role', value: user?.role || '-', bg: 'bg-success/10', icon: '🛡️' },
    { title: 'Status', value: 'Active', bg: 'bg-warning/10', icon: '⚡' },
  ];

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-text-primary">
          Welcome back, <span className="gradient-text">{user?.full_name || user?.email}</span>
        </h1>
        <p className="text-text-secondary mt-1">Here&apos;s your AI workspace overview</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((c, i) => (
          <div key={c.title} className="glass-card p-5 hover:border-primary/30 transition-all duration-300 animate-slide-up" style={{ animationDelay: `${i * 80}ms` }}>
            <div className="flex items-start justify-between">
              <div>
                <p className="text-text-secondary text-sm">{c.title}</p>
                <p className="text-2xl font-bold text-text-primary mt-1">
                  {loading ? <span className="inline-block w-12 h-7 shimmer rounded" /> : typeof c.value === 'string' ? <span className="capitalize">{c.value}</span> : c.value}
                </p>
              </div>
              <div className={`w-10 h-10 rounded-lg ${c.bg} flex items-center justify-center text-lg`}>{c.icon}</div>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="glass-card p-6">
          <h3 className="text-lg font-semibold text-text-primary mb-4">⚡ Quick Actions</h3>
          <div className="space-y-3">
            <a href="/dashboard/chat" className="flex items-center gap-3 p-3 rounded-lg bg-surface-elevated/50 hover:bg-surface-elevated border border-transparent hover:border-border transition-all group">
              <div className="w-8 h-8 rounded-lg bg-primary/10 flex items-center justify-center text-sm">💬</div>
              <div>
                <p className="text-sm font-medium text-text-primary group-hover:text-primary-light transition-colors">Start a conversation</p>
                <p className="text-xs text-text-muted">Ask questions about your documents</p>
              </div>
            </a>
            <a href="/dashboard/documents" className="flex items-center gap-3 p-3 rounded-lg bg-surface-elevated/50 hover:bg-surface-elevated border border-transparent hover:border-border transition-all group">
              <div className="w-8 h-8 rounded-lg bg-accent/10 flex items-center justify-center text-sm">📤</div>
              <div>
                <p className="text-sm font-medium text-text-primary group-hover:text-accent-light transition-colors">Upload documents</p>
                <p className="text-xs text-text-muted">Add PDFs, text, or markdown files</p>
              </div>
            </a>
          </div>
        </div>
        <div className="glass-card p-6">
          <h3 className="text-lg font-semibold text-text-primary mb-4">ℹ️ System Info</h3>
          <div className="space-y-3">
            {[
              ['Platform', 'AstraRAG v0.1.0'],
              ['Retrieval', 'Vector RAG'],
              ['LLM', 'Gemini 3 Flash'],
              ['Embedding', 'gemini-embedding-2'],
            ].map(([k, v]) => (
              <div key={k} className="flex justify-between items-center p-3 rounded-lg bg-surface-elevated/50">
                <span className="text-sm text-text-secondary">{k}</span>
                <span className="badge-primary">{v}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
