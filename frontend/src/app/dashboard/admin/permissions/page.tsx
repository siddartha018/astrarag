'use client';

import { useEffect, useRef, useState } from 'react';
import api from '@/lib/api';

interface Employee {
  id: string;
  email: string;
  full_name: string | null;
  role: string;
}

interface KnowledgeBase {
  id: string;
  name: string;
  description: string | null;
  document_count: number;
  user_count: number;
  user_ids?: string[];
}

export default function PermissionsAdminPage() {
  const [kbs, setKbs] = useState<KnowledgeBase[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [loading, setLoading] = useState(true);

  // Creation states
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newKbName, setNewKbName] = useState('');
  const [newKbDesc, setNewKbDesc] = useState('');
  const [creating, setCreating] = useState(false);

  // Assignment states
  const [activeKb, setActiveKb] = useState<KnowledgeBase | null>(null);
  const [selectedUserIds, setSelectedUserIds] = useState<string[]>([]);
  const [savingPermissions, setSavingPermissions] = useState(false);

  // Deletion state
  const [deletingKbId, setDeletingKbId] = useState<string | null>(null);

  // Ingestion (upload & paste) states
  const [ingestKb, setIngestKb] = useState<KnowledgeBase | null>(null);
  const [ingestTab, setIngestTab] = useState<'upload' | 'paste' | 'manage'>('upload');
  const [fileError, setFileError] = useState('');
  const [fileSuccess, setFileSuccess] = useState('');
  const [ingesting, setIngesting] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dragActive, setDragActive] = useState(false);

  // Paste fields
  const [pasteTitle, setPasteTitle] = useState('');
  const [pasteContent, setPasteContent] = useState('');

  const handleUploadFiles = async (files: FileList | null) => {
    if (!files || files.length === 0 || !ingestKb) return;
    setIngesting(true);
    setFileError('');
    setFileSuccess('');

    try {
      for (const file of Array.from(files)) {
        const form = new FormData();
        form.append('file', file);
        form.append('knowledge_base_id', ingestKb.id);
        await api.post('/documents/upload', form, {
          headers: { 'Content-Type': 'multipart/form-data' },
        });
      }
      setFileSuccess('Files ingested successfully!');
      setTimeout(() => {
        setIngestKb(null);
        setFileSuccess('');
        fetchData();
      }, 1500);
    } catch (err: any) {
      setFileError(err.response?.data?.detail || 'Inbound document ingestion failed.');
    } finally {
      setIngesting(false);
    }
  };

  const handlePasteSubmit = async () => {
    if (!pasteContent.trim() || !ingestKb) return;
    setIngesting(true);
    setFileError('');
    setFileSuccess('');

    try {
      await api.post('/documents/paste', {
        filename: pasteTitle.trim() || 'pasted_text.txt',
        content: pasteContent,
        knowledge_base_id: ingestKb.id,
      });
      setPasteTitle('');
      setPasteContent('');
      setFileSuccess('Text content integrated successfully!');
      setTimeout(() => {
        setIngestKb(null);
        setFileSuccess('');
        fetchData();
      }, 1500);
    } catch (err: any) {
      setFileError(err.response?.data?.detail || 'Text integration failed.');
    } finally {
      setIngesting(false);
    }
  };  // Document CRUD & Management inside category
  const [segmentDocs, setSegmentDocs] = useState<any[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(false);
  const [editingDocId, setEditingDocId] = useState<string | null>(null);

  // Edit document form states
  const [editFilename, setEditFilename] = useState('');
  const [editKbId, setEditKbId] = useState('');
  const [editContent, setEditContent] = useState('');
  const [updatingDoc, setUpdatingDoc] = useState(false);

  const fetchSegmentDocs = async (kbId: string) => {
    setLoadingDocs(true);
    try {
      const { data } = await api.get('/documents', {
        params: { knowledge_base_id: kbId },
      });
      setSegmentDocs(data.documents || []);
    } catch (err) {
      console.error('Failed to load segment documents:', err);
    } finally {
      setLoadingDocs(false);
    }
  };

  useEffect(() => {
    if (ingestKb && ingestTab === 'manage') {
      fetchSegmentDocs(ingestKb.id);
    }
  }, [ingestKb, ingestTab]);

  const handleDeleteSegmentDoc = async (docId: string) => {
    if (!confirm('Are you sure you want to permanently delete this document and all its chunks?')) return;
    try {
      await api.delete(`/documents/${docId}`);
      setSegmentDocs((prev) => prev.filter((d) => d.id !== docId));
      fetchData(); // Reload main segments grid count!
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to delete document.');
    }
  };

  const handleSaveDocEdit = async (docId: string) => {
    setUpdatingDoc(true);
    try {
      const payload: any = {
        filename: editFilename,
        knowledge_base_id: editKbId === 'public' ? '' : editKbId,
      };
      if (editContent.trim()) {
        payload.content = editContent;
      }
      await api.put(`/documents/${docId}`, payload);
      
      setEditingDocId(null);
      setEditFilename('');
      setEditKbId('');
      setEditContent('');
      
      if (ingestKb) {
        fetchSegmentDocs(ingestKb.id);
      }
      fetchData(); // Reload main grid count!
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to update document.');
    } finally {
      setUpdatingDoc(false);
    }
  };


  const fetchData = async () => {
    setLoading(true);
    try {
      const [kbsRes, empRes] = await Promise.all([
        api.get('/admin/knowledge-bases'),
        api.get('/admin/employees'),
      ]);
      setKbs(kbsRes.data);
      setEmployees(empRes.data);
    } catch (err) {
      console.error('Failed to load access details:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleCreateKb = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newKbName.trim()) return;
    setCreating(true);

    try {
      await api.post('/admin/knowledge-bases', {
        name: newKbName,
        description: newKbDesc,
      });
      setNewKbName('');
      setNewKbDesc('');
      setShowCreateModal(false);
      fetchData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to create knowledge base.');
    } finally {
      setCreating(false);
    }
  };

  const openAssignmentDrawer = (kb: KnowledgeBase) => {
    setActiveKb(kb);
    setSelectedUserIds(kb.user_ids || []);
  };

  const handleToggleUser = (userId: string) => {
    setSelectedUserIds((prev) =>
      prev.includes(userId) ? prev.filter((id) => id !== userId) : [...prev, userId]
    );
  };

  const handleSaveAssignments = async () => {
    if (!activeKb) return;
    setSavingPermissions(true);
    try {
      await api.post(`/admin/knowledge-bases/${activeKb.id}/assign-users`, {
        user_ids: selectedUserIds,
      });
      setActiveKb(null);
      setSelectedUserIds([]);
      fetchData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to update user assignments.');
    } finally {
      setSavingPermissions(false);
    }
  };

  const handleDeleteKb = async (id: string) => {
    try {
      await api.delete(`/admin/knowledge-bases/${id}`);
      setDeletingKbId(null);
      fetchData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to delete knowledge base segment.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header segment */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold bg-gradient-to-r from-primary-light to-accent bg-clip-text text-transparent">
            Knowledge Base Access Matrix
          </h1>
          <p className="text-text-secondary text-sm mt-1">
            Segment your documents into logical knowledge bases and configure strict permission barriers for employees.
          </p>
        </div>
        <button
          onClick={() => setShowCreateModal(true)}
          className="btn-primary flex items-center justify-center gap-2 self-start sm:self-auto shadow-glow font-semibold text-sm py-2.5 px-5"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
          </svg>
          New KB Segment
        </button>
      </div>

      {/* Grid of KB folders */}
      {loading ? (
        <div className="p-12 flex flex-col items-center justify-center space-y-3">
          <div className="w-10 h-10 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
          <p className="text-text-secondary text-xs font-medium">Analyzing organizational schemas...</p>
        </div>
      ) : kbs.length === 0 ? (
        <div className="glass-card p-12 text-center text-text-secondary max-w-lg mx-auto">
          <svg className="w-12 h-12 mx-auto text-text-muted mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
          </svg>
          <h3 className="text-sm font-semibold text-text-primary mb-1">No Knowledge Bases created</h3>
          <p className="text-xs mb-4">Create your first isolated folder segment to divide organizational documents.</p>
          <button
            onClick={() => setShowCreateModal(true)}
            className="btn-primary text-xs font-semibold py-2 px-4 shadow-glow"
          >
            Create KB Segment
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
          {kbs.map((kb) => (
            <div key={kb.id} className="glass-card p-5 flex flex-col justify-between hover:border-primary/30 transition-all duration-300 relative group">
              <button
                onClick={() => setDeletingKbId(kb.id)}
                className="absolute top-4 right-4 text-text-muted hover:text-error opacity-0 group-hover:opacity-100 transition-opacity p-1 rounded hover:bg-surface/50"
                title="Delete Folder Segment"
              >
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
              </button>

              <div className="space-y-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-lg bg-primary/10 border border-primary/25 flex items-center justify-center text-primary-light flex-shrink-0">
                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z" />
                    </svg>
                  </div>
                  <div>
                    <h3 className="font-bold text-text-primary text-base truncate pr-6">{kb.name}</h3>
                    <p className="text-xs text-text-muted">ID: {kb.id.substring(0, 8)}...</p>
                  </div>
                </div>

                <p className="text-xs text-text-secondary leading-relaxed min-h-[36px] line-clamp-2">
                  {kb.description || <span className="text-text-muted italic">No segment description configured.</span>}
                </p>

                {/* Info badges */}
                <div className="flex items-center gap-4 pt-2">
                  <div className="flex items-center gap-1.5 text-xs text-text-secondary font-medium">
                    <svg className="w-4 h-4 text-text-muted" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                    </svg>
                    <span>{kb.document_count} Documents</span>
                  </div>
                  <div className="flex items-center gap-1.5 text-xs text-text-secondary font-medium">
                    <svg className="w-4 h-4 text-text-muted" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z" />
                    </svg>
                    <span>{kb.user_count} Users</span>
                  </div>
                </div>
              </div>

              <div className="pt-4 mt-4 border-t border-border/20 flex gap-3">
                <button
                  onClick={() => {
                    setSelectedUserIds(kb.user_ids || []);
                    setActiveKb(kb);
                  }}
                  className="flex-1 btn-secondary text-xs font-bold py-2 hover:bg-surface-elevated flex items-center justify-center gap-1.5 border border-border/40"
                >
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4" />
                  </svg>
                  Access Toggles
                </button>
                <button
                  onClick={() => {
                    setIngestKb(kb);
                    setIngestTab('upload');
                    setFileError('');
                    setFileSuccess('');
                  }}
                  className="flex-1 px-3 py-2 text-xs font-bold bg-primary/10 border border-primary/25 hover:bg-primary/20 text-primary-light rounded-lg flex items-center justify-center gap-1.5 transition-all"
                >
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                  </svg>
                  Ingest Docs
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Creation Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-background/60 backdrop-blur-md z-50 flex items-center justify-center p-4">
          <div className="glass-card w-full max-w-md p-6 relative animate-fade-in border border-border/60">
            <h3 className="text-lg font-bold text-text-primary mb-4">Create Isolated KB Segment</h3>

            <form onSubmit={handleCreateKb} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-text-secondary uppercase mb-1">Knowledge Base Name</label>
                <input
                  type="text"
                  required
                  value={newKbName}
                  onChange={(e) => setNewKbName(e.target.value)}
                  placeholder="e.g. Legal & Compliance Docs"
                  className="input-field py-2 px-3 text-sm w-full bg-surface/50 border border-border/50 focus:border-primary text-text-primary"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-text-secondary uppercase mb-1">Description</label>
                <textarea
                  value={newKbDesc}
                  onChange={(e) => setNewKbDesc(e.target.value)}
                  placeholder="Summarize what files belong in this secure folder..."
                  rows={3}
                  className="input-field py-2 px-3 text-sm w-full bg-surface/50 border border-border/50 focus:border-primary text-text-primary resize-none"
                />
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 text-xs font-semibold text-text-secondary hover:text-text-primary transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="btn-primary text-xs font-bold py-2 px-4 shadow-glow"
                >
                  {creating ? 'Creating Segment...' : 'Create Segment'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Slideout Assignment Side Drawer / Modal */}
      {activeKb && (
        <div className="fixed inset-0 bg-background/60 backdrop-blur-sm z-50 flex items-center justify-end">
          <div className="w-full max-w-md h-full bg-surface-elevated border-l border-border p-6 shadow-2xl flex flex-col justify-between animate-slide-in">
            <div className="space-y-6 overflow-y-auto pr-1 flex-1">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="text-lg font-bold text-text-primary">Configure Access: {activeKb.name}</h3>
                  <p className="text-xs text-text-secondary mt-1">Select which employees inside your organization can search and query this document segment.</p>
                </div>
                <button
                  onClick={() => {
                    setActiveKb(null);
                    setSelectedUserIds([]);
                  }}
                  className="text-text-muted hover:text-text-primary p-1.5 hover:bg-surface/50 rounded-lg transition-colors"
                >
                  <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>

              {/* Checklist box */}
              <div className="space-y-3 pt-2">
                <label className="block text-xs font-bold text-text-secondary uppercase">Organizations Employees Directory</label>
                <div className="border border-border/40 rounded-xl divide-y divide-border/20 bg-surface/10 overflow-hidden max-h-[420px] overflow-y-auto">
                  {employees.filter(e => e.role !== 'admin').length === 0 ? (
                    <div className="p-8 text-center text-xs text-text-muted italic">
                      No non-admin employees registered yet. Invite some under Users page first! Note: Admins automatically retain access.
                    </div>
                  ) : (
                    employees.filter(e => e.role !== 'admin').map((emp) => {
                      const isChecked = selectedUserIds.includes(emp.id);
                      return (
                        <div
                          key={emp.id}
                          onClick={() => handleToggleUser(emp.id)}
                          className="flex items-center justify-between p-3 hover:bg-surface/40 cursor-pointer transition-colors"
                        >
                          <div className="min-w-0 pr-4">
                            <p className="text-sm font-semibold text-text-primary truncate">
                              {emp.full_name || <span className="text-text-muted italic font-normal">Unnamed Profile</span>}
                            </p>
                            <p className="text-xs text-text-muted truncate font-mono">{emp.email}</p>
                          </div>
                          <div
                            className={`w-5 h-5 rounded-md border flex items-center justify-center transition-all ${
                              isChecked
                                ? 'bg-primary border-primary text-white shadow-glow'
                                : 'border-border hover:border-text-muted bg-surface/50'
                            }`}
                          >
                            {isChecked && (
                              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                              </svg>
                            )}
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            </div>

            <div className="pt-6 border-t border-border/30 flex gap-3 mt-6">
              <button
                type="button"
                onClick={() => {
                  setActiveKb(null);
                  setSelectedUserIds([]);
                }}
                className="w-full py-2.5 rounded-lg border border-border/50 text-xs font-bold text-text-secondary hover:text-text-primary hover:bg-surface/40 transition-all"
              >
                Cancel
              </button>
              <button
                onClick={handleSaveAssignments}
                disabled={savingPermissions}
                className="w-full btn-primary text-xs font-bold py-2.5 shadow-glow"
              >
                {savingPermissions ? 'Saving Permissions...' : 'Apply Mappings'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Deletion Warning Dialog */}
      {deletingKbId && (
        <div className="fixed inset-0 bg-background/60 backdrop-blur-md z-50 flex items-center justify-center p-4">
          <div className="glass-card w-full max-w-sm p-6 relative border border-error/30">
            <h3 className="text-lg font-bold text-error mb-2">Delete KB Segment?</h3>
            <p className="text-xs text-text-secondary leading-relaxed mb-6">
              Deletions remove this segment category from your workspace. All documents associated with it will return to global, unsegmented public views.
            </p>

            <div className="flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setDeletingKbId(null)}
                className="px-4 py-2 text-xs font-semibold text-text-secondary hover:text-text-primary transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => handleDeleteKb(deletingKbId)}
                className="px-4 py-2 text-xs font-semibold rounded-lg bg-error/15 text-error hover:bg-error/30 transition-all border border-error/20"
              >
                Yes, Delete Segment
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Dynamic Ingestion Modal */}
      {ingestKb && (
        <div className="fixed inset-0 bg-background/60 backdrop-blur-md z-50 flex items-center justify-center p-4">
          <div className="glass-card w-full max-w-md p-6 relative border border-border/60 animate-fade-in">
            {/* Header */}
            <div className="flex items-center justify-between mb-4 pb-2 border-b border-b-border/20">
              <div>
                <h3 className="text-base font-bold text-text-primary">Ingest & Manage: {ingestKb.name}</h3>
                <p className="text-xs text-text-muted mt-1">Ingest direct files/notes or manage mapped segment documents.</p>
              </div>
              <button
                onClick={() => {
                  setIngestKb(null);
                  setEditingDocId(null);
                }}
                className="text-text-muted hover:text-text-primary p-1 rounded-lg transition-colors"
              >
                <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>

            {/* Error / Success states */}
            {fileError && (
              <div className="mb-4 p-3 text-xs font-semibold bg-error/10 border border-error/25 text-error rounded-lg">
                ⚠️ {fileError}
              </div>
            )}
            {fileSuccess && (
              <div className="mb-4 p-3 text-xs font-semibold bg-success/10 border border-success/25 text-success rounded-lg animate-pulse">
                ✅ {fileSuccess}
              </div>
            )}

            {/* Tabs */}
            <div className="flex gap-1.5 p-1 bg-surface/30 border border-border/20 rounded-xl mb-4">
              <button
                type="button"
                onClick={() => setIngestTab('upload')}
                className={`flex-1 py-1.5 text-xs font-bold rounded-lg transition-all ${
                  ingestTab === 'upload'
                    ? 'bg-surface-elevated text-primary-light border border-border/20 shadow-sm'
                    : 'text-text-secondary hover:text-text-primary'
                }`}
              >
                Upload
              </button>
              <button
                type="button"
                onClick={() => setIngestTab('paste')}
                className={`flex-1 py-1.5 text-xs font-bold rounded-lg transition-all ${
                  ingestTab === 'paste'
                    ? 'bg-surface-elevated text-primary-light border border-border/20 shadow-sm'
                    : 'text-text-secondary hover:text-text-primary'
                }`}
              >
                Paste Text
              </button>
              <button
                type="button"
                onClick={() => setIngestTab('manage')}
                className={`flex-1 py-1.5 text-xs font-bold rounded-lg transition-all ${
                  ingestTab === 'manage'
                    ? 'bg-surface-elevated text-primary-light border border-border/20 shadow-sm'
                    : 'text-text-secondary hover:text-text-primary'
                }`}
              >
                Manage Files
              </button>
            </div>

            {/* Tab content: File Uploader */}
            {ingestTab === 'upload' && (
              <div
                onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
                onDragLeave={() => setDragActive(false)}
                onDrop={(e) => { e.preventDefault(); setDragActive(false); handleUploadFiles(e.dataTransfer.files); }}
                onClick={() => fileInputRef.current?.click()}
                className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all ${
                  dragActive
                    ? 'border-primary bg-primary/5 scale-[0.99]'
                    : 'border-border/50 hover:border-primary/50 hover:bg-surface/10'
                }`}
              >
                <input
                  type="file"
                  multiple
                  ref={fileInputRef}
                  onChange={(e) => handleUploadFiles(e.target.files)}
                  className="hidden"
                />
                <div className="w-12 h-12 bg-primary/10 border border-primary/25 rounded-xl flex items-center justify-center mx-auto mb-3 text-primary-light">
                  <svg className="w-6 h-6 animate-pulse" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
                  </svg>
                </div>
                <h4 className="text-xs font-bold text-text-primary">Drag & drop files here</h4>
                <p className="text-[10px] text-text-muted mt-1">Accepts PDF, TXT, MD up to 25MB (Click to browse)</p>
              </div>
            )}

            {/* Tab content: Direct Paste */}
            {ingestTab === 'paste' && (
              <div className="space-y-3 animate-fade-in">
                <div>
                  <input
                    type="text"
                    value={pasteTitle}
                    onChange={(e) => setPasteTitle(e.target.value)}
                    placeholder="Document Title (e.g. Legal_Disclaimer.txt)"
                    className="input-field py-1.5 px-3 text-xs w-full bg-surface/50 border border-border/50 text-text-primary focus:border-primary"
                  />
                </div>
                <div>
                  <textarea
                    rows={4}
                    value={pasteContent}
                    onChange={(e) => setPasteContent(e.target.value)}
                    placeholder="Paste your compliance rules, text notes, or snippets here..."
                    className="input-field py-2 px-3 text-xs w-full bg-surface/50 border border-border/50 text-text-primary resize-none focus:border-primary"
                  />
                </div>
                <button
                  type="button"
                  disabled={ingesting || !pasteContent.trim()}
                  onClick={handlePasteSubmit}
                  className="w-full btn-primary text-xs font-bold py-2 shadow-glow flex items-center justify-center gap-2"
                >
                  {ingesting ? (
                    <>
                      <div className="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                      Parsing and Integrating...
                    </>
                  ) : (
                    'Integrate Text Content'
                  )}
                </button>
              </div>
            )}

            {/* Tab content: Manage Segment Files (CRUD Operations) */}
            {ingestTab === 'manage' && (
              <div className="space-y-3 max-h-[350px] overflow-y-auto pr-1 animate-fade-in">
                {loadingDocs ? (
                  <div className="p-8 text-center flex flex-col items-center justify-center gap-2">
                    <div className="w-6 h-6 border-2 border-primary border-t-transparent rounded-full animate-spin" />
                    <p className="text-[10px] text-text-muted">Scanning folder contents...</p>
                  </div>
                ) : segmentDocs.length === 0 ? (
                  <div className="p-8 text-center text-xs text-text-muted italic">
                    This KB segment is currently empty. Try uploading some files or pasting text!
                  </div>
                ) : (
                  segmentDocs.map((doc) => {
                    const isEditing = editingDocId === doc.id;
                    return (
                      <div key={doc.id} className="p-3 rounded-lg border border-border/30 bg-surface/20 space-y-2">
                        {/* Header of doc row */}
                        <div className="flex items-center justify-between gap-2">
                          <div className="min-w-0 flex-1">
                            <h4 className="text-xs font-bold text-text-primary truncate" title={doc.filename}>{doc.filename}</h4>
                            <p className="text-[10px] text-text-muted">
                              {doc.file_size ? `${(doc.file_size / 1024).toFixed(1)} KB` : 'N/A'} • {doc.file_type.toUpperCase()}
                            </p>
                          </div>
                          
                          {/* Row actions */}
                          <div className="flex items-center gap-1.5 flex-shrink-0">
                            <button
                              type="button"
                              onClick={() => {
                                if (isEditing) {
                                  setEditingDocId(null);
                                } else {
                                  setEditingDocId(doc.id);
                                  setEditFilename(doc.filename);
                                  setEditKbId(ingestKb.id);
                                  setEditContent('');
                                }
                              }}
                              className={`p-1.5 rounded transition-colors ${
                                isEditing
                                  ? 'bg-primary/25 text-primary-light'
                                  : 'bg-surface/40 hover:bg-surface/80 text-text-secondary hover:text-text-primary'
                              }`}
                              title="Edit/Reassign/Rewrite"
                            >
                              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
                              </svg>
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeleteSegmentDoc(doc.id)}
                              className="p-1.5 rounded bg-surface/40 hover:bg-error/15 text-text-muted hover:text-error transition-colors"
                              title="Delete permanently"
                            >
                              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                              </svg>
                            </button>
                          </div>
                        </div>

                        {/* Inline sub-form for Editing */}
                        {isEditing && (
                          <div className="pt-2.5 border-t border-border/20 space-y-2.5">
                            {/* Rename */}
                            <div>
                              <label className="block text-[9px] font-bold text-text-muted uppercase mb-1">Document Title</label>
                              <input
                                type="text"
                                value={editFilename}
                                onChange={(e) => setEditFilename(e.target.value)}
                                className="input-field py-1 px-2.5 text-xs w-full bg-surface/60 border border-border/40 text-text-primary focus:border-primary"
                              />
                            </div>

                            {/* Move category */}
                            <div>
                              <label className="block text-[9px] font-bold text-text-muted uppercase mb-1">Mapped KB Segment</label>
                              <select
                                value={editKbId}
                                onChange={(e) => setEditKbId(e.target.value)}
                                className="input-field py-1 px-2.5 text-xs w-full bg-surface/60 border border-border/40 text-text-primary focus:border-primary"
                              >
                                <option value="public">🌐 Public Category (Unsegmented)</option>
                                {kbs.map((k) => (
                                  <option key={k.id} value={k.id}>📁 {k.name}</option>
                                ))}
                              </select>
                            </div>

                            {/* Overwrite contents (textarea) */}
                            <div>
                              <div className="flex items-center justify-between mb-1">
                                <label className="block text-[9px] font-bold text-text-muted uppercase">Overwrite Text Contents</label>
                                <span className="text-[8px] text-text-muted italic">(Optional, leave empty to preserve)</span>
                              </div>
                              <textarea
                                rows={3}
                                value={editContent}
                                onChange={(e) => setEditContent(e.target.value)}
                                placeholder="Paste new content to completely re-index and re-embed..."
                                className="input-field py-1.5 px-2 text-xs w-full bg-surface/60 border border-border/40 text-text-primary resize-none focus:border-primary"
                              />
                            </div>

                            {/* Save action buttons */}
                            <div className="flex gap-2 justify-end pt-1">
                              <button
                                type="button"
                                onClick={() => setEditingDocId(null)}
                                className="px-2.5 py-1 rounded border border-border/40 text-[10px] font-bold text-text-secondary hover:text-text-primary transition-colors"
                              >
                                Cancel
                              </button>
                              <button
                                type="button"
                                disabled={updatingDoc || !editFilename.trim()}
                                onClick={() => handleSaveDocEdit(doc.id)}
                                className="btn-primary px-3 py-1 text-[10px] font-bold shadow-glow flex items-center gap-1"
                              >
                                {updatingDoc ? 'Saving...' : 'Apply Edits'}
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
