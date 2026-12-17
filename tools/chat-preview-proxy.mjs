import http from 'node:http';
import { fileURLToPath } from 'node:url';

const upstream = 'https://timetableplanner.adiserio.workers.dev';
const previewOrigins = new Set(['http://127.0.0.1:5501', 'http://localhost:5501']);

export function createChatPreviewProxy() {
  return http.createServer(async (request, response) => {
    const send = (status, body, headers = {}) => {
      response.writeHead(status, {
        'Content-Type': 'application/json',
        'Cache-Control': 'no-store',
        ...headers,
      });
      response.end(body);
    };
    if (request.socket.remoteAddress !== '127.0.0.1' || !previewOrigins.has(request.headers.origin)) {
      return send(403, JSON.stringify({ error: 'Use the local timetable preview.' }));
    }
    if (!['/chat','/chat/'].includes(request.url) || request.method !== 'POST') {
      return send(405, JSON.stringify({ error: 'Use POST /chat.' }));
    }
    try {
      const chunks = [];
      let length = 0;
      for await (const chunk of request) {
        length += chunk.length;
        if (length > 16000) return send(413, JSON.stringify({ error: 'Timetable rules request is too large.' }));
        chunks.push(chunk);
      }
      const body = Buffer.concat(chunks).toString('utf8');
      if (JSON.parse(body)?.action !== 'timetable-rules') {
        return send(403, JSON.stringify({ error: 'This connection supports timetable rules only.' }));
      }
      const headers = { Origin: upstream, 'Content-Type': 'application/json' };
      const browserCookie = request.headers.cookie?.match(/(?:^|;\s*)subject_planner_browser=([a-f0-9-]{36})(?:;|$)/i);
      if (browserCookie) headers.Cookie = `subject_planner_browser=${browserCookie[1]}`;
      const result = await fetch(`${upstream}/chat`, {
        method: 'POST', headers, body, redirect: 'error', signal: AbortSignal.timeout(85000),
      });
      const resultBody = await result.text();
      if (!result.headers.get('Content-Type')?.includes('application/json') || !resultBody.trim()) {
        return send(502, JSON.stringify({ error: `The hosted AI service returned an invalid response (HTTP ${result.status}).` }));
      }
      const cookies = result.headers.getSetCookie();
      send(result.status, resultBody, cookies.length ? { 'Set-Cookie': cookies } : {});
    } catch {
      send(502, JSON.stringify({ error: 'The local preview could not connect to the hosted AI service. Please try again shortly.' }));
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const server = createChatPreviewProxy();
  server.on('error', error => { console.error(error.message); process.exitCode = 1; });
  server.listen(5502, '127.0.0.1', () => console.log('Timetable AI preview proxy listening on 127.0.0.1:5502'));
}
