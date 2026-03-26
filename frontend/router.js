export default class Router {
  constructor({ routes, onRouteChange, isAuthenticated }) {
    this.routes = new Map(routes.map((route) => [route.path, route]));
    this.onRouteChange = onRouteChange;
    this.isAuthenticated = isAuthenticated;
    this.currentCleanup = null;

    this.handleHashChange = this.handleHashChange.bind(this);
    this.handleDocumentClick = this.handleDocumentClick.bind(this);
  }

  init() {
    window.addEventListener("hashchange", this.handleHashChange);
    document.addEventListener("click", this.handleDocumentClick);

    if (!window.location.hash && window.location.pathname === "/") {
      this.navigate("/", { replace: true });
      return;
    }

    this.handleHashChange();
  }

  destroy() {
    window.removeEventListener("hashchange", this.handleHashChange);
    document.removeEventListener("click", this.handleDocumentClick);
    this.runCleanup();
  }

  navigate(path, { replace = false } = {}) {
    const nextHash = `#${path}`;

    if (replace) {
      window.history.replaceState(null, "", nextHash);
      this.handleHashChange();
      return;
    }

    if (window.location.hash === nextHash) {
      this.handleHashChange();
      return;
    }

    window.location.hash = path;
  }

  back(fallback = "/feed") {
    if (window.history.length > 1) {
      window.history.back();
      return;
    }

    this.navigate(fallback, { replace: true });
  }

  getCurrentLocation() {
    const rawPath = window.location.hash.replace(/^#/, "") || window.location.pathname || "/";
    const [pathname = "/", queryString = ""] = rawPath.split("?");

    return {
      rawPath,
      pathname: pathname || "/",
      query: new URLSearchParams(queryString),
    };
  }

  async handleHashChange() {
    const location = this.getCurrentLocation();
    const route = this.routes.get(location.pathname) || this.routes.get("/");

    if (!route) {
      return;
    }

    if (route.publicOnly && this.isAuthenticated()) {
      this.navigate("/feed", { replace: true });
      return;
    }

    if (route.requiresAuth && !this.isAuthenticated()) {
      this.navigate("/login", { replace: true });
      return;
    }

    const renderRoute = async () => {
      this.runCleanup();
      const cleanup = await this.onRouteChange(route, location);
      this.currentCleanup = typeof cleanup === "function" ? cleanup : null;
    };

    if (typeof document.startViewTransition === "function") {
      const transition = document.startViewTransition(() => renderRoute());
      try {
        await transition.finished;
      } catch (error) {
        console.warn("View transition failed", error);
      }
      return;
    }

    await renderRoute();
  }

  handleDocumentClick(event) {
    const backTrigger = event.target.closest("[data-action='go-back']");
    if (backTrigger) {
      event.preventDefault();
      const fallback = backTrigger.getAttribute("data-back-fallback") || "/feed";
      this.back(fallback);
      return;
    }

    const link = event.target.closest("[data-link]");
    if (!link) {
      return;
    }

    event.preventDefault();
    const path = link.getAttribute("data-link");

    if (path) {
      this.navigate(path);
    }
  }

  runCleanup() {
    if (typeof this.currentCleanup === "function") {
      this.currentCleanup();
      this.currentCleanup = null;
    }
  }
}
