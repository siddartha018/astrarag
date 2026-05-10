'use client';

import { useEffect, useState } from 'react';
import api from '@/lib/api';

interface Employee {
  id: string;
  email: string;
  full_name: string | null;
  role: string;
  created_at: string;
  kb_ids?: string[];
}

export default function UsersAdminPage() {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [loading, setLoading] = useState(true);
  const [showInviteModal, setShowInviteModal] = useState(false);

  // Knowledge Base segment assignment states
  const [kbs, setKbs] = useState<{ id: string; name: string }[]>([]);
  const [selectedKbIds, setSelectedKbIds] = useState<string[]>([]);

  // Form states
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState('viewer');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // Edit / Delete states
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [editingEmployee, setEditingEmployee] = useState<Employee | null>(null);
  const [editingRole, setEditingRole] = useState('viewer');
  const [editingKbIds, setEditingKbIds] = useState<string[]>([]);

  const fetchEmployees = async () => {
    setLoading(true);
    try {
      const res = await api.get('/admin/employees');
      setEmployees(res.data);
    } catch (err: any) {
      console.error('Failed to load employees:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchEmployees();
    const fetchKbs = async () => {
      try {
        const res = await api.get('/admin/knowledge-bases');
        setKbs(res.data);
      } catch (err) {
        console.warn('Failed to load KB segments:', err);
      }
    };
    fetchKbs();
  }, []);

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    setSubmitting(true);

    try {
      await api.post('/admin/employees', {
        email,
        full_name: fullName,
        password,
        role,
        kb_ids: role === 'admin' ? [] : selectedKbIds,
      });
      setSuccess('Employee successfully invited to organization!');
      setEmail('');
      setFullName('');
      setPassword('');
      setRole('viewer');
      setSelectedKbIds([]);
      setTimeout(() => {
        setShowInviteModal(false);
        setSuccess('');
        fetchEmployees();
      }, 1500);
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      if (Array.isArray(detail)) {
        setError(detail.map((d: any) => `${d.loc?.join('.') || 'Validation'}: ${d.msg}`).join(', '));
      } else if (typeof detail === 'object' && detail !== null) {
        setError(JSON.stringify(detail));
      } else {
        setError(detail || 'Failed to register employee.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleSaveRole = async () => {
    if (!editingEmployee) return;
    try {
      await api.put(`/admin/employees/${editingEmployee.id}`, {
        full_name: editingEmployee.full_name,
        role: editingRole,
        kb_ids: editingRole === 'admin' ? [] : editingKbIds,
      });
      setEditingEmployee(null);
      setEditingKbIds([]);
      fetchEmployees();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to update employee role.');
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.delete(`/admin/employees/${id}`);
      setDeletingId(null);
      fetchEmployees();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to delete user.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header section */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold bg-gradient-to-r from-primary-light to-accent bg-clip-text text-transparent">
            Users & Organization Directory
          </h1>
          <p className="text-text-secondary text-sm mt-1">
            Invite employees, manage profiles, and allocate access roles across your organization.
          </p>
        </div>
        <button
          onClick={() => setShowInviteModal(true)}
          className="btn-primary flex items-center justify-center gap-2 self-start sm:self-auto shadow-glow font-semibold text-sm py-2.5 px-5"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
          </svg>
          Invite Employee
        </button>
      </div>

      {/* Directory Table */}
      <div className="glass-card overflow-hidden">
        {loading ? (
          <div className="p-12 flex flex-col items-center justify-center space-y-3">
            <div className="w-10 h-10 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
            <p className="text-text-secondary text-xs font-medium">Resolving tenant registry...</p>
          </div>
        ) : employees.length === 0 ? (
          <div className="p-12 text-center text-text-secondary">
            <p className="text-sm">No employees registered yet.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-border/40 bg-surface/30">
                  <th className="p-4 text-xs font-bold text-text-muted uppercase tracking-wider">Employee Name</th>
                  <th className="p-4 text-xs font-bold text-text-muted uppercase tracking-wider">Email Address</th>
                  <th className="p-4 text-xs font-bold text-text-muted uppercase tracking-wider">Authorization Role</th>
                  <th className="p-4 text-xs font-bold text-text-muted uppercase tracking-wider">Date Joined</th>
                  <th className="p-4 text-xs font-bold text-text-muted uppercase tracking-wider text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/20">
                {employees.map((emp) => (
                  <tr key={emp.id} className="hover:bg-surface/40 transition-colors">
                    <td className="p-4 text-sm font-semibold text-text-primary">
                      {emp.full_name || <span className="text-text-muted italic">No name provided</span>}
                    </td>
                    <td className="p-4 text-sm text-text-secondary font-mono">{emp.email}</td>
                    <td className="p-4 text-sm">
                      <span
                        className={`inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold border ${
                          emp.role === 'admin'
                            ? 'bg-rose-500/10 border-rose-500/25 text-rose-400'
                            : emp.role === 'editor'
                            ? 'bg-amber-500/10 border-amber-500/25 text-amber-400'
                            : 'bg-emerald-500/10 border-emerald-500/25 text-emerald-400'
                        }`}
                      >
                        {emp.role.toUpperCase()}
                      </span>
                    </td>
                    <td className="p-4 text-sm text-text-secondary">
                      {new Date(emp.created_at).toLocaleDateString(undefined, {
                        year: 'numeric',
                        month: 'short',
                        day: 'numeric',
                      })}
                    </td>
                    <td className="p-4 text-sm text-right space-x-2">
                      <button
                        onClick={() => {
                          setEditingEmployee(emp);
                          setEditingRole(emp.role);
                          setEditingKbIds(emp.kb_ids || []);
                        }}
                        className="text-primary-light hover:text-primary hover:underline font-semibold text-xs"
                      >
                        Edit Role
                      </button>
                      <button
                        onClick={() => setDeletingId(emp.id)}
                        className="text-error hover:text-red-400 font-semibold text-xs ml-2"
                      >
                        Revoke Access
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Invite Employee Modal */}
      {showInviteModal && (
        <div className="fixed inset-0 bg-background/60 backdrop-blur-md z-50 flex items-center justify-center p-4">
          <div className="glass-card w-full max-w-md p-6 relative animate-fade-in border border-border/60">
            <h3 className="text-lg font-bold text-text-primary mb-4">Invite New Employee</h3>

            {error && (
              <div className="p-3 mb-4 text-xs font-semibold bg-error/10 border border-error/25 text-error rounded-lg">
                ⚠️ {error}
              </div>
            )}
            {success && (
              <div className="p-3 mb-4 text-xs font-semibold bg-success/10 border border-success/25 text-success rounded-lg">
                ✅ {success}
              </div>
            )}

            <form onSubmit={handleInvite} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-text-secondary uppercase mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g. John Doe"
                  className="input-field py-2 px-3 text-sm w-full bg-surface/50 border border-border/50 focus:border-primary text-text-primary"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-text-secondary uppercase mb-1">Email Address</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="john.doe@company.com"
                  className="input-field py-2 px-3 text-sm w-full bg-surface/50 border border-border/50 focus:border-primary text-text-primary"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-text-secondary uppercase mb-1">Secure Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="input-field py-2 px-3 text-sm w-full bg-surface/50 border border-border/50 focus:border-primary text-text-primary"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-text-secondary uppercase mb-1">Authorization Role</label>
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                  className="input-field py-2 px-3 text-sm w-full bg-surface/50 border border-border/50 focus:border-primary text-text-primary capitalize"
                >
                  <option value="viewer">Viewer (Can query assigned KBs)</option>
                  <option value="editor">Editor (Can query & upload to KBs)</option>
                  <option value="admin">Administrator (Full administrative power)</option>
                </select>
              </div>

              {role !== 'admin' && kbs.length > 0 && (
                <div className="space-y-2 animate-fade-in">
                  <label className="block text-xs font-bold text-text-secondary uppercase">
                    Granted KB Segments Access
                  </label>
                  <div className="border border-border/40 rounded-xl divide-y divide-border/20 bg-surface/10 overflow-hidden max-h-[160px] overflow-y-auto p-2 space-y-1.5">
                    {kbs.map((kb) => (
                      <label key={kb.id} className="flex items-center gap-3 px-2.5 py-1.5 hover:bg-surface/30 rounded-lg cursor-pointer transition-colors">
                        <input
                          type="checkbox"
                          checked={selectedKbIds.includes(kb.id)}
                          onChange={() => {
                            setSelectedKbIds((prev) =>
                              prev.includes(kb.id) ? prev.filter((id) => id !== kb.id) : [...prev, kb.id]
                            );
                          }}
                          className="rounded border-border bg-surface text-primary focus:ring-primary w-4 h-4 transition-all"
                        />
                        <div className="flex-1 min-w-0">
                          <p className="text-xs font-semibold text-text-primary truncate">📁 {kb.name}</p>
                        </div>
                      </label>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="px-4 py-2 text-xs font-semibold text-text-secondary hover:text-text-primary transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="btn-primary text-xs font-bold py-2 px-4 shadow-glow"
                >
                  {submitting ? 'Registering...' : 'Invite Employee'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Role Modal */}
      {editingEmployee && (
        <div className="fixed inset-0 bg-background/60 backdrop-blur-md z-50 flex items-center justify-center p-4">
          <div className="glass-card w-full max-w-sm p-6 relative border border-border/60">
            <h3 className="text-lg font-bold text-text-primary mb-1">Edit Employee Role</h3>
            <p className="text-xs text-text-secondary mb-4">Modify permissions for {editingEmployee.full_name || editingEmployee.email}</p>

            <div className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-text-secondary uppercase mb-1">Permission Level</label>
                <select
                  value={editingRole}
                  onChange={(e) => setEditingRole(e.target.value)}
                  className="input-field py-2 px-3 text-sm w-full bg-surface/50 border border-border/50 focus:border-primary text-text-primary capitalize"
                >
                  <option value="viewer">Viewer</option>
                  <option value="editor">Editor</option>
                  <option value="admin">Administrator</option>
                </select>
              </div>

              {/* Assign Knowledge Base Segments */}
              {editingRole !== 'admin' && kbs.length > 0 && (
                <div>
                  <label className="block text-xs font-bold text-text-secondary uppercase mb-2">
                    Allocate KB Segments ({editingKbIds.length} Selected)
                  </label>
                  <div className="grid grid-cols-1 gap-2 max-h-[160px] overflow-y-auto bg-surface/30 p-3 rounded-lg border border-border/30">
                    {kbs.map((kb) => (
                      <label
                        key={kb.id}
                        className="flex items-center gap-2.5 p-2 bg-surface/50 rounded-md border border-border/20 cursor-pointer hover:bg-surface-elevated/40 hover:border-border/40 transition-all select-none"
                      >
                        <input
                          type="checkbox"
                          checked={editingKbIds.includes(kb.id)}
                          onChange={() => {
                            setEditingKbIds((prev) =>
                              prev.includes(kb.id) ? prev.filter((id) => id !== kb.id) : [...prev, kb.id]
                            );
                          }}
                          className="rounded border-border bg-surface text-primary focus:ring-primary w-4 h-4 transition-all"
                        />
                        <div className="flex-1 min-w-0">
                          <p className="text-xs font-semibold text-text-primary truncate">📁 {kb.name}</p>
                        </div>
                      </label>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setEditingEmployee(null)}
                  className="px-4 py-2 text-xs font-semibold text-text-secondary hover:text-text-primary transition-colors"
                >
                  Cancel
                </button>
                <button
                  onClick={handleSaveRole}
                  className="btn-primary text-xs font-bold py-2 px-4 shadow-glow"
                >
                  Save Changes
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Access Revocation Confirmation */}
      {deletingId && (
        <div className="fixed inset-0 bg-background/60 backdrop-blur-md z-50 flex items-center justify-center p-4">
          <div className="glass-card w-full max-w-sm p-6 relative border border-error/30">
            <h3 className="text-lg font-bold text-error mb-2">Revoke Access Permission?</h3>
            <p className="text-xs text-text-secondary leading-relaxed mb-6">
              This action will permanently revoke this user's API login sessions and delete their record. This cannot be undone.
            </p>

            <div className="flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setDeletingId(null)}
                className="px-4 py-2 text-xs font-semibold text-text-secondary hover:text-text-primary transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => handleDelete(deletingId)}
                className="px-4 py-2 text-xs font-semibold rounded-lg bg-error/15 text-error hover:bg-error/30 transition-all border border-error/20"
              >
                Yes, Revoke Access
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
