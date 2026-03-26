export class AppStore {
  constructor() {
    this.state = {
      session: {
        user: null,
        isAuthenticated: false,
      },
      ui: {
        badges: {
          feed: 0,
          alerts: 0,
          chats: 0,
          activity: 0,
        },
      },
    };

    this.listeners = new Map();
  }

  getState() {
    return this.state;
  }

  subscribe(slice, listener) {
    const listeners = this.listeners.get(slice) || [];
    listeners.push(listener);
    this.listeners.set(slice, listeners);

    return () => {
      const currentListeners = this.listeners.get(slice) || [];
      this.listeners.set(
        slice,
        currentListeners.filter((currentListener) => currentListener !== listener),
      );
    };
  }

  setSession(user) {
    this.state = {
      ...this.state,
      session: {
        user,
        isAuthenticated: Boolean(user),
      },
    };

    this.notify("session");
  }

  clearSession() {
    this.setSession(null);
  }

  setBadges(badges) {
    this.state = {
      ...this.state,
      ui: {
        ...this.state.ui,
        badges: {
          ...this.state.ui.badges,
          ...badges,
        },
      },
    };

    this.notify("ui");
  }

  notify(slice) {
    const listeners = this.listeners.get(slice) || [];
    listeners.forEach((listener) => {
      listener(this.state[slice]);
    });
  }
}
