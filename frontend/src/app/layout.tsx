import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'AstraRAG — Enterprise AI Copilot',
  description:
    'Enterprise Multi-Tenant Agentic Hybrid Graph RAG Platform. Secure AI-powered knowledge retrieval with citations and reasoning.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-background text-text-primary antialiased">
        {children}
      </body>
    </html>
  );
}
