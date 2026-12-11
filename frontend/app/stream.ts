export const API = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').replace(/\/+$/, '');

export type Source = {
  id: number;
  title: string;
  url: string;
  snippet: string;
  score: number | null;
  domain_badge: string;
};

export type NodeStatus = {
  type: 'node_status';
  node: string;
  status: 'running' | 'completed';
  latency_ms: number;
  decision?: string;
};

export type Metrics = {
  ttft_ms?: number | null;
  total_latency_ms?: number | null;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  estimated_cost_usd?: number | null;
  faithfulness_score?: number | null;
};

export type StreamEvent =
  | NodeStatus
  | ({ type: 'metrics' } & Metrics)
  | { type: 'evidence'; sources: Source[] }
  | { type: 'token'; text: string }
  | { type: 'run'; mode: 'starter_replay' | 'request'; model: string | null }
  | { type: 'error'; message: string }
  | { type: 'done' };

export async function* readStream(response: Response): AsyncGenerator<StreamEvent> {
  if (response.status === 429) throw new Error('Rate limit reached. Try again in a minute.');
  if (response.status === 422) throw new Error('Enter a question of up to 500 characters.');
  if (!response.ok || !response.body || !response.headers.get('content-type')?.startsWith('text/event-stream')) {
    throw new Error('HealthBot is unavailable. Please try again.');
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  let data: string[] = [];
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += value;
      let newline = buffer.indexOf('\n');
      while (newline !== -1) {
        const line = buffer.slice(0, newline).replace(/\r$/, '');
        buffer = buffer.slice(newline + 1);
        if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''));
        if (line === '' && data.length) {
          const event: StreamEvent = JSON.parse(data.join('\n'));
          data = [];
          yield event;
          if (event.type === 'done') return;
        }
        newline = buffer.indexOf('\n');
      }
    }
    throw new Error('The answer stream ended early. Please try again.');
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
