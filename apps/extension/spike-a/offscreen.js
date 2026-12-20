let context, stream, socket, node, nextPlayback = 0, sequence = 0, received = 0, lastSequence = -1, rtts = [], timer;
function stop() {
  clearInterval(timer); timer = null;
  if (node) { node.disconnect(); node.port.onmessage = null; node = null; }
  if (stream) { stream.getTracks().forEach(track => track.stop()); stream = null; }
  if (socket) { const s = socket; socket = null; s.onclose = null; s.close(); }
  if (context) { context.close(); context = null; }
}
function report() {
  if (!rtts.length) return;
  const sorted = [...rtts].sort((a,b) => a-b);
  console.log(JSON.stringify({type:'metrics', samples:rtts.length, received, median_ms:sorted[Math.floor(sorted.length * .5)], p95_ms:sorted[Math.floor(sorted.length * .95)], max_ms:sorted.at(-1), last_sequence:lastSequence}));
  rtts = [];
}
async function start(m) {
  sequence = 0; received = 0; lastSequence = -1; rtts = []; nextPlayback = 0;
  stream = await navigator.mediaDevices.getUserMedia({audio: {mandatory: {chromeMediaSource: 'tab', chromeMediaSourceId: m.streamId}}, video: false});
  stream.getAudioTracks()[0].addEventListener('ended', stop);
  socket = new WebSocket(`ws://127.0.0.1:${m.port}`); socket.binaryType = 'arraybuffer';
  await new Promise((resolve, reject) => { const timeout = setTimeout(() => reject(new Error('Connexion expirée')), 5000); socket.onopen = () => { clearTimeout(timeout); resolve(); }; socket.onerror = () => { clearTimeout(timeout); reject(new Error('Connexion au serveur impossible')); }; });
  socket.send(JSON.stringify({type:'hello', token:m.token, version:1}));
  await new Promise((resolve, reject) => { const timeout = setTimeout(() => reject(new Error('Authentification expirée')), 5000); socket.onmessage = event => { clearTimeout(timeout); try { if (JSON.parse(event.data).type === 'ready') resolve(); else reject(new Error('Authentification refusée')); } catch { reject(new Error('Réponse serveur invalide')); } }; socket.onclose = () => { clearTimeout(timeout); reject(new Error('Connexion fermée pendant authentification')); }; });
  socket.onclose = () => { console.error('Connexion interrompue'); stop(); };
  context = new AudioContext(); await context.audioWorklet.addModule('processor.js');
  const source = context.createMediaStreamSource(stream); node = new AudioWorkletNode(context, 'capture-processor');
  // A silent output keeps the worklet running without playing the captured source directly.
  const silence = context.createGain(); silence.gain.value = 0; source.connect(node).connect(silence).connect(context.destination);
  node.port.onmessage = ({data}) => {
    if (!socket || socket.readyState !== WebSocket.OPEN) return;
    if (socket.bufferedAmount > 64000) { console.warn('Trame abandonnée : congestion'); return; }
    const packet = new ArrayBuffer(12 + data.byteLength), view = new DataView(packet);
    view.setUint32(0, sequence++, true); view.setFloat64(4, performance.now(), true); new Uint8Array(packet, 12).set(new Uint8Array(data)); socket.send(packet);
  };
  socket.onmessage = ({data}) => {
    if (!(data instanceof ArrayBuffer) || data.byteLength !== 652 || !context) return;
    const view = new DataView(data), seq = view.getUint32(0, true); rtts.push(performance.now() - view.getFloat64(4, true));
    if (lastSequence >= 0 && seq !== lastSequence + 1) console.warn('Séquence manquante ou désordonnée', lastSequence, seq);
    lastSequence = seq; received++;
    const buffer = context.createBuffer(1, 320, 16000), samples = buffer.getChannelData(0);
    for (let i = 0; i < 320; i++) samples[i] = view.getInt16(12 + i * 2, true) / 32768;
    const playback = context.createBufferSource(); playback.buffer = buffer; playback.connect(context.destination);
    nextPlayback = Math.max(nextPlayback, context.currentTime + .04); playback.start(nextPlayback); nextPlayback += .02;
  };
  timer = setInterval(report, 10000);
}
chrome.runtime.onMessage.addListener((m, sender, respond) => {
  if (m.target !== 'offscreen') return;
  if (m.type === 'stop') { report(); stop(); respond({status:'Arrêté'}); return; }
  if (m.type === 'start') { start(m).then(() => respond({status:'OK'})).catch(e => { stop(); respond({error:String(e)}); }); return true; }
});
