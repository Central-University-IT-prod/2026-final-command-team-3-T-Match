import { renderAppShell, renderBrandTopbar } from "../components/layout.js";
import {
  buildExternalProfilePath,
  buildDisplayName,
  escapeHtml,
  formatDateTime,
  formatRelativeTime,
  resolveMediaUrl,
} from "../utils.js";

const TAB_LABELS = {
  incoming: "Лайкнули меня",
  outgoing: "Мои лайки",
  history: "История",
};

function renderLoadingState(label) {
  return `
    <div class="empty-state">
      <div class="global-spinner" style="margin-bottom: 24px;"></div>
      <div class="empty-state-title">Загружаем</div>
      <div class="empty-state-text">${escapeHtml(label)}</div>
    </div>
  `;
}

function renderEmptyState(label) {
  return `
    <div class="empty-state">
      <div class="empty-icon">💤</div>
      <div class="empty-state-title">Пока пусто</div>
      <div class="empty-state-text">${escapeHtml(label)}</div>
    </div>
  `;
}

function buildUserLabel(user = {}) {
  const fullName = buildDisplayName([user.first_name || user.firstName, user.last_name || user.lastName]);
  return fullName || "Пользователь";
}

function buildActivityDescription(item, mode) {
  const relative = formatRelativeTime(item.created_at);
  const interests = Array.isArray(item.user?.user_interests) ? item.user.user_interests.slice(0, 2) : [];

  if (mode === "incoming") {
    return [relative ? `Лайкнул${item.user?.gender === "FEMALE" ? "а" : ""} вас ${relative}` : null, interests.join(" • ")]
      .filter(Boolean)
      .join(" • ");
  }

  if (mode === "outgoing") {
    return [relative ? `Вы лайкнули ${relative}` : null, interests.join(" • ")]
      .filter(Boolean)
      .join(" • ");
  }

  const directionLabel = item.direction === "incoming" ? "Входящий" : "Исходящий";
  const actionLabel = item.action_type === "like" ? "лайк" : "дизлайк";
  return `${directionLabel} ${actionLabel} • ${formatDateTime(item.created_at)}`;
}

function getUserIdFromItem(item) {
  return item?.user?.id || item?.target_user_id || "";
}

function renderIncoming(items, respondedIds = new Set(), matchedIds = new Set()) {
  return `
    <div class="activity-list">
      ${items
        .map((item) => {
          const user = item.user || {};
          const userId = getUserIdFromItem(item);
          const isResponded = respondedIds.has(userId);
          const isMatched = matchedIds.has(userId);
          const isDisabled = isResponded || isMatched;
          const buttonLabel = isMatched ? "У вас мэтч" : isResponded ? "Лайк уже стоит" : "Лайк в ответ";
          return `
            <div class="activity-item user-item" data-user-id="${escapeHtml(userId)}">
              <img src="${resolveMediaUrl(user.photo_url, "assets/card-photo.svg")}" class="activity-avatar" alt="${escapeHtml(buildUserLabel(user))}" />
              <div class="activity-info">
                <div class="activity-name">${escapeHtml(buildUserLabel(user))}${user.age ? `, ${escapeHtml(String(user.age))}` : ""}</div>
                <div class="activity-desc">${escapeHtml(buildActivityDescription(item, "incoming"))}</div>
              </div>
              <div class="activity-actions">
                <button
                  class="btn-mutual js-like-back${isDisabled ? " is-disabled" : ""}"
                  type="button"
                  data-user-id="${escapeHtml(userId)}"
                  ${isDisabled ? "disabled" : ""}
                >
                  ${buttonLabel}
                </button>
              </div>
            </div>
          `;
        })
        .join("")}
    </div>
  `;
}

function renderOutgoing(items) {
  return `
    <div class="activity-list">
      ${items
        .map((item) => {
          const user = item.user || {};
          return `
            <div class="activity-item user-item" data-user-id="${escapeHtml(user.id || "")}">
              <img src="${resolveMediaUrl(user.photo_url, "assets/card-photo.svg")}" class="activity-avatar" alt="${escapeHtml(buildUserLabel(user))}" />
              <div class="activity-info">
                <div class="activity-name">${escapeHtml(buildUserLabel(user))}${user.age ? `, ${escapeHtml(String(user.age))}` : ""}</div>
                <div class="activity-desc">${escapeHtml(buildActivityDescription(item, "outgoing"))}</div>
              </div>
            </div>
          `;
        })
        .join("")}
    </div>
  `;
}

function renderHistory(items) {
  return `
    <div class="activity-list">
      ${items
        .map((item) => {
          const user = item.user || {};
          const title = `${item.action_type === "like" ? "Лайк" : "Дизлайк"}: ${buildUserLabel(user)}`;
          return `
            <div class="activity-item">
              <img src="${resolveMediaUrl(user.photo_url, "assets/card-photo.svg")}" class="activity-avatar" alt="${escapeHtml(buildUserLabel(user))}" />
              <div class="activity-info">
                <div class="activity-name">${escapeHtml(title)}</div>
                <div class="activity-desc">${escapeHtml(buildActivityDescription(item, "history"))}</div>
              </div>
            </div>
          `;
        })
        .join("")}
    </div>
  `;
}

export const activityPage = {
  render({ store }) {
    const badges = store.getState().ui.badges;

    return renderAppShell({
      topbar: renderBrandTopbar({ title: "Мэтч" }),
      activeNav: "activity",
      badges,
      showBottomNav: true,
      content: `
        <div class="section-title">Активность</div>
        <div class="activity-tabs-wrapper">
          <div class="activity-tab-indicator"></div>
          <button class="activity-tab active" type="button" data-tab="incoming">Лайкнули меня</button>
          <button class="activity-tab" type="button" data-tab="outgoing">Мои лайки</button>
          <button class="activity-tab" type="button" data-tab="history">История</button>
        </div>
        <div class="activity-content" id="activity-content"></div>
      `,
    });
  },

  init({ actions, router, ui }) {
    const tabs = Array.from(document.querySelectorAll(".activity-tab"));
    const indicator = document.querySelector(".activity-tab-indicator");
    const content = document.getElementById("activity-content");
    const cache = new Map();
    const respondedIds = new Set();
    const matchedIds = new Set();
    let activeTab = "incoming";

    const fetchers = {
      incoming: () =>
        actions.loadMyActions({
          page: 0,
          size: 20,
          direction: "incoming",
          actionType: "like",
        }),
      outgoing: () =>
        actions.loadMyActions({
          page: 0,
          size: 100,
          direction: "outgoing",
          actionType: "like",
        }),
      conversations: () =>
        actions.loadConversations({
          page: 0,
          size: 100,
        }),
      history: () =>
        actions.loadMyActions({
          page: 0,
          size: 20,
        }),
    };

    const renderByTab = (tab, items = []) => {
      if (!content) {
        return;
      }

      if (!items.length) {
        content.innerHTML = renderEmptyState(TAB_LABELS[tab]);
        return;
      }

      if (tab === "incoming") {
        content.innerHTML = renderIncoming(items, respondedIds, matchedIds);
        return;
      }

      if (tab === "outgoing") {
        content.innerHTML = renderOutgoing(items);
        return;
      }

      content.innerHTML = renderHistory(items);
    };

    const loadTab = async (tab, { force = false } = {}) => {
      activeTab = tab;

      if (!force && cache.has(tab)) {
        renderByTab(tab, cache.get(tab));
        return;
      }

      if (content) {
        content.innerHTML = renderLoadingState(TAB_LABELS[tab]);
      }

      try {
        if (tab === "incoming") {
          const [incomingResponse, outgoingResponse, conversationsResponse] = await Promise.allSettled([
            fetchers.incoming(),
            fetchers.outgoing(),
            fetchers.conversations(),
          ]);

          const incomingItems =
            incomingResponse.status === "fulfilled" ? incomingResponse.value.items || [] : [];
          const outgoingItems =
            outgoingResponse.status === "fulfilled" ? outgoingResponse.value.items || [] : [];
          const conversations =
            conversationsResponse.status === "fulfilled"
              ? conversationsResponse.value.items || []
              : [];

          respondedIds.clear();
          outgoingItems.forEach((item) => {
            const userId = getUserIdFromItem(item);
            if (userId) {
              respondedIds.add(userId);
            }
          });

          matchedIds.clear();
          conversations.forEach((conversation) => {
            const userId = conversation?.participant?.id;
            if (userId) {
              matchedIds.add(userId);
            }
          });

          cache.set(tab, incomingItems);
          renderByTab(tab, incomingItems);
          return;
        }

        const response = await fetchers[tab]();
        const items = response.items || [];
        cache.set(tab, items);
        renderByTab(tab, items);
      } catch (error) {
        if (content) {
          content.innerHTML = renderEmptyState("Не удалось загрузить данные");
        }
        ui.toastManager.show(error.message || "Не удалось загрузить активность.", "error");
      }
    };

    const handleTabClick = (event) => {
      const tabButton = event.currentTarget;
      const tab = tabButton.getAttribute("data-tab");

      tabs.forEach((item) => item.classList.remove("active"));
      tabButton.classList.add("active");
      indicator?.style.setProperty("transform", `translateX(${tabs.indexOf(tabButton) * 100}%)`);
      loadTab(tab);
    };

    tabs.forEach((tab) => {
      tab.addEventListener("click", handleTabClick);
    });

    const handleContentClick = async (event) => {
      const likeBackButton = event.target.closest(".js-like-back");
      if (likeBackButton) {
        const userId = likeBackButton.getAttribute("data-user-id");

        if (!userId || respondedIds.has(userId) || matchedIds.has(userId)) {
          return;
        }

        const originalText = likeBackButton.textContent;
        likeBackButton.disabled = true;
        likeBackButton.textContent = "Отправляем...";

        try {
          const result = await actions.sendSwipeAction(userId, "like");
          respondedIds.add(userId);
          if (result?.match_id) {
            matchedIds.add(userId);
          }
          cache.delete("incoming");
          cache.delete("outgoing");
          cache.delete("history");
          await loadTab("incoming", { force: true });

          if (result?.match_id) {
            ui.toastManager.show("Это мэтч! Открываем чат.", "success");
            window.setTimeout(() => {
              router.navigate(`/chat?match=${result.match_id}`);
            }, 150);
            return;
          }

          ui.toastManager.show("Лайк отправлен.", "success");
        } catch (error) {
          const message = String(error.message || "").toLowerCase();
          if (message.includes("уже выполн") || message.includes("already")) {
            respondedIds.add(userId);
            await loadTab("incoming", { force: true });
            return;
          }

          likeBackButton.disabled = false;
          likeBackButton.textContent = originalText;
          ui.toastManager.show(error.message || "Не удалось отправить лайк.", "error");
        }

        return;
      }

      const userItem = event.target.closest(".user-item");
      if (!userItem) {
        return;
      }

      const userId = userItem.getAttribute("data-user-id");
      const tabSubtitle =
        activeTab === "incoming"
          ? "Пользователь лайкнул вас"
          : activeTab === "outgoing"
            ? "Вы поставили лайк"
            : "Действие в истории";
      const item = (cache.get(activeTab) || []).find((entry) => entry.user?.id === userId);

      router.navigate(
        item?.user
          ? buildExternalProfilePath(item.user, {
              subtitle: tabSubtitle,
              back: "/activity",
            })
          : "/external_profile",
      );
    };

    content?.addEventListener("click", handleContentClick);
    loadTab("incoming");

    return () => {
      tabs.forEach((tab) => tab.removeEventListener("click", handleTabClick));
      content?.removeEventListener("click", handleContentClick);
    };
  },
};
