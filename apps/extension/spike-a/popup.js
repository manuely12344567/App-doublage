const status = document.querySelector('#status');
async function send(message) {
  try { const result = await chrome.runtime.sendMessage(message); status.textContent = result?.error || result?.status || 'Commande envoyée.'; }
  catch (error) { status.textContent = String(error); }
}
document.querySelector('#start').onclick = () => {
  const port = Number(document.querySelector('#port').value);
  const token = document.querySelector('#token').value;
  if (!Number.isInteger(port) || port < 1024 || port > 65535 || !token) { status.textContent = 'Indiquez un port valide et le jeton.'; return; }
  send({target: 'worker', type: 'start', port, token});
};
document.querySelector('#stop').onclick = () => send({target: 'worker', type: 'stop'});
