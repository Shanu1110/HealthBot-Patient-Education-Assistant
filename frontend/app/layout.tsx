import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import './globals.css';

export const metadata: Metadata = {
  title: 'HealthBot — Glass-Box Clinical RAG',
  description: 'An interactive portfolio demonstration of patient education, evidence retrieval, and LangGraph telemetry.',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
