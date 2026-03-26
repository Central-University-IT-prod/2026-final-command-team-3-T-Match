import { formatBadgeCount } from "../utils.js";

const NAV_ITEMS = [
  {
    key: "feed",
    path: "/feed",
    label: "Лента",
    badgeClass: "badge-feed",
    icon: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg>`,
  },
  {
    key: "chats",
    path: "/chats",
    label: "Чаты",
    badgeClass: "badge-chats",
    icon: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h16v12H7l-3 3V4z"/></svg>`,
  },
  {
    key: "activity",
    path: "/activity",
    label: "Активность",
    badgeClass: "badge-activity",
    icon: `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"></polyline></svg>`,
  },
  {
    key: "profile",
    path: "/profile",
    label: "Профиль",
    badgeClass: "",
    icon: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 12a4 4 0 1 0-4-4 4 4 0 0 0 4 4zm0 2c-4.4 0-8 2.2-8 5v1h16v-1c0-2.8-3.6-5-8-5z"/></svg>`,
  },
];

function renderBadge(item, badges = {}) {
  if (!item.badgeClass) {
    return "";
  }

  const count = badges[item.key] || 0;
  const label = formatBadgeCount(count);
  const hiddenClass = count > 0 ? "" : " badge--hidden";

  return `<span class="badge ${item.badgeClass}${hiddenClass}">${label}</span>`;
}

export function renderBrandTopbar({
  showBack = false,
  backFallback = "/feed",
  title = "Мэтч",
  actions = "",
} = {}) {
  return `
    <header class="topbar topbar-shell">
      <div class="topbar-shell-left">
        ${
          showBack
            ? `<button class="topbar-back topbar-back-button" type="button" data-action="go-back" data-back-fallback="${backFallback}">
                <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="19" y1="12" x2="5" y2="12"></line><polyline points="12 19 5 12 12 5"></polyline></svg>
              </button>`
            : ""
        }
        <a href="#" class="topbar-brand topbar-brand-link" data-link="/">
          <div class="logo-box">Т</div>
          <div class="app-title">${title}</div>
        </a>
      </div>
      ${actions}
    </header>
  `;
}

export function renderBottomNav({ active, badges = {} } = {}) {
  const items = NAV_ITEMS.map((item) => {
    const activeClass = item.key === active ? " is-active" : "";

    return `
      <a class="nav-item${activeClass}" data-nav="${item.key}" href="#" data-link="${item.path}" aria-label="${item.label}">
        ${item.icon}
        ${renderBadge(item, badges)}
      </a>
    `;
  }).join("");

  return `<nav class="bottom-nav">${items}</nav>`;
}

export function renderAppShell({
  topbar,
  content,
  activeNav = null,
  badges = {},
  showBottomNav = false,
  mainClass = "screen",
} = {}) {
  return `
    <div class="app">
      ${topbar || ""}
      <main class="${mainClass}${showBottomNav ? " has-bottom-nav" : ""}">
        ${content}
      </main>
      ${showBottomNav ? renderBottomNav({ active: activeNav, badges }) : ""}
    </div>
  `;
}
