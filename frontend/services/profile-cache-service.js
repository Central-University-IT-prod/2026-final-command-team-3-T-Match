export class ProfileCacheService {
  constructor(storage = window.localStorage) {
    this.storage = storage;
  }

  getProfile(user = {}) {
    const keys = this.buildKeys(user);

    for (const key of keys) {
      const raw = this.storage.getItem(key);
      if (!raw) {
        continue;
      }

      try {
        return JSON.parse(raw);
      } catch (error) {
        console.warn(`Failed to parse profile cache for ${key}`, error);
      }
    }

    return {};
  }

  saveProfile(user = {}, updates = {}) {
    const keys = this.buildKeys(user);
    if (keys.length === 0) {
      return {};
    }

    const current = this.getProfile(user);
    const nextProfile = { ...current, ...updates };

    keys.forEach((key) => {
      this.storage.setItem(key, JSON.stringify(nextProfile));
    });

    return nextProfile;
  }

  clearProfile(user = {}) {
    this.buildKeys(user).forEach((key) => {
      this.storage.removeItem(key);
    });
  }

  buildKeys(user = {}) {
    const keys = [];
    if (user.id) {
      keys.push(`local_profile_${user.id}`);
    }

    if (user.email) {
      keys.push(`local_profile_email_${String(user.email).toLowerCase()}`);
    }

    return keys;
  }
}
