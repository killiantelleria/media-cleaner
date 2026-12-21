// Stand-in for the sign-in helper the page expects. The example gate uses the browser's password prompt, so there is nothing to do.
window.KNAS = { patchFetch() {}, init() { return Promise.resolve(); }, whenSignedOut: null, noticeTarget: '' };
