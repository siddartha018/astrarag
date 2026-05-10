/**
 * Auth store — manages authentication state with Zustand.
 */

'use client';

import { create } from 'zustand';
import api from '@/lib/api';
import type { AuthResponse, User } from '@/types';

interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;

  login: (email: string, password: string) => Promise<void>;
  register: (
    tenantName: string,
    email: string,
    password: string,
    fullName?: string
  ) => Promise<void>;
  logout: () => void;
  hydrate: () => void;
  syncProfile: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: null,
  isAuthenticated: false,
  isLoading: false,
  error: null,

  login: async (email: string, password: string) => {
    set({ isLoading: true, error: null });
    try {
      const { data } = await api.post<AuthResponse>('/auth/login', {
        email,
        password,
      });
      const user: User = {
        id: data.user_id,
        email: data.email,
        full_name: data.full_name,
        role: data.role as User['role'],
        tenant_id: data.tenant_id,
      };
      localStorage.setItem('astrarag_token', data.access_token);
      localStorage.setItem('astrarag_user', JSON.stringify(user));
      set({
        user,
        token: data.access_token,
        isAuthenticated: true,
        isLoading: false,
      });
    } catch (err: any) {
      set({
        error: err.response?.data?.detail || 'Login failed',
        isLoading: false,
      });
      throw err;
    }
  },

  register: async (
    tenantName: string,
    email: string,
    password: string,
    fullName?: string
  ) => {
    set({ isLoading: true, error: null });
    try {
      const { data } = await api.post<AuthResponse>('/auth/register', {
        tenant_name: tenantName,
        email,
        password,
        full_name: fullName,
      });
      const user: User = {
        id: data.user_id,
        email: data.email,
        full_name: data.full_name,
        role: data.role as User['role'],
        tenant_id: data.tenant_id,
      };
      localStorage.setItem('astrarag_token', data.access_token);
      localStorage.setItem('astrarag_user', JSON.stringify(user));
      set({
        user,
        token: data.access_token,
        isAuthenticated: true,
        isLoading: false,
      });
    } catch (err: any) {
      set({
        error: err.response?.data?.detail || 'Registration failed',
        isLoading: false,
      });
      throw err;
    }
  },

  logout: () => {
    localStorage.removeItem('astrarag_token');
    localStorage.removeItem('astrarag_user');
    set({ user: null, token: null, isAuthenticated: false });
  },

  hydrate: () => {
    if (typeof window !== 'undefined') {
      const token = localStorage.getItem('astrarag_token');
      const userStr = localStorage.getItem('astrarag_user');
      if (token && userStr) {
        try {
          const user = JSON.parse(userStr) as User;
          set({ user, token, isAuthenticated: true });
        } catch {
          localStorage.removeItem('astrarag_token');
          localStorage.removeItem('astrarag_user');
        }
      }
    }
  },

  syncProfile: async () => {
    try {
      const { data } = await api.get<User>('/auth/me');
      localStorage.setItem('astrarag_user', JSON.stringify(data));
      set({ user: data });
    } catch (err) {
      console.error('Failed to sync profile:', err);
    }
  },
}));
