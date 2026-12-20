async function offscreen() {
  if (!chrome.offscreen?.createDocument || !chrome.offscreen?.hasDocument) throw new Error('Cette version du navigateur ne prend pas en charge le document offscreen requis. Mettez Edge à jour.');
  if (!(await chrome.offscreen.hasDocument())) {
    await chrome.offscreen.createDocument({url: 'offscreen.html', reasons: ['USER_MEDIA'], justification: 'Capturer et mesurer le flux audio de l’onglet choisi.'});
  }
}
chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (message.target !== 'worker') return;
  (async () => {
    if (message.type === 'stop') {
      if (await chrome.offscreen.hasDocument()) {
        await chrome.runtime.sendMessage({target: 'offscreen', type: 'stop'});
        await chrome.offscreen.closeDocument();
      }
      return {status: 'Capture arrêtée.'};
    }
    if (message.type !== 'start') throw new Error('Commande inconnue.');
    if (await chrome.offscreen.hasDocument()) throw new Error('Une capture est déjà active. Arrêtez-la d’abord.');
    const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
    if (!tab?.id) throw new Error('Aucun onglet actif.');
    const streamId = await chrome.tabCapture.getMediaStreamId({targetTabId: tab.id});
    await offscreen();
    const result = await chrome.runtime.sendMessage({target: 'offscreen', type: 'start', streamId, port: message.port, token: message.token});
    if (result?.error) { await chrome.offscreen.closeDocument(); throw new Error(result.error); }
    return {status: 'Capture démarrée. Mesures dans la console du document offscreen.'};
  })().then(respond).catch(error => respond({error: String(error)}));
  return true;
});
