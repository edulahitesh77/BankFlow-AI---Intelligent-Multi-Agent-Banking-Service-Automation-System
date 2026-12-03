// Read the token from stdin so it never appears in process arguments or logs.
const input = await new Promise((resolve) => {
  let data = '';
  process.stdin.on('data', chunk => { data += chunk; });
  process.stdin.on('end', () => resolve(JSON.parse(data)));
});
const socket = new WebSocket(`${input.mode==="https"?"wss":"ws"}://127.0.0.1:${input.port}/ws/agents/monitoring`, ["bankflow",input.token]);
const timeout = setTimeout(() => { socket.close(); process.exit(1); }, 10000);
socket.addEventListener('message', event => {
  try {
    const snapshot = JSON.parse(event.data);
    if (!snapshot || typeof snapshot !== 'object') throw new Error('Invalid snapshot');
    clearTimeout(timeout);
    socket.close();
    console.log('WebSocket monitoring stream: PASS');
  } catch {
    clearTimeout(timeout);
    socket.close();
    process.exit(1);
  }
});
socket.addEventListener('error', () => { clearTimeout(timeout); process.exit(1); });
