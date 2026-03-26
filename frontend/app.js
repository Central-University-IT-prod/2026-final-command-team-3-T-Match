import Router from "./router.js";
import { APIService, extractAccessToken } from "./services/api-service.js";
import { BadgeService } from "./services/badge-service.js";
import { SessionService } from "./services/session-service.js";
import { AppStore } from "./store/app-store.js";
import { ToastManager } from "./components/toast-manager.js";
import { ReportModal } from "./components/report-modal.js";
import { ExplanationModal } from "./components/explanation-modal.js";
import { MatchOverlay } from "./components/match-overlay.js";
import { initOfflineHandler } from "./scripts/offline-handler.js";
import { onboardingPage } from "./pages/onboarding.js";
import { loginPage } from "./pages/login.js";
import { registerPage } from "./pages/register.js";
import { feedPage } from "./pages/feed.js";
import { chatsPage } from "./pages/chats.js";
import { chatPage } from "./pages/chat.js";
import { activityPage } from "./pages/activity.js";
import { profilePage } from "./pages/profile.js";
import { alertsPage } from "./pages/alerts.js";
import { externalProfilePage } from "./pages/external_profile.js";

const routes = [
  { path: "/", page: onboardingPage, publicOnly: true, title: "Название — Онбординг" },
  { path: "/login", page: loginPage, publicOnly: true, title: "Название — Вход" },
  { path: "/register", page: registerPage, publicOnly: true, title: "Название — Регистрация" },
  { path: "/feed", page: feedPage, requiresAuth: true, title: "Название — Подбор" },
  { path: "/chats", page: chatsPage, requiresAuth: true, title: "Название — Чаты" },
  { path: "/chat", page: chatPage, requiresAuth: true, title: "Название — Диалог" },
  { path: "/activity", page: activityPage, requiresAuth: true, title: "Название — Активность" },
  { path: "/profile", page: profilePage, requiresAuth: true, title: "Название — Профиль" },
  { path: "/alerts", page: alertsPage, requiresAuth: true, title: "Название — Уведомления" },
  { path: "/external_profile", page: externalProfilePage, requiresAuth: true, title: "Название — Профиль" },
];

export function createApp() {
  const sessionService = new SessionService(window.localStorage);
  const badgeService = new BadgeService();
  const store = new AppStore();
  const toastManager = new ToastManager();
  const reportModal = new ReportModal({ toastManager });
  const explanationModal = new ExplanationModal();
  const matchOverlay = new MatchOverlay();

  // Listen for global connectivity changes
  initOfflineHandler(toastManager);

  // Global error handling
  window.addEventListener("unhandledrejection", (event) => {
    console.error("Unhandled promise rejection:", event.reason);
    const message = event.reason?.message || "Произошла непредвиденная ошибка.";
    // Don't show toast for "Aborted" errors if they are already handled or silent
    if (message !== "Aborted") {
        toastManager.show(message, "error");
    }
  });

  const app = {
    store,
    services: {
      badgeService,
      sessionService,
    },
    ui: {
      explanationModal,
      reportModal,
      toastManager,
      matchOverlay,
    },
    actions: {},
    router: null,
  };

  const apiService = new APIService({
    sessionService,
    onSessionUpdate: (user) => {
      store.setSession(user);
    },
    onUnauthorized: () => {
      sessionService.clear();
      store.clearSession();

      if (app.router) {
        app.router.navigate("/login", { replace: true });
      }
    },
  });

  app.services.apiService = apiService;
  store.setSession(sessionService.getUser());

  let lastSwipeAt = 0;
  const SWIPE_COOLDOWN_MS = 2000;
  let swipeInFlight = false;

  app.actions = {
    async login(credentials) {
      const result = await apiService.login(credentials);
      persistSession(result);
      return result;
    },

    async register(payload) {
      const result = await apiService.register(payload);
      persistSession(result);
      return result;
    },

    async initializeSession() {
      try {
        const result = await apiService.refresh();
        persistSession(result);
        return result;
      } catch (error) {
        sessionService.clear();
        store.clearSession();
        return null;
      }
    },

    async logout() {
      try {
        await apiService.logout();
      } catch (error) {
        console.warn("Logout request failed", error);
      } finally {
        sessionService.clear();
        store.clearSession();
      }
    },

    async loadBadges() {
      const badges = await badgeService.getCounts();
      store.setBadges(badges);
      return badges;
    },

    async sendSwipeAction(targetUserId, actionType, recommendationId = null) {
      if (swipeInFlight) {
        return null;
      }
      swipeInFlight = true;

      try {
        const now = Date.now();
        const sinceLast = now - lastSwipeAt;
        if (sinceLast < SWIPE_COOLDOWN_MS) {
          await new Promise((resolve) => setTimeout(resolve, SWIPE_COOLDOWN_MS - sinceLast));
        }
        lastSwipeAt = Date.now();
        return await apiService.sendAction(targetUserId, actionType, recommendationId);
      } finally {
        swipeInFlight = false;
      }
    },

    async loadMyProfile() {
      const profile = await apiService.getCurrentUser();
      sessionService.setUser(profile);
      store.setSession(profile);
      return profile;
    },

    async updateCurrentUser(updates) {
      const profile = await apiService.updateCurrentUser(updates);
      sessionService.updateUser(profile);
      store.setSession(sessionService.getUser());
      return profile;
    },

    async uploadMyPhoto(file) {
      const response = await apiService.uploadMyPhoto(file);
      sessionService.updateUser(response.user);
      store.setSession(sessionService.getUser());
      return response;
    },

    async loadMyTransactions(params) {
      return apiService.getMyTransactions(params);
    },

    async updateTransactionVisibility(transactionId, isVisible) {
      return apiService.updateTransactionVisibility(transactionId, isVisible);
    },

    async loadMyActions(params) {
      return apiService.getMyActions(params);
    },

    async loadConversations(params) {
      return apiService.getConversations(params);
    },

    async loadConversation(conversationId) {
      return apiService.getConversation(conversationId);
    },

    async loadConversationMessages(conversationId, params) {
      return apiService.getConversationMessages(conversationId, params);
    },

    async sendConversationMessage(conversationId, messageText) {
      return apiService.sendConversationMessage(conversationId, messageText);
    },

    openConversationSocket(conversationId) {
      return apiService.createConversationWebSocket(conversationId);
    },

    async blockUser(blockedUserId, reason = null) {
      return apiService.blockUser(blockedUserId, reason);
    },

    async loadMyBlocks(params) {
      return apiService.getMyBlocks(params);
    },

    async deleteBlock(blockId) {
      return apiService.deleteBlock(blockId);
    },

    async loadNextRecommendation() {
      const recommendation = await apiService.getNextRecommendation();
      return apiService.markRecommendationShown(recommendation.id);
    },
  };

  function persistSession(result) {
    const token = extractAccessToken(result);
    const user = result.user || sessionService.getUser();
    sessionService.saveSession({ token, user });
    store.setSession(user);
  }

  async function renderRoute(route, location) {
    const root = document.getElementById("app");
    if (!root) {
      return null;
    }

    document.title = route.title || "Название";

    const pageContext = {
      ...app,
      root,
      route: location,
    };

    root.innerHTML = route.page.render(pageContext);
    window.scrollTo(0, 0);

    if (typeof route.page.init === "function") {
      return route.page.init(pageContext);
    }

    return null;
  }

  const router = new Router({
    routes,
    isAuthenticated: () => store.getState().session.isAuthenticated,
    onRouteChange: renderRoute,
  });

  app.router = router;

  const boot = async () => {
    await app.actions.initializeSession();

    try {
      await app.actions.loadBadges();
    } catch (error) {
      console.warn("Failed to load badges", error);
    }

    router.init();
  };

  boot();

  return app;
}

if (typeof document !== "undefined") {
  createApp();
}
