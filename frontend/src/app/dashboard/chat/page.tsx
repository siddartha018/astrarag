'use client';

import { useEffect, useRef, useState } from 'react';
import { useChatStore } from '@/store/chatStore';
import type { Citation } from '@/types';

function CitationCard({ citation }: { citation: Citation }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className="p-3 bg-surface-elevated/50 border border-border rounded-lg text-xs hover:border-primary/30 transition-all cursor-pointer" onClick={() => setExpanded(!expanded)}>
      <div className="flex items-center justify-between mb-1">
        <span className="font-medium text-primary-light truncate max-w-[200px]">{citation.document_name}</span>
        <span className="text-text-muted ml-2">{(citation.score * 100).toFixed(1)}%</span>
      </div>
      <p className="text-text-secondary leading-relaxed">{expanded ? citation.content : citation.content.slice(0, 120) + (citation.content.length > 120 ? '...' : '')}</p>
    </div>
  );
}

function TypingIndicator() {
  return (
    <div className="flex items-center gap-1 px-4 py-3">
      <div className="flex gap-1">
        <span className="w-2 h-2 bg-primary rounded-full typing-dot" />
        <span className="w-2 h-2 bg-primary rounded-full typing-dot" />
        <span className="w-2 h-2 bg-primary rounded-full typing-dot" />
      </div>
      <span className="text-text-muted text-sm ml-2">Thinking...</span>
    </div>
  );
}

function AgentStepDetails({ step }: { step: any }) {
  const [open, setOpen] = useState(false);
  if (!step.details) return null;

  return (
    <div className="mt-1">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="text-[9px] text-primary hover:text-primary-light hover:underline flex items-center gap-1 font-bold uppercase tracking-wider"
      >
        <span>{open ? '▼ Hide Agent Output' : '▶ View Agent Output'}</span>
      </button>
      {open && (
        <pre className="mt-1.5 p-2 rounded-lg bg-surface border border-border/80 text-[10px] font-mono whitespace-pre-wrap max-h-48 overflow-y-auto text-text-secondary leading-normal animate-fade-in shadow-inner">
          {step.details}
        </pre>
      )}
    </div>
  );
}

function TraceObservability({ trace, isHeader = false }: { trace: any; isHeader?: boolean }) {
  const [expanded, setExpanded] = useState(true);
  if (!trace || !trace.steps) return null;

  // Find router step
  const routerStep = trace.steps.find((s: any) => s.step === 'agent_routing');
  const decision = routerStep?.decision;

  return (
    <div className={isHeader ? "w-full" : "mt-3 pt-3 border-t border-border/60"}>
      <button 
        type="button"
        onClick={() => setExpanded(!expanded)} 
        className="flex items-center gap-1.5 text-[10px] font-bold text-text-muted hover:text-primary transition-all uppercase tracking-wider"
      >
        <span>⚡ Multi-Agent Trace</span>
        <span className="px-1 py-0.5 rounded bg-surface border border-border text-[9px] font-mono">
          {trace.total_latency_ms || '...'} ms
        </span>
        <span className="text-[8px]">{expanded ? '▲' : '▼'}</span>
      </button>

      {expanded && (
        <div className="mt-2.5 pl-2 border-l border-primary/35 space-y-3.5 text-xs text-text-secondary animate-fade-in">
          {trace.steps.map((step: any, i: number) => {
            if (step.step === 'conversation') return null;
            
            let label = step.step;
            let detail = '';

            if (step.step === 'memory_context_loading') {
              label = '🧠 Memory Context';
              detail = 'Retrieved short & long term preference context';
            } else if (step.step === 'agent_routing') {
              label = '🚦 Router Agent';
              detail = `Routed query to: ${decision?.primary_agent || 'none'} ${
                decision?.secondary_agents?.length ? `(+ ${decision.secondary_agents.join(', ')})` : ''
              }`;
            } else if (step.step.startsWith('agent_') && step.step.endsWith('_execution')) {
              const agentName = step.step.split('_')[1];
              label = agentName === 'retrieval' ? '🔍 RETRIEVAL Agent' : agentName === 'graph' ? '🕸️ GRAPH Agent' : '📊 SQL Agent';
              detail = step.summary || `Executed search and analysis with ${agentName} agent.`;
            } else if (step.step === 'agent_synthesis') {
              label = '✍️ Master Synthesis';
              detail = 'Synthesized final answer via Llama (Groq)';
            }

            return (
              <div key={i} className="flex flex-col gap-0.5 border-b border-border/25 pb-2.5 last:border-0 last:pb-0">
                <div className="flex items-center justify-between font-semibold">
                  <span className="text-text-primary text-[11px]">{label}</span>
                  <span className="text-primary-light font-mono text-[9px]">{step.latency_ms} ms</span>
                </div>
                {detail && <span className="text-[10px] text-text-muted leading-relaxed">{detail}</span>}
                <AgentStepDetails step={step} />
                {step.step === 'agent_routing' && decision?.reasoning && (
                  <p className="mt-1 p-1.5 bg-surface rounded-md border border-border/60 text-[9.5px] text-text-muted leading-normal italic">
                    &ldquo;{decision.reasoning}&rdquo;
                  </p>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function ChatPage() {
  const { messages, isSending, sendMessage, newConversation, loadConversations, conversations, loadMessages, currentConversation } = useChatStore();
  const [input, setInput] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { loadConversations(); }, [loadConversations]);
  useEffect(() => { messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages]);

  const handleSend = async () => {
    if (!input.trim() || isSending) return;
    const q = input.trim();
    setInput('');
    await sendMessage(q);
    inputRef.current?.focus();
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend(); }
  };

  return (
    <div className="flex h-[calc(100vh-7rem)] gap-4">
      {/* Sidebar - conversations */}
      <div className="w-72 flex-shrink-0 glass-card flex flex-col">
        <div className="p-3 border-b border-border">
          <button onClick={newConversation} className="btn-primary w-full text-sm py-2">+ New Chat</button>
        </div>
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {conversations.length === 0 ? (
            <p className="text-text-muted text-xs text-center py-4">No conversations yet</p>
          ) : (
            conversations.map((conv) => (
              <button key={conv.id} onClick={() => loadMessages(conv.id)}
                className={`w-full text-left p-2.5 rounded-lg text-sm transition-all truncate ${currentConversation === conv.id ? 'bg-primary/10 text-primary-light border border-primary/20' : 'text-text-secondary hover:bg-surface-elevated hover:text-text-primary'}`}>
                {conv.title || 'Untitled'}
              </button>
            ))
          )}
        </div>
      </div>

      {/* Chat area */}
      <div className="flex-1 glass-card flex flex-col">
        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 ? (
            <div className="flex-1 flex items-center justify-center h-full">
              <div className="text-center">
                <div className="w-16 h-16 rounded-2xl bg-gradient-primary shadow-glow mx-auto mb-4 flex items-center justify-center">
                  <span className="text-2xl">⚡</span>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-2">AstraRAG Assistant</h3>
                <p className="text-text-secondary max-w-md">Ask questions about your uploaded documents. I&apos;ll retrieve relevant information and provide cited answers.</p>
                <div className="mt-6 flex flex-wrap gap-2 justify-center">
                  {['Summarize my documents', 'What technologies are mentioned?', 'Find key concepts'].map((s) => (
                    <button key={s} onClick={() => { setInput(s); }} className="btn-secondary text-xs py-1.5 px-3">{s}</button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'} animate-slide-up`}>
                <div className={`max-w-[75%] ${msg.role === 'user' ? 'bg-primary/20 border border-primary/30' : 'bg-surface-elevated border border-border'} rounded-xl p-4`}>
                  {/* For assistant messages, render the Multi-Agent Trace at the top of the bubble */}
                  {msg.role === 'assistant' && msg.trace && msg.trace.steps && (
                    <div className="mb-3 pb-3 border-b border-border/60">
                      <TraceObservability trace={msg.trace} isHeader={true} />
                    </div>
                  )}

                  {msg.content && (
                    <p className="text-sm text-text-primary whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                  )}

                  {msg.citations && msg.citations.length > 0 && (
                    <div className="mt-3 pt-3 border-t border-border space-y-2">
                      <p className="text-xs font-medium text-text-muted uppercase tracking-wider">Sources</p>
                      {msg.citations.map((cit, i) => <CitationCard key={i} citation={cit} />)}
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
          {isSending && <TypingIndicator />}
          <div ref={messagesEndRef} />
        </div>

        {/* Input */}
        <div className="p-4 border-t border-border">
          <div className="flex gap-2 items-end">
            <textarea ref={inputRef} value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={handleKeyDown}
              placeholder="Ask a question about your documents..." rows={1}
              className="input-field resize-none min-h-[44px] max-h-32"
              style={{ height: 'auto', overflow: 'hidden' }}
              onInput={(e) => { const t = e.target as HTMLTextAreaElement; t.style.height = 'auto'; t.style.height = t.scrollHeight + 'px'; }}
            />
            <button onClick={handleSend} disabled={!input.trim() || isSending} className="btn-primary px-4 py-3 flex-shrink-0">
              {isSending ? (
                <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              ) : (
                <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" /></svg>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
