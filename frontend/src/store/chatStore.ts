/**
 * Chat store — manages chat state with Zustand.
 */

'use client';

import { create } from 'zustand';
import api from '@/lib/api';
import type { ChatMessage, ChatResponse, Conversation } from '@/types';

interface ChatState {
  conversations: Conversation[];
  currentConversation: string | null;
  messages: ChatMessage[];
  isLoading: boolean;
  isSending: boolean;
  error: string | null;

  loadConversations: () => Promise<void>;
  loadMessages: (conversationId: string) => Promise<void>;
  sendMessage: (query: string) => Promise<ChatResponse | null>;
  newConversation: () => void;
  setCurrentConversation: (id: string) => void;
}

export const useChatStore = create<ChatState>((set, get) => ({
  conversations: [],
  currentConversation: null,
  messages: [],
  isLoading: false,
  isSending: false,
  error: null,

  loadConversations: async () => {
    set({ isLoading: true });
    try {
      const { data } = await api.get('/chat/history');
      set({ conversations: data.conversations, isLoading: false });
    } catch (err: any) {
      set({ error: 'Failed to load conversations', isLoading: false });
    }
  },

  loadMessages: async (conversationId: string) => {
    set({ isLoading: true, currentConversation: conversationId });
    try {
      const { data } = await api.get(`/chat/${conversationId}`);
      set({ messages: data.messages || [], isLoading: false });
    } catch (err: any) {
      set({ error: 'Failed to load messages', isLoading: false });
    }
  },

  sendMessage: async (query: string) => {
    const state = get();
    const token = typeof window !== 'undefined' ? localStorage.getItem('astrarag_token') : null;

    // Add user message optimistically
    const userMessage: ChatMessage = {
      id: `temp-user-${Date.now()}`,
      role: 'user',
      content: query,
      citations: [],
      trace: {},
      created_at: new Date().toISOString(),
    };

    // Add placeholder assistant message that will stream its tokens
    const assistantMessageId = `temp-assistant-${Date.now()}`;
    const assistantMessagePlaceholder: ChatMessage = {
      id: assistantMessageId,
      role: 'assistant',
      content: '',
      citations: [],
      trace: {},
      created_at: new Date().toISOString(),
    };

    set({
      messages: [...state.messages, userMessage, assistantMessagePlaceholder],
      isSending: true,
      error: null,
    });

    try {
      const response = await fetch('/api/v1/chat/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': token ? `Bearer ${token}` : '',
        },
        body: JSON.stringify({
          query,
          conversation_id: state.currentConversation,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to initiate message streaming');
      }

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error('ReadableStream not supported by browser');
      }

      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        
        // Retain any partial line in the buffer
        buffer = lines.pop() || '';

        for (const line of lines) {
          const cleanLine = line.trim();
          if (!cleanLine.startsWith('data: ')) continue;

          try {
            const parsed = JSON.parse(cleanLine.slice(6));

            if (parsed.type === 'conversation') {
              set({ currentConversation: parsed.data.conversation_id });
            } else if (parsed.type === 'trace') {
              set((s) => ({
                messages: s.messages.map((m) =>
                  m.id === assistantMessageId ? { ...m, trace: parsed.data } : m
                ),
              }));
            } else if (parsed.type === 'token') {
              set((s) => ({
                messages: s.messages.map((m) =>
                  m.id === assistantMessageId ? { ...m, content: m.content + parsed.data } : m
                ),
              }));
            } else if (parsed.type === 'citations') {
              set((s) => ({
                messages: s.messages.map((m) =>
                  m.id === assistantMessageId ? { ...m, citations: parsed.data } : m
                ),
              }));
            } else if (parsed.type === 'done') {
              set((s) => ({
                messages: s.messages.map((m) =>
                  m.id === assistantMessageId
                    ? { ...m, content: parsed.data, trace: parsed.trace || m.trace }
                    : m
                ),
                isSending: false,
              }));
            }
          } catch (e) {
            // Ignore parse issues from partial segments
          }
        }
      }

      set({ isSending: false });
      // Reload chat history list so titles populate
      get().loadConversations();
      return null;
    } catch (err: any) {
      set({
        error: err.message || 'Failed to send message',
        isSending: false,
      });
      // Filter out empty assistant placeholder on immediate failures
      set((s) => ({
        messages: s.messages.filter(
          (m) => m.id !== assistantMessageId || m.content.length > 0
        ),
      }));
      return null;
    }
  },

  newConversation: () => {
    set({ currentConversation: null, messages: [] });
  },

  setCurrentConversation: (id: string) => {
    set({ currentConversation: id });
  },
}));
