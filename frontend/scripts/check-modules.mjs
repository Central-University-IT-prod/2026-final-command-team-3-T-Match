const modules = [
  "../router.js",
  "../utils.js",
  "../services/api-service.js",
  "../services/badge-service.js",
  "../services/profile-cache-service.js",
  "../services/session-service.js",
  "../store/app-store.js",
  "../components/toast-manager.js",
  "../components/base-modal.js",
  "../components/report-modal.js",
  "../components/explanation-modal.js",
  "../components/layout.js",
  "../components/swipe-cards.js",
  "../pages/onboarding.js",
  "../pages/login.js",
  "../pages/register.js",
  "../pages/feed.js",
  "../pages/chats.js",
  "../pages/chat.js",
  "../pages/activity.js",
  "../pages/profile.js",
  "../pages/alerts.js",
  "../pages/external_profile.js",
  "../app.js"
];

for (const modulePath of modules) {
  await import(new URL(modulePath, import.meta.url));
}

console.log(`Checked ${modules.length} frontend modules.`);
