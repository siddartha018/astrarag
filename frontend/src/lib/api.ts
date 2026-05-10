/**
 * API client — axios wrapper with JWT auth headers.
 * Proxied through Next.js rewrites to FastAPI at localhost:8000.
 */

import axios from 'axios';

const api = axios.create({
  baseURL: '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor — attach JWT token
api.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('astrarag_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// Response interceptor — handle 401s
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      if (typeof window !== 'undefined') {
        localStorage.removeItem('astrarag_token');
        localStorage.removeItem('astrarag_user');
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

export default api;
