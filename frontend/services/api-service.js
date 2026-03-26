export function extractAccessToken(payload = {}) {
  return payload.accessToken || payload.access_token || null;
}

function shouldAttachJsonContentType(body) {
  return body !== undefined && body !== null && !(body instanceof FormData);
}

function withMessage(error, message) {
  const nextError = new Error(message);
  nextError.name = error?.name || "Error";
  nextError.status = error?.status;
  nextError.payload = error?.payload;
  nextError.cause = error;
  return nextError;
}

export class APIService {
  constructor({ sessionService, onUnauthorized = () => {}, onSessionUpdate = () => {} }) {
    this.baseURL = "/api/v1";
    this.sessionService = sessionService;
    this.onUnauthorized = onUnauthorized;
    this.onSessionUpdate = onSessionUpdate;
    this.refreshPromise = null;
  }

  async request(endpoint, options = {}) {
    const retries = options.retries ?? 1;
    let attempt = 0;

    while (attempt <= retries) {
      const headers = new Headers(options.headers || {});

      if (shouldAttachJsonContentType(options.body) && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
      }

      if (options.body instanceof FormData && headers.has("Content-Type")) {
        headers.delete("Content-Type");
      }

      const token = this.sessionService.getToken();
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }

      const controller = new AbortController();
      const timeoutId = window.setTimeout(() => controller.abort(), options.timeoutMs || 10000);

      try {
        const response = await fetch(`${this.baseURL}${endpoint}`, {
          ...options,
          headers,
          credentials: options.credentials || "include",
          signal: controller.signal,
        });

        window.clearTimeout(timeoutId);
        const payload = await this.parseResponse(response);

        if (!response.ok) {
          if (
            response.status === 401 &&
            options.auth === true &&
            !options.skipAuthRefresh &&
            !options._retriedAfterRefresh
          ) {
            await this.refreshSession({ notifyUnauthorized: true });

            return this.request(endpoint, {
              ...options,
              _retriedAfterRefresh: true,
            });
          }

          throw this.buildError(response.status, payload);
        }

        return payload;
      } catch (error) {
        window.clearTimeout(timeoutId);
        const canRetry =
          attempt < retries &&
          error.name !== "AbortError" &&
          (!error.status || error.status >= 500);

        if (canRetry) {
          attempt += 1;
          await new Promise((resolve) => window.setTimeout(resolve, 1000));
          continue;
        }

        if (error.name === "AbortError") {
          throw withMessage(error, "Слишком долгий ответ сервера. Проверьте соединение.");
        } else if (!window.navigator.onLine) {
          throw withMessage(error, "Отсутствует подключение к интернету.");
        }

        // Catch basic fetch errors (network down, cors, etc)
        if (error.message === "Failed to fetch") {
             throw withMessage(error, "Не удалось связаться с сервером.");
        }

        throw error;
      }
    }

    throw new Error("Unexpected request state");
  }

  async refreshSession({ notifyUnauthorized = false } = {}) {
    if (this.refreshPromise) {
      return this.refreshPromise;
    }

    this.refreshPromise = this.request("/auth/refresh", {
      method: "POST",
      retries: 0,
      skipAuthRefresh: true,
    })
      .then((payload) => {
        this.persistAuthPayload(payload);
        return payload;
      })
      .catch((error) => {
        this.sessionService.clear();
        this.onSessionUpdate(null);

        if (notifyUnauthorized) {
          this.onUnauthorized(error);
        }

        throw error;
      })
      .finally(() => {
        this.refreshPromise = null;
      });

    return this.refreshPromise;
  }

  persistAuthPayload(payload = {}) {
    const token = extractAccessToken(payload);
    if (!token && !payload.user) {
      return payload;
    }

    const nextUser = payload.user || this.sessionService.getUser();
    this.sessionService.saveSession({
      token: token || this.sessionService.getToken(),
      user: nextUser,
    });
    this.onSessionUpdate(nextUser);
    return payload;
  }

  async parseResponse(response) {
    const raw = await response.text();
    if (!raw) {
      return {};
    }

    try {
      return JSON.parse(raw);
    } catch (error) {
      console.warn("Failed to parse API response", error);
      return {};
    }
  }

  buildError(status, payload = {}) {
    const error = new Error(this.resolveErrorMessage(status, payload));
    error.status = status;
    error.payload = payload;
    return error;
  }

  resolveErrorMessage(status, payload = {}) {
    let msg = null;

    if (typeof payload.detail === "string") {
      msg = payload.detail;
    } else if (Array.isArray(payload.detail) && payload.detail[0]?.msg) {
      msg = payload.detail[0].msg;
    } else if (Array.isArray(payload.fieldErrors) && payload.fieldErrors[0]?.issue) {
      msg = payload.fieldErrors[0].issue;
    } else if (payload.message) {
      msg = payload.message;
    }

    if (msg) {
      const lowerMsg = msg.toLowerCase();

      // Auth / Users
      if (lowerMsg.includes("entity already exi") || lowerMsg.includes("already exist")) {
        return "Аккаунт с такой почтой или данными уже существует.";
      }
      if (lowerMsg.includes("user not found")) {
        return "Пользователь не найден.";
      }
      if (lowerMsg.includes("incorrect password") || lowerMsg.includes("invalid password")) {
        return "Неверный пароль.";
      }
      if (lowerMsg.includes("invalid credentials")) {
        return "Неверный email или пароль.";
      }
      if (lowerMsg.includes("inactive user")) {
        return "Пользователь неактивен.";
      }
      if (lowerMsg.includes("bad request")) {
        return "Некорректный запрос.";
      }

      // Validation
      if (lowerMsg.includes("valid email address") || lowerMsg.includes("not a valid email")) {
        return "Указан некорректный email адрес.";
      }
      if (lowerMsg.includes("field required") || lowerMsg.includes("missing")) {
        return "Заполните все обязательные поля.";
      }
      if (lowerMsg.includes("at least") && lowerMsg.includes("characters")) {
        return "Слишком короткое значение (пароль должен быть длиннее).";
      }

      // Tokens / Session
      if (lowerMsg.includes("token expired") || lowerMsg.includes("signature has expired")) {
        return "Сессия истекла. Пожалуйста, войдите снова.";
      }
      if (lowerMsg.includes("could not validate credentials")) {
        return "Не удалось подтвердить ваш вход.";
      }
      if (lowerMsg.includes("not authenticated")) {
        return "Вы не авторизованы.";
      }
      if (lowerMsg.includes("token invalid") || lowerMsg.includes("invalid token")) {
        return "Неверный токен доступа.";
      }

      // Chat / WebSocket
      if (lowerMsg.includes("dialog closed") || lowerMsg.includes("dialog is closed")) {
        return "Диалог закрыт или недоступен.";
      }
      if (lowerMsg.includes("user blocked") || lowerMsg.includes("blocked user")) {
        return "Пользователь заблокирован.";
      }

      // Fallback for untranslated english messages with specific known patterns
      if (lowerMsg.includes("internal server error")) {
        return "Произошла внутренняя ошибка сервера.";
      }
      
      // If we have a message but it doesn't match known patterns, we might still return it 
      // OR return a generic one if we want to be strict about Russian only.
      // But returning the original message is often better for debugging unless strict req.
      // Given the requirement "вместо таких ошибок выводились понятные ошибки на русском", 
      // let's try to be as helpful as possible without hiding real info if it's unique.
      // However, usually backend frameworks give "Detail: ..." which is ugly.
      
      // If it looks like a python/tech error
      if (lowerMsg.includes("traceback") || lowerMsg.includes("exception")) {
         return "Произошла техническая ошибка.";
      }

      return msg; 
    }

    if (status === 400) {
      return "Некорректный запрос (400). Проверьте данные.";
    }

    if (status === 401) {
      if (msg && msg.toLowerCase().includes("expired")) return "Сессия истекла. Войдите снова.";
      return "Ошибка авторизации. Войдите снова.";
    }

    if (status === 403) {
      return "У вас нет прав для выполнения этого действия.";
    }

    if (status === 404) {
      return "Запрашиваемый ресурс не найден.";
    }

    if (status === 409) {
      return "Конфликт данных. Возможно, запись уже существует.";
    }

    if (status === 422) {
      return "Ошибка проверки данных. Проверьте правильность заполнения полей.";
    }
    
    if (status === 429) {
      return "Вы делаете слишком много запросов. Пожалуйста, подождите.";
    }

    if (status >= 500) {
      return "Сервис временно недоступен. Попробуйте позже.";
    }

    return `Произошла неизвестная ошибка (${status}).`;
  }

  register(payload) {
    return this.request("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  login(payload) {
    return this.request("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }).catch((error) => {
      if (error?.status === 401) {
        throw withMessage(error, "Неверный логин или пароль.");
      }
      throw error;
    });
  }

  refresh() {
    return this.refreshSession({ notifyUnauthorized: false });
  }

  logout() {
    return this.request("/auth/logout", {
      method: "POST",
      retries: 0,
      skipAuthRefresh: true,
    });
  }

  getCurrentUser() {
    return this.request("/users/me", {
      auth: true,
      retries: 0,
    });
  }

  updateCurrentUser(payload) {
    return this.request("/users/me", {
      method: "PATCH",
      auth: true,
      body: JSON.stringify(payload),
    });
  }

  uploadMyPhoto(file) {
    const body = new FormData();
    body.append("photo", file);

    return this.request("/users/me/photo", {
      method: "POST",
      auth: true,
      body,
      retries: 0,
    });
  }

  getMyTransactions({ page = 0, size = 20 } = {}) {
    return this.request(`/banking-transactions/me?page=${page}&size=${size}`, {
      auth: true,
      retries: 0,
    });
  }

  updateTransactionVisibility(transactionId, isVisible) {
    return this.request(`/banking-transactions/${transactionId}/visibility`, {
      method: "PATCH",
      auth: true,
      retries: 0,
      body: JSON.stringify({
        is_visible: isVisible,
      }),
    });
  }

  getMyActions({ page = 0, size = 20, direction = null, actionType = null } = {}) {
    const searchParams = new URLSearchParams({
      page: String(page),
      size: String(size),
    });

    if (direction) {
      searchParams.set("direction", direction);
    }

    if (actionType) {
      searchParams.set("action_type", actionType);
    }

    return this.request(`/actions/me?${searchParams.toString()}`, {
      auth: true,
      retries: 0,
    });
  }

  sendAction(targetUserId, actionType, recommendationId = null) {
    return this.request("/actions", {
      method: "POST",
      auth: true,
      body: JSON.stringify({
        target_user_id: targetUserId,
        action_type: actionType,
        recommendation_id: recommendationId,
      }),
    });
  }

  getConversations({ page = 0, size = 20 } = {}) {
    return this.request(`/conversations?page=${page}&size=${size}`, {
      auth: true,
      retries: 0,
    });
  }

  getConversation(conversationId) {
    return this.request(`/conversations/${conversationId}`, {
      auth: true,
      retries: 0,
    });
  }

  getConversationMessages(conversationId, { page = 0, size = 50 } = {}) {
    return this.request(
      `/conversations/${conversationId}/messages?page=${page}&size=${size}`,
      {
        auth: true,
        retries: 0,
      },
    );
  }

  sendConversationMessage(conversationId, messageText) {
    return this.request(`/conversations/${conversationId}/messages`, {
      method: "POST",
      auth: true,
      retries: 0,
      body: JSON.stringify({
        message_text: messageText,
      }),
    });
  }

  createConversationWebSocket(conversationId) {
    const token = this.sessionService.getToken();
    if (!token || !conversationId) {
      return null;
    }

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = new URL(
      `${protocol}//${window.location.host}${this.baseURL}/conversations/${conversationId}/ws`,
    );
    url.searchParams.set("token", token);
    return new WebSocket(url.toString());
  }

  blockUser(blockedUserId, reason = null) {
    return this.request("/blocks", {
      method: "POST",
      auth: true,
      retries: 0,
      body: JSON.stringify({
        blocked_user_id: blockedUserId,
        reason,
      }),
    });
  }

  getMyBlocks({ page = 0, size = 20 } = {}) {
    return this.request(`/blocks/me?page=${page}&size=${size}`, {
      auth: true,
      retries: 0,
    });
  }

  deleteBlock(blockId) {
    return this.request(`/blocks/${blockId}`, {
      method: "DELETE",
      auth: true,
      retries: 0,
    });
  }

  getNextRecommendation() {
    return this.request("/recommendations/next", {
      auth: true,
      retries: 0,
    });
  }

  markRecommendationShown(recommendationId) {
    return this.request(`/recommendations/${recommendationId}/shown`, {
      method: "POST",
      auth: true,
      retries: 0,
    });
  }
}
