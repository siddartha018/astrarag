'use client';

import { useEffect, useRef, useState } from 'react';
import api from '@/lib/api';
import type { Document } from '@/types';
import { useAuthStore } from '@/store/authStore';

export default function DocumentsPage() {
  const { user } = useAuthStore();
  const isViewer = user?.role === 'viewer';

  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [error, setError] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  // Knowledge Base grouping configuration
  const [kbs, setKbs] = useState<{ id: string; name: string }[]>([]);
  const [selectedKbId, setSelectedKbId] = useState('');

  // Direct paste fields state
  const [activeTab, setActiveTab] = useState<'upload' | 'paste'>('upload');
  const [pasteTitle, setPasteTitle] = useState('');
  const [pasteContent, setPasteContent] = useState('');
  const [pasting, setPasting] = useState(false);

  const loadDocs = async (kbId?: string) => {
    setLoading(true);
    try {
      const params: any = {};
      if (kbId) {
        params.knowledge_base_id = kbId;
      }
      const { data } = await api.get('/documents', { params });
      setDocuments(data.documents);
    } catch {} finally { setLoading(false); }
  };

  // Trigger loadDocs reactively whenever selectedKbId changes
  useEffect(() => {
    loadDocs(selectedKbId);
  }, [selectedKbId]);

  // Load knowledge bases once on mount
  useEffect(() => {
    const loadKbs = async () => {
      try {
        const res = await api.get('/admin/knowledge-bases');
        setKbs(res.data);
      } catch (err) {
        console.warn('Failed to load KB segments:', err);
      }
    };
    loadKbs();
  }, []);

  // Poll for document status updates ONLY if any document is currently in a non-terminal state
  useEffect(() => {
    const hasActiveIngestion = documents.some((doc) =>
      ['processing', 'parsing', 'embedding', 'extracting_graph'].includes(doc.status)
    );

    if (!hasActiveIngestion) return;

    const interval = setInterval(async () => {
      try {
        const params: any = {};
        if (selectedKbId) {
          params.knowledge_base_id = selectedKbId;
        }
        const { data } = await api.get('/documents', { params });
        setDocuments(data.documents);
      } catch {}
    }, 3000);

    return () => clearInterval(interval);
  }, [documents, selectedKbId]);

  const handleUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setError('');
    try {
      for (const file of Array.from(files)) {
        const form = new FormData();
        form.append('file', file);
        if (selectedKbId && selectedKbId !== 'null') {
          form.append('knowledge_base_id', selectedKbId);
        }
        await api.post('/documents/upload', form, { headers: { 'Content-Type': 'multipart/form-data' } });
      }
      await loadDocs(selectedKbId);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Upload failed');
    } finally { setUploading(false); }
  };

  const handlePasteSubmit = async () => {
    if (!pasteContent.trim()) return;
    setPasting(true);
    setError('');
    try {
      await api.post('/documents/paste', {
        filename: pasteTitle.trim() || 'pasted_text.txt',
        content: pasteContent,
        knowledge_base_id: (selectedKbId && selectedKbId !== 'null') ? selectedKbId : null,
      });
      setPasteTitle('');
      setPasteContent('');
      await loadDocs(selectedKbId);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Direct paste upload failed');
    } finally {
      setPasting(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm('Delete this document and all its chunks?')) return;
    try {
      await api.delete(`/documents/${id}`);
      setDocuments((d) => d.filter((doc) => doc.id !== id));
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Delete failed');
    }
  };

  const handleDrop = (e: React.DragEvent) => { e.preventDefault(); setDragOver(false); handleUpload(e.dataTransfer.files); };

  const statusBadge = (s: string) => {
    if (s === 'ready') {
      return (
        <span className="inline-flex items-center px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-emerald-500/10 border border-emerald-500/20 text-emerald-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 mr-1.5 animate-pulse"></span>
          Ready
        </span>
      );
    }
    if (s === 'processing') {
      return (
        <span className="inline-flex items-center px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-amber-500/10 border border-amber-500/20 text-amber-400 animate-pulse">
          <span className="w-1.5 h-1.5 rounded-full bg-amber-400 mr-1.5 animate-ping"></span>
          Initializing...
        </span>
      );
    }
    if (s === 'parsing') {
      return (
        <span className="inline-flex items-center px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-cyan-500/10 border border-cyan-500/20 text-cyan-400 animate-pulse">
          <svg className="animate-spin -ml-1 mr-1.5 h-3 w-3 text-cyan-400" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
          </svg>
          Parsing Text...
        </span>
      );
    }
    if (s === 'embedding') {
      return (
        <span className="inline-flex items-center px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-blue-500/10 border border-blue-500/20 text-blue-400 animate-pulse">
          <svg className="animate-spin -ml-1 mr-1.5 h-3 w-3 text-blue-400" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
          </svg>
          Chunking & Embedding...
        </span>
      );
    }
    if (s === 'extracting_graph') {
      return (
        <span className="inline-flex items-center px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-violet-500/10 border border-violet-500/25 text-violet-400 shadow-[0_0_15px_rgba(139,92,246,0.15)] animate-pulse">
          <span className="relative flex h-2 w-2 mr-1.5">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-violet-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-violet-500"></span>
          </span>
          Extracting Graph (Neo4j)...
        </span>
      );
    }
    return (
      <span className="inline-flex items-center px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-rose-500/10 border border-rose-500/20 text-rose-400">
        <span className="w-1.5 h-1.5 rounded-full bg-rose-500 mr-1.5"></span>
        Failed
      </span>
    );
  };

  const fileIcon = (t: string) => {
    if (t === 'pdf') return '📕';
    if (t === 'md' || t === 'markdown') return '📝';
    return '📄';
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold bg-gradient-to-r from-primary-light to-accent bg-clip-text text-transparent">Documents Workspace</h1>
          <p className="text-text-secondary text-sm mt-1">Upload and manage secure intellectual property files inside your tenant vault.</p>
        </div>
        <div className="flex items-center gap-3">
          {kbs.length > 0 && (
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-text-muted uppercase tracking-wider hidden md:inline">Target Segment:</span>
              <select
                value={selectedKbId}
                onChange={(e) => setSelectedKbId(e.target.value)}
                className="input-field py-1.5 px-3 text-xs bg-surface/50 border border-border/50 focus:border-primary text-text-primary font-semibold rounded-lg"
              >
                <option value="">🌐 All Accessible Files</option>
                <option value="null">🌐 Organization Global (Public)</option>
                {kbs.map((kb) => (
                  <option key={kb.id} value={kb.id}>
                    📁 {kb.name}
                  </option>
                ))}
              </select>
            </div>
          )}
          {!isViewer && (
            <>
              <button onClick={() => fileRef.current?.click()} disabled={uploading} className="btn-primary text-xs font-bold py-2 px-4 shadow-glow flex items-center gap-1.5">
                {uploading ? 'Uploading...' : '+ Upload File'}
              </button>
              <input ref={fileRef} type="file" className="hidden" accept=".pdf,.txt,.md,.markdown" multiple onChange={(e) => handleUpload(e.target.files)} />
            </>
          )}
        </div>
      </div>

      {error && (
        <div className="p-3 bg-error/10 border border-error/20 rounded-lg text-error text-sm animate-slide-up">{error}</div>
      )}

      {/* Upload / Paste Tab Selector */}
      {!isViewer && (
        <>
          <div className="flex border-b border-border mb-6">
            <button
              onClick={() => setActiveTab('upload')}
              className={`px-5 py-3 text-sm font-semibold border-b-2 -mb-px transition-all flex items-center gap-2 ${
                activeTab === 'upload'
                  ? 'border-primary text-primary border-primary'
                  : 'border-transparent text-text-muted hover:text-text-primary'
              }`}
            >
              📂 Upload Files
            </button>
            <button
              onClick={() => setActiveTab('paste')}
              className={`px-5 py-3 text-sm font-semibold border-b-2 -mb-px transition-all flex items-center gap-2 ${
                activeTab === 'paste'
                  ? 'border-primary text-primary border-primary'
                  : 'border-transparent text-text-muted hover:text-text-primary'
              }`}
            >
              ✍️ Paste Text Content
            </button>
          </div>

          {activeTab === 'upload' ? (
            /* Drop zone */
            <div
              onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
              className={`border-2 border-dashed rounded-xl p-8 text-center transition-all duration-200 ${dragOver ? 'border-primary bg-primary/5' : 'border-border hover:border-text-muted'}`}
            >
              <div className="text-3xl mb-3 animate-bounce">📤</div>
              <p className="text-text-primary font-medium">Drag & drop files here</p>
              <p className="text-text-muted text-sm mt-1">Supports PDF, TXT, Markdown</p>
            </div>
          ) : (
            /* Paste zone */
            <div className="glass-card p-6 space-y-4 animate-fade-in border border-border/80">
              <div>
                <label className="block text-xs font-bold text-text-muted uppercase tracking-wider mb-2">Document Title / Filename</label>
                <input
                  type="text"
                  value={pasteTitle}
                  onChange={(e) => setPasteTitle(e.target.value)}
                  placeholder="e.g., Competitor Notes, Q2 Project Strategy"
                  className="input-field text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-text-muted uppercase tracking-wider mb-2">Text Content</label>
                <textarea
                  value={pasteContent}
                  onChange={(e) => setPasteContent(e.target.value)}
                  placeholder="Paste any raw text notes, transcripts, research papers, or email threads here to analyze with the multi-agent system..."
                  rows={8}
                  className="input-field text-sm font-sans resize-y"
                />
              </div>
              <div className="flex justify-end pt-2">
                <button
                  onClick={handlePasteSubmit}
                  disabled={!pasteContent.trim() || pasting}
                  className="btn-primary text-sm px-5 py-2.5 flex items-center gap-2 font-bold"
                >
                  {pasting ? (
                    <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  ) : '⚡ Ingest Paste Content'}
                </button>
              </div>
            </div>
          )}
        </>
      )}

      {/* Document list */}
      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="glass-card p-4 flex items-center gap-4">
              <div className="w-10 h-10 shimmer rounded-lg" />
              <div className="flex-1 space-y-2">
                <div className="w-48 h-4 shimmer rounded" />
                <div className="w-24 h-3 shimmer rounded" />
              </div>
            </div>
          ))}
        </div>
      ) : documents.length === 0 ? (
        <div className="glass-card p-12 text-center">
          <div className="text-4xl mb-4">📂</div>
          <h3 className="text-lg font-semibold text-text-primary mb-2">No documents yet</h3>
          <p className="text-text-secondary text-sm">Upload your first document to get started with AI-powered search</p>
        </div>
      ) : (
        <div className="space-y-2">
          {documents.map((doc, i) => (
            <div key={doc.id} className="glass-card p-4 flex items-center gap-4 hover:border-primary/20 transition-all animate-slide-up" style={{ animationDelay: `${i * 50}ms` }}>
              <div className="w-10 h-10 rounded-lg bg-surface-elevated flex items-center justify-center text-lg">{fileIcon(doc.file_type)}</div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-text-primary truncate">{doc.filename}</p>
                <div className="flex items-center gap-3 mt-1">
                  <span className="text-xs text-text-muted uppercase">{doc.file_type}</span>
                  {doc.file_size && <span className="text-xs text-text-muted">{(doc.file_size / 1024).toFixed(1)} KB</span>}
                  <span className="text-xs text-text-muted">{doc.chunk_count} chunks</span>
                </div>
              </div>
              {statusBadge(doc.status)}
              {!isViewer && (
                <button onClick={() => handleDelete(doc.id)} className="p-2 text-text-muted hover:text-error transition-colors rounded-lg hover:bg-error/5" title="Delete">
                  <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg>
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
