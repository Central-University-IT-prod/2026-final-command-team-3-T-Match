export function escapeHtml(value = "") {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function formatBadgeCount(count = 0) {
  if (!count) {
    return "";
  }

  return count > 99 ? "99+" : String(count);
}

export function readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

export function buildDisplayName(parts = []) {
  const name = parts
    .map((part) => String(part || "").trim())
    .filter(Boolean)
    .join(" ");

  return name || "Пользователь";
}

export function emailPrefix(email = "") {
  const [prefix] = String(email).split("@");
  return prefix || "Пользователь";
}

export function resolveMediaUrl(path, fallback = "assets/avatar.svg") {
  if (!path) {
    return fallback;
  }

  if (/^https?:\/\//i.test(path)) {
    return path;
  }

  if (path.startsWith("/")) {
    return path;
  }

  return path;
}

export function formatDateTime(value) {
  if (!value) {
    return "";
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "";
  }

  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function formatRelativeTime(value) {
  if (!value) {
    return "";
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "";
  }

  const diffMs = date.getTime() - Date.now();
  const diffMinutes = Math.round(diffMs / 60000);
  const rtf = new Intl.RelativeTimeFormat("ru", { numeric: "auto" });

  if (Math.abs(diffMinutes) < 60) {
    return rtf.format(diffMinutes, "minute");
  }

  const diffHours = Math.round(diffMinutes / 60);
  if (Math.abs(diffHours) < 24) {
    return rtf.format(diffHours, "hour");
  }

  const diffDays = Math.round(diffHours / 24);
  return rtf.format(diffDays, "day");
}

export function formatGender(gender) {
  if (gender === "MALE") {
    return "Мужской";
  }

  if (gender === "FEMALE") {
    return "Женский";
  }

  return "Не указан";
}

export function toOptionalAge(value) {
  if (value === "" || value === null || value === undefined) {
    return null;
  }

  const parsed = Number.parseInt(String(value), 10);
  return Number.isNaN(parsed) ? null : parsed;
}

export function buildPathWithQuery(path, params = {}) {
  const searchParams = new URLSearchParams();

  Object.entries(params).forEach(([key, value]) => {
    if (value === null || value === undefined || value === "") {
      return;
    }

    searchParams.set(key, String(value));
  });

  const query = searchParams.toString();
  return query ? `${path}?${query}` : path;
}

export function buildExternalProfilePath(user = {}, options = {}) {
  const firstName = user.first_name || user.firstName || "";
  const lastName = user.last_name || user.lastName || "";
  const age = user.age ?? user.ageLabel ?? "";
  const gender = user.gender || "";
  const photoUrl = user.photo_url || user.photoUrl || "";

  return buildPathWithQuery("/external_profile", {
    userId: user.id || user.userId || "",
    firstName,
    lastName,
    age,
    gender,
    photoUrl,
    subtitle: options.subtitle || "",
    back: options.back || "",
  });
}
