'use strict';
// Network access of a hosted or public site, loaded before app.js on those pages only. The single-file
// report never includes this file, so it makes no request. Every request goes to the page's own origin.
// On a gated site a 401 means the session has ended, so the page goes to the gate's sign-in page.
// A public site gets a copy of this file without the gated site's lines, which are marked (twasr.report._GATED_ONLY).
window.TWASR_HOSTED = (function () {
  async function get(path, signal) {
    const response = await fetch(path, { credentials: 'same-origin', signal });
    // gated-only {
    if (response.status === 401) {
      location.href = '/__signin' + location.hash; // the gate returns to this view after sign-in
      throw new Error('signed out');
    }
    // } gated-only
    if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
    return response;
  }
  const json = async (path) => (await get(path)).json();
  return {
    // gated-only {
    signOut: '/__signout',
    // } gated-only
    index: () => json('data/index.json'),
    clips: () => json('data/clips.json'),
    // One clip's reference, alignments and raw outputs. The viewer keeps the result.
    text: (video, id) => json(`data/text/${encodeURIComponent(video)}/${encodeURIComponent(id)}.json`),
    // gated-only {
    // A blob: URL plays without HTTP range requests, which Safari needs for audio and Cloudflare Pages
    // does not answer. The caller revokes it; `signal` aborts the download.
    async audio(video, id, signal) {
      const response = await get(`audio/${encodeURIComponent(video)}/${encodeURIComponent(id)}.flac`, signal);
      const blob = await response.blob();
      return URL.createObjectURL(blob.type === 'audio/flac' ? blob : new Blob([blob], { type: 'audio/flac' }));
    },
    // } gated-only
  };
})();
