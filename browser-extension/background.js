chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "Fake News Detection-check",
    title: 'Check with Fake News Detection: "%s"',
    contexts: ["selection"]
  });
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId === "Fake News Detection-check" && info.selectionText) {
    chrome.storage.local.set({ selectedText: info.selectionText }, () => {
      chrome.action.openPopup();
    });
  }
});
