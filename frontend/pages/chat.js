import {
  buildDisplayName,
  buildExternalProfilePath,
  escapeHtml,
  formatDateTime,
  resolveMediaUrl,
} from "../utils.js";
// import { VirtualKeyboard } from "../components/virtual-keyboard.js"; // REVERTED


function renderMessage(message, currentUserId) {
  const isOutgoing = message.sender_user_id === currentUserId;
  const direction = isOutgoing ? "outgoing" : "incoming";
  const icon = isOutgoing
    ? '<svg viewBox="0 0 24 24" width="12" height="12" stroke="currentColor" stroke-width="2" fill="none"><polyline points="20 6 9 17 4 12"></polyline></svg>'
    : "";

  return `
    <div class="message-bubble ${direction}">
      ${escapeHtml(message.message_text)}
      <div class="message-meta">
        ${escapeHtml(formatDateTime(message.created_at))}
        ${icon}
      </div>
    </div>
  `;
}

function renderMessages(messages = [], currentUserId) {
  if (!messages.length) {
    return `
      <div class="empty-state" style="padding-top: 48px;">
        <div class="empty-icon">💌</div>
        <div class="empty-state-title">Сообщений пока нет</div>
        <div class="empty-state-text">Напишите первым, чтобы начать диалог.</div>
      </div>
    `;
  }

  return messages.map((message) => renderMessage(message, currentUserId)).join("");
}

function renderMessagesLoading() {
  return `
    <div class="empty-state" style="padding-top: 48px;">
      <div class="global-spinner" style="margin-bottom: 24px;"></div>
      <div class="empty-state-title">Загружаем диалог</div>
      <div class="empty-state-text">Секунду, подтягиваем сообщения.</div>
    </div>
  `;
}

function renderComposer(isDisabled) {
  return `
    <div class="chat-footer-wrapper">
      <div class="chat-quick-emojis">
        <button class="chat-emoji-btn" type="button">👋</button>
        <button class="chat-emoji-btn" type="button">😉</button>
        <button class="chat-emoji-btn" type="button">❤️</button>
        <button class="chat-emoji-btn" type="button">😍</button>
        <button class="chat-emoji-btn" type="button">😂</button>
        <button class="chat-emoji-btn" type="button">🔥</button>
        <button class="chat-emoji-btn" type="button">👍</button>
      </div>
      <div class="chat-input-area">
        <input class="chat-input-field" id="chat-input-field" type="text" placeholder="Сообщение..." ${isDisabled ? "disabled" : ""} />
        <button class="chat-send-btn" id="chat-send-btn" type="button" ${isDisabled ? "disabled" : ""}>
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="transform: translateX(-1px) translateY(1px);"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg>
        </button>
      </div>
    </div>
  `;
}

function buildParticipantName(participant = {}) {
  return buildDisplayName([participant.first_name, participant.last_name]);
}

function buildConversationStatus(conversation) {
  if (conversation.status === "closed") {
    return "Диалог завершен";
  }

  if (conversation.status === "blocked") {
    return "Диалог заблокирован";
  }

  return "Можно писать";
}

function buildWsErrorMessage(code) {
  if (code === "CONVERSATION_NOT_ACTIVE") {
    return "Диалог больше не активен.";
  }

  if (code === "INVALID_PAYLOAD") {
    return "Не удалось отправить сообщение.";
  }

  return "Ошибка realtime-соединения.";
}

async function resolveConversationId(actions, route) {
  const directConversationId = route.query.get("conversationId");
  if (directConversationId) {
    return directConversationId;
  }

  const matchId = route.query.get("match");
  if (!matchId) {
    return null;
  }

  const response = await actions.loadConversations({ page: 0, size: 100 });
  const conversation = (response.items || []).find((item) => item.match_id === matchId);
  return conversation?.id || null;
}

export const chatPage = {
  render() {
    return `
      <div class="app chat-page-shell">
        <header class="chat-header-bar">
          <div class="chat-header-left">
            <button class="chat-back-btn" type="button" data-action="go-back" data-back-fallback="/chats">
              <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="19" y1="12" x2="5" y2="12"></line><polyline points="12 19 5 12 12 5"></polyline></svg>
            </button>
            <a href="#" class="chat-header-profile" id="chat-header-profile" data-link="/external_profile">
              <img class="chat-header-avatar" id="chat-header-avatar" src="assets/avatar.svg" alt="Профиль собеседника" />
              <div>
                <div class="chat-header-name" id="chat-header-name">Загружаем...</div>
                <div class="chat-header-status" id="chat-header-status">Подтягиваем данные</div>
              </div>
            </a>
          </div>
          
          <div class="chat-actions-header">
            <button class="btn-ghost-dark btn-small" id="chat-block-btn" type="button" style="color: #ff3b30; border-color: rgba(255, 59, 48, 0.3);">
              Заблокировать
            </button>
            <button class="btn-ghost-dark btn-small" id="chat-unblock-btn" type="button" hidden>
              Разблокировать
            </button>
          </div>
        </header>

        <main class="screen chat-screen">
          <div class="message-list" id="chat-message-list">
            ${renderMessagesLoading()}
          </div>
        </main>

        ${renderComposer(false)}
      </div>
    `;
  },

  init({ actions, route, router, services, ui }) {
    const messageList = document.getElementById("chat-message-list");
    const input = document.getElementById("chat-input-field");
    const sendButton = document.getElementById("chat-send-btn");
    const blockButton = document.getElementById("chat-block-btn");
    const unblockButton = document.getElementById("chat-unblock-btn");
    const profileLink = document.getElementById("chat-header-profile");
    const avatar = document.getElementById("chat-header-avatar");
    const nameNode = document.getElementById("chat-header-name");
    const statusNode = document.getElementById("chat-header-status");
    const emojiButtons = Array.from(document.querySelectorAll(".chat-emoji-btn"));
    const currentUserId = services.sessionService.getUser()?.id || null;

    let conversation = null;
    let messages = [];
    let conversationId = null;
    let isSending = false;
    let currentBlockId = null;
    let chatSocket = null;
    let reconnectTimerId = null;
    let shouldKeepSocketAlive = false;
    // let virtualKeyboard = null; // REVERTED

    const clearReconnectTimer = () => {
      if (reconnectTimerId) {
        window.clearTimeout(reconnectTimerId);
        reconnectTimerId = null;
      }
    };

    const closeSocket = () => {
      clearReconnectTimer();

      // REVERTED keyboard cleanup
      // if (virtualKeyboard) {
      //     virtualKeyboard.hide(); 
      // }

      if (chatSocket) {
        const socket = chatSocket;
        chatSocket = null;
        socket.onopen = null;
        socket.onmessage = null;
        socket.onerror = null;
        socket.onclose = null;

        if (
          socket.readyState === WebSocket.OPEN ||
          socket.readyState === WebSocket.CONNECTING
        ) {
          socket.close(1000, "route_change");
        }
      }
    };

    const updateComposerState = () => {
      const isDisabled = !conversation || conversation.status !== "active";
      
      if (input) {
        input.disabled = isDisabled;
        input.placeholder =
          conversation?.status === "active"
            ? "Сообщение..."
            : "Отправка недоступна";
      }

      if (sendButton) {
        sendButton.disabled = isDisabled || isSending;
      }
      
      // REVERTED keyboard init
      // if (!virtualKeyboard && input && conversation?.status === "active") {
      //     virtualKeyboard = new VirtualKeyboard({
      //         inputSelector: "#chat-input-field",
      //         containerSelector: ".chat-footer-wrapper"
      //     });
      // }

      emojiButtons.forEach((button) => {
        button.disabled = !conversation || conversation.status !== "active";
      });
    };

    const updateBlockControls = () => {
      const hasParticipant = Boolean(conversation?.participant?.id);
      const hasOwnBlock = Boolean(currentBlockId);

      if (blockButton) {
        blockButton.hidden = hasOwnBlock;
        blockButton.disabled = !hasParticipant || hasOwnBlock;
      }

      if (unblockButton) {
        unblockButton.hidden = !hasOwnBlock;
        unblockButton.disabled = !hasOwnBlock;
      }
    };

    const upsertMessage = (nextMessage) => {
      if (!nextMessage?.id) {
        return false;
      }

      const exists = messages.some((message) => message.id === nextMessage.id);
      if (exists) {
        return false;
      }

      messages = [...messages, nextMessage];
      return true;
    };

    const resolveCurrentBlock = async () => {
      const participantId = conversation?.participant?.id;
      if (!participantId) {
        currentBlockId = null;
        updateBlockControls();
        return;
      }

      try {
        const response = await actions.loadMyBlocks({ page: 0, size: 100 });
        const block = (response.items || []).find(
          (item) => item.blocked_user_id === participantId,
        );
        currentBlockId = block?.id || null;
      } catch (error) {
        currentBlockId = null;
      }

      updateBlockControls();
    };

    const scheduleReconnect = () => {
      if (
        reconnectTimerId ||
        !shouldKeepSocketAlive ||
        !conversationId ||
        conversation?.status !== "active"
      ) {
        return;
      }

      reconnectTimerId = window.setTimeout(() => {
        reconnectTimerId = null;
        connectSocket();
      }, 2000);
    };

    const handleSocketMessage = (event) => {
      let payload;

      try {
        payload = JSON.parse(event.data);
      } catch (error) {
        console.warn("Failed to parse websocket message", error);
        return;
      }

      if (payload.type === "message") {
        const wasInserted = upsertMessage({
          id: payload.id,
          conversation_id: conversationId,
          sender_user_id: payload.sender_user_id,
          message_text: payload.text,
          created_at: payload.created_at,
        });

        if (wasInserted) {
          renderMessageList(true);
        }
        return;
      }

      if (payload.type === "conversation_closed") {
        if (conversation) {
          conversation = { ...conversation, status: "closed" };
          renderConversation();
          updateComposerState();
        }
        ui.toastManager.show("Диалог был закрыт.", "info");
        closeSocket();
        return;
      }

      if (payload.type === "error" && payload.code) {
        ui.toastManager.show(buildWsErrorMessage(payload.code), "error");
      }
    };

    const connectSocket = () => {
      clearReconnectTimer();
      closeSocket();

      if (!conversationId || !conversation || conversation.status !== "active") {
        return;
      }

      const socket = actions.openConversationSocket(conversationId);
      if (!socket) {
        return;
      }

      chatSocket = socket;

      socket.onmessage = handleSocketMessage;
      socket.onerror = () => {
        console.warn("Conversation websocket error");
      };
      socket.onclose = (event) => {
        chatSocket = null;

        if (!shouldKeepSocketAlive) {
          return;
        }

        if (event.code !== 1000) {
          scheduleReconnect();
        }
      };
    };

    const renderConversation = () => {
      if (!conversation) {
        return;
      }

      const participant = conversation.participant || {};
      const participantName = buildParticipantName(participant);
      const ageLabel = participant.age ? `, ${participant.age}` : "";

      if (avatar) {
        avatar.src = resolveMediaUrl(participant.photo_url, "assets/avatar.svg");
        avatar.alt = participantName;
      }

      if (nameNode) {
        nameNode.textContent = `${participantName}${ageLabel}`;
      }

      if (statusNode) {
        statusNode.textContent = currentBlockId
          ? "Пользователь в блокировке"
          : buildConversationStatus(conversation);
      }

      if (profileLink) {
        profileLink.setAttribute(
          "data-link",
          buildExternalProfilePath(participant, {
            subtitle: "У вас есть взаимный мэтч",
            back: conversationId ? `/chat?conversationId=${conversationId}` : "/chats",
          }),
        );
      }

      updateBlockControls();
      updateComposerState();
    };

    const renderMessageList = (smooth = false) => {
      if (!messageList) {
        return;
      }

      messageList.innerHTML = renderMessages(messages, currentUserId);
      
      const chatScreen = document.querySelector('.chat-screen');
      if (chatScreen) {
        chatScreen.scrollTo({
          top: chatScreen.scrollHeight,
          behavior: smooth ? 'smooth' : 'auto'
        });
      } else {
        window.scrollTo({
          top: document.body.scrollHeight,
          behavior: smooth ? 'smooth' : 'auto'
        });
      }
    };

    const handleBlock = async () => {
      const blockedUserId = conversation?.participant?.id;
      if (!blockedUserId) {
        return;
      }

      if (blockButton) {
        blockButton.disabled = true;
      }

      try {
        const response = await actions.blockUser(blockedUserId);
        // The API returns the block object
        if (response && response.id) {
             currentBlockId = response.id;
        } else {
             // Fallback if API response structure is different
             currentBlockId = "blocked_optimistically"; 
        }

        // Update local state to reflect block
        if (conversation) {
            conversation = { ...conversation, status: "blocked" };
        }
        
        // Immediately update UI
        updateBlockControls();
        updateComposerState();
        closeSocket(); 
        
        ui.toastManager.show("Пользователь заблокирован.", "success");
      } catch (error) {
        if (blockButton) {
          blockButton.disabled = false;
        }
        ui.toastManager.show(error.message || "Не удалось заблокировать пользователя.", "error");
      }
    };

    const handleUnblock = async () => {
      // Optimistic check
      if (!currentBlockId && conversation?.status !== 'blocked') { 
          return;
      }

      if (unblockButton) {
        unblockButton.disabled = true;
      }

      try {
        // If we have a block ID, delete it. If not (loaded fresh page), 
        // we might not have the ID handy unless we fetched the block list. 
        // Assuming currentBlockId is populated in init via resolveCurrentBlock
        
        if (currentBlockId && currentBlockId !== "blocked_optimistically") {
             await actions.deleteBlock(currentBlockId);
        } else {
             // If we don't have ID, we might need to find it or just assume unblock works by user ID?
             // Usually block deletion requires block ID. Let's hope resolveCurrentBlock worked.
             // If resolveCurrentBlock failed, we can't unblock. 
             // Let's try to reload blocks just in case
             await resolveCurrentBlock();
             if (currentBlockId) {
                 await actions.deleteBlock(currentBlockId);
             } else {
                 throw new Error("Не удалось найти ID блокировки.");
             }
        }
        
        currentBlockId = null;
        
        // Update local state
        if (conversation) {
             conversation = { ...conversation, status: "active" };
        }
        
        updateBlockControls();
        updateComposerState();
        scheduleReconnect(); // Reconnect socket when unblocked
        
        ui.toastManager.show("Блокировка снята.", "success");
      } catch (error) {
        if (unblockButton) {
          unblockButton.disabled = false;
        }
        ui.toastManager.show(error.message || "Не удалось снять блокировку.", "error");
      }
    };

    const sendMessage = async () => {
      const value = input?.value.trim() || "";
      if (!value || !conversationId || !conversation || conversation.status !== "active") {
        return;
      }

      isSending = true;
      updateComposerState();

      try {
        if (chatSocket?.readyState === WebSocket.OPEN) {
          chatSocket.send(
            JSON.stringify({
              type: "message",
              text: value,
            }),
          );
        } else {
          const message = await actions.sendConversationMessage(conversationId, value);
          upsertMessage(message);
          renderMessageList(true);
        }

        if (input) {
          input.value = "";
          setTimeout(() => input.focus(), 0);
        }
      } catch (error) {
        ui.toastManager.show(error.message || "Не удалось отправить сообщение.", "error");
      } finally {
        isSending = false;
        updateComposerState();
      }
    };

    const loadConversation = async () => {
      try {
        conversationId = await resolveConversationId(actions, route);
        if (!conversationId) {
          throw new Error("Не удалось найти нужный диалог.");
        }

        const [conversationResult, messagesResult] = await Promise.all([
          actions.loadConversation(conversationId),
          actions.loadConversationMessages(conversationId, { page: 0, size: 100 }),
        ]);

        conversation = conversationResult;
        messages = messagesResult.items || [];

        await resolveCurrentBlock();
        renderConversation();
        renderMessageList(false);
        updateComposerState();
        shouldKeepSocketAlive = true;
        connectSocket();

        if (route.query.get("match")) {
          router.navigate(`/chat?conversationId=${conversationId}`, { replace: true });
        }
      } catch (error) {
        if (messageList) {
          messageList.innerHTML = `
            <div class="empty-state" style="padding-top: 48px;">
              <div class="empty-icon">⚠️</div>
              <div class="empty-state-title">Не удалось открыть диалог</div>
              <div class="empty-state-text">${escapeHtml(error.message || "Попробуйте еще раз позже.")}</div>
            </div>
          `;
        }
        ui.toastManager.show(error.message || "Не удалось загрузить диалог.", "error");
      }
    };

    const handleInputKeyDown = (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
      }
    };

    const handleEmojiClick = (event) => {
      if (!input || input.disabled) {
        return;
      }

      input.value += event.currentTarget.textContent;
      input.focus();
    };

    sendButton?.addEventListener("click", sendMessage);
    input?.addEventListener("keydown", handleInputKeyDown);
    blockButton?.addEventListener("click", handleBlock);
    unblockButton?.addEventListener("click", handleUnblock);
    emojiButtons.forEach((button) => button.addEventListener("click", handleEmojiClick));

    updateComposerState();
    loadConversation();

    return () => {
      shouldKeepSocketAlive = false;
      closeSocket();
      sendButton?.removeEventListener("click", sendMessage);
      input?.removeEventListener("keydown", handleInputKeyDown);
      blockButton?.removeEventListener("click", handleBlock);
      unblockButton?.removeEventListener("click", handleUnblock);
      emojiButtons.forEach((button) => button.removeEventListener("click", handleEmojiClick));
    };
  },
};
