// offline-handler.js
export function initOfflineHandler(toastManager) {
  window.addEventListener("offline", () => {
    toastManager.show("Нет подключения к интернету", "error");
  });

  window.addEventListener("online", () => {
    toastManager.show("Подключение восстановлено", "success");
  });
}
