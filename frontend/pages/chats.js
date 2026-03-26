import { renderAppShell, renderBrandTopbar } from "../components/layout.js";
import {
  buildDisplayName,
  escapeHtml,
  formatDateTime,
  formatRelativeTime,
  resolveMediaUrl,
} from "../utils.js";

function renderLoadingState() {
  return `
    <div class="empty-state">
      <div class="global-spinner" style="margin-bottom: 24px;"></div>
      <div class="empty-state-title">Загружаем чаты</div>
      <div class="empty-state-text">Собираем ваши активные диалоги.</div>
    </div>
  `;
}

function renderEmptyState() {
  return `
    <div class="empty-state">
      <div class="empty-icon">💬</div>
      <div class="empty-state-title">Чатов пока нет</div>
      <div class="empty-state-text">Они появятся после взаимных лайков.</div>
    </div>
  `;
}

function buildConversationTitle(participant = {}) {
  return buildDisplayName([participant.first_name, participant.last_name]);
}

function buildConversationSubtitle(conversation) {
  if (conversation.latest_message?.message_text) {
    return conversation.latest_message.message_text;
  }

  if (conversation.status === "closed") {
    return "Диалог завершен";
  }

  if (conversation.status === "blocked") {
    return "Диалог заблокирован";
  }

  return "Начните общение первыми";
}

function buildConversationTime(conversation) {
  const timestamp = conversation.latest_message?.created_at || conversation.created_at;
  return formatRelativeTime(timestamp) || formatDateTime(timestamp);
}

function renderChatCard(conversation) {
  const participant = conversation.participant || {};
  const title = buildConversationTitle(participant);
  const ageLabel = participant.age ? `, ${participant.age}` : "";
  const timeLabel = buildConversationTime(conversation);
  const isClosed = conversation.status !== "active";
  const stateClass = isClosed ? "read-msg activity-item-muted" : "new-msg";
  const statusBadge =
    conversation.status === "active"
      ? '<span class="online-indicator"></span>'
      : "";

  return `
    <a class="chat-card ${stateClass}" href="#" data-link="/chat?conversationId=${escapeHtml(conversation.id)}">
      <div class="chat-avatar-wrapper">
        <img src="${resolveMediaUrl(participant.photo_url, "assets/avatar.svg")}" alt="${escapeHtml(title)}" />
        ${statusBadge}
      </div>
      <div class="chat-info">
        <div class="chat-header">
          <span class="chat-title">${escapeHtml(title)}${escapeHtml(ageLabel)}</span>
          <span class="chat-time">${escapeHtml(timeLabel)}</span>
        </div>
        <div class="chat-footer">
          <div class="chat-footer-preview">
            <span class="chat-snippet truncate-text">${escapeHtml(buildConversationSubtitle(conversation))}</span>
          </div>
        </div>
      </div>
    </a>
  `;
}

function renderChatList(conversations = []) {
  if (!conversations.length) {
    return renderEmptyState();
  }

  return `
    <div class="chat-list">
      ${conversations.map(renderChatCard).join("")}
    </div>
    <div class="chat-note">Чаты появляются после взаимного лайка.</div>
  `;
}

export const chatsPage = {
  render({ store }) {
    const badges = store.getState().ui.badges;

    return renderAppShell({
      topbar: renderBrandTopbar({ title: "Мэтч" }),
      activeNav: "chats",
      badges,
      showBottomNav: true,
      content: `
        <div class="section-title">Чаты</div>
        <div id="chats-list-root">${renderLoadingState()}</div>
      `,
    });
  },

  init({ actions, ui }) {
    const root = document.getElementById("chats-list-root");

    const loadChats = async () => {
      if (!root) {
        return;
      }

      root.innerHTML = renderLoadingState();

      try {
        const response = await actions.loadConversations({ page: 0, size: 50 });
        root.innerHTML = renderChatList(response.items || []);
      } catch (error) {
        root.innerHTML = renderEmptyState();
        ui.toastManager.show(error.message || "Не удалось загрузить чаты.", "error");
      }
    };

    loadChats();
    return null;
  },
};
