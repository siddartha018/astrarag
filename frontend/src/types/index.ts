/**
 * TypeScript interfaces for the AstraRAG frontend.
 */

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  role: 'admin' | 'editor' | 'viewer';
  tenant_id: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user_id: string;
  tenant_id: string;
  role: string;
  email: string;
  full_name: string | null;
}

export interface Document {
  id: string;
  filename: string;
  file_type: string;
  file_size: number | null;
  chunk_count: number;
  status: 'processing' | 'ready' | 'failed';
  created_at: string;
}

export interface Citation {
  document_id: string;
  document_name: string;
  chunk_id: string;
  content: string;
  score: number;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  citations: Citation[];
  trace: Record<string, any>;
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string | null;
  created_at: string;
  messages: ChatMessage[];
}

export interface ChatResponse {
  answer: string;
  conversation_id: string;
  message_id: string;
  citations: Citation[];
  trace: Record<string, any>;
}
