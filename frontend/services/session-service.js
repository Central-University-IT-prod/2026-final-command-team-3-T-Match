export class SessionService {
  constructor(storage = window.localStorage) {
    this.storage = storage;
    this.tokenKey = "auth_token";
    this.userKey = "auth_user";
  }

  getToken() {
    return this.storage.getItem(this.tokenKey);
  }

  setToken(token) {
    if (token) {
      this.storage.setItem(this.tokenKey, token);
      return;
    }

    this.storage.removeItem(this.tokenKey);
  }

  getUser() {
    const raw = this.storage.getItem(this.userKey);
    if (!raw) {
      return null;
    }

    try {
      return JSON.parse(raw);
    } catch (error) {
      console.warn("Failed to parse auth user from storage", error);
      return null;
    }
  }

  setUser(user) {
    if (user) {
      this.storage.setItem(this.userKey, JSON.stringify(user));
      return;
    }

    this.storage.removeItem(this.userKey);
  }

  saveSession({ token, user }) {
    this.setToken(token);
    this.setUser(user);
  }

  updateUser(updates) {
    const currentUser = this.getUser() || {};
    const nextUser = { ...currentUser, ...updates };
    this.setUser(nextUser);
    return nextUser;
  }

  clear() {
    this.setToken(null);
    this.setUser(null);
  }

  isAuthenticated() {
    return Boolean(this.getToken());
  }
}
