import { renderAppShell, renderBrandTopbar } from "../components/layout.js";
import {
  buildDisplayName,
  emailPrefix,
  escapeHtml,
  formatDateTime,
  formatGender,
  resolveMediaUrl,
  toOptionalAge,
} from "../utils.js";

function buildProfileSnapshot(user = {}) {
  const firstName = user.first_name || "";
  const lastName = user.last_name || "";
  const displayName = buildDisplayName([firstName || emailPrefix(user.email), lastName]);

  return {
    displayName,
    ageLabel: user.age ? `, ${user.age}` : "",
    email: user.email || "",
    genderLabel: formatGender(user.gender),
    firstName,
    lastName,
    age: user.age || "",
    photoUrl: resolveMediaUrl(user.photo_url),
    interests: Array.isArray(user.user_interests) ? user.user_interests : [],
  };
}

function buildMetaLine(snapshot) {
  return [snapshot.email, snapshot.genderLabel].filter(Boolean).join(" • ");
}

function getTransactionBadge(transaction = {}) {
  const category = String(transaction.category_nm || "").toLowerCase();
  const merchant = String(transaction.merchant_nm || "").toLowerCase();

  if (category.includes("транспорт")) {
    return { icon: "🚇", iconClass: "transaction-icon-blue" };
  }

  if (category.includes("супермаркет")) {
    return { icon: "🛒", iconClass: "transaction-icon-red" };
  }

  if (category.includes("красота") || category.includes("цвет")) {
    return { icon: "✨", iconClass: "transaction-icon-pink" };
  }

  if (category.includes("ресторан") || category.includes("фаст")) {
    return { icon: "🍽️", iconClass: "transaction-icon-yellow" };
  }

  if (merchant.includes("transport")) {
    return { icon: "🚌", iconClass: "transaction-icon-blue" };
  }

  return { icon: "💳", iconClass: "transaction-icon-neutral" };
}

function renderInterests(interests = []) {
  if (!interests.length) {
    return '<div class="profile-empty-state">Интересы появятся после анализа транзакций.</div>';
  }

  return interests
    .map((interest) => `<span class="profile-chip">${escapeHtml(interest)}</span>`)
    .join("");
}

function renderTransactions(transactions = [], visibleCount = 5) {
  if (!transactions.length) {
    return '<div class="profile-empty-state">Транзакции пока не загружены.</div>';
  }

  const itemsToRender = transactions.slice(0, visibleCount);
  const hasMore = transactions.length > visibleCount;
  const hasLess = visibleCount > 5;

  const showMoreButtonHtml = (hasMore || hasLess)
    ? `<div style="display: flex; gap: 12px; margin-top: 16px;">
        ${hasMore ? `<button class="btn btn-secondary" style="flex: 1; border-radius: 16px; padding: 12px; font-weight: 500; font-size: 15px;" data-action="show-more-transactions" type="button">Показать больше</button>` : ''}
        ${hasLess ? `<button class="btn btn-secondary" style="flex: 1; border-radius: 16px; padding: 12px; font-weight: 500; font-size: 15px;" data-action="show-less-transactions" type="button">Показать меньше</button>` : ''}
      </div>`
    : '';

  const listHtml = itemsToRender
    .map((transaction) => {
      const isVisible = transaction.is_visible !== false;
      const badge = getTransactionBadge(transaction);
      const title =
        transaction.merchant_nm ||
        transaction.category_nm ||
        `MCC ${transaction.merchant_type_code || "unknown"}`;
      const subtitle = [
        transaction.category_nm || null,
        formatDateTime(transaction.real_transaction_dttm),
      ]
        .filter(Boolean)
        .join(" • ");
      const toggleLabel = isVisible ? "Скрыть транзакцию" : "Показать транзакцию";
      const toggleContent = isVisible
        ? `
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M3 3l18 18"></path>
            <path d="M10.58 10.58a2 2 0 0 0 2.83 2.83"></path>
            <path d="M9.36 5.37A9.92 9.92 0 0 1 12 5c6.4 0 10 7 10 7a16.84 16.84 0 0 1-4.22 5.26"></path>
            <path d="M6.61 6.61C3.6 8.44 2 12 2 12s3.6 7 10 7a9.9 9.9 0 0 0 4.05-.83"></path>
          </svg>
        `
        : `
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M2 12s3.6-6 10-6 10 6 10 6-3.6 6-10 6-10-6-10-6Z"></path>
            <circle cx="12" cy="12" r="3"></circle>
          </svg>
        `;

      return `
        <div class="transaction-card profile-transaction-card ${isVisible ? "" : "is-hidden"}" data-transaction-id="${escapeHtml(transaction.id)}">
          <div class="profile-transaction-main">
            <div class="profile-transaction-icon ${badge.iconClass}">${badge.icon}</div>
            <div class="profile-transaction-copy">
              <div class="profile-transaction-title">${escapeHtml(title)}</div>
              <div class="profile-transaction-subtitle">${escapeHtml(subtitle || "Банковская операция")}</div>
            </div>
          </div>
          <button
            class="profile-transaction-toggle is-icon"
            type="button"
            data-action="toggle-transaction-visibility"
            data-transaction-id="${escapeHtml(transaction.id)}"
            data-next-visible="${isVisible ? "false" : "true"}"
            aria-label="${toggleLabel}"
            title="${toggleLabel}"
          >
            ${toggleContent}
          </button>
        </div>
      `;
    })
    .join("");

  return listHtml + showMoreButtonHtml;
}

function renderBlockedUsers(blocks = []) {
  if (!blocks.length) {
    return '<div class="profile-empty-state" style="padding: 0; text-align: left; border: none; font-size: 14px; margin-top: 8px;">У вас пока нет заблокированных пользователей.</div>';
  }

  return blocks
    .map((block) => {
      const user = block.blocked_user || {};
      const name = buildDisplayName([user.first_name, user.last_name]);
      const ageLabel = user.age ? `, ${user.age}` : "";
      const meta = [formatGender(user.gender), formatDateTime(block.created_at)]
        .filter(Boolean)
        .join(" • ");

      return `
        <div class="profile-block-card" data-block-id="${escapeHtml(block.id)}">
          <div class="profile-block-main">
            <img
              class="profile-block-avatar"
              src="${resolveMediaUrl(user.photo_url, "assets/avatar.svg")}"
              alt="${escapeHtml(name)}"
            />
            <div class="profile-block-copy">
              <div class="profile-block-name">${escapeHtml(name)}${escapeHtml(ageLabel)}</div>
              <div class="profile-block-meta">${escapeHtml(meta || "Пользователь заблокирован")}</div>
            </div>
          </div>
          <button
            class="profile-block-action"
            type="button"
            data-action="unblock-user"
            data-block-id="${escapeHtml(block.id)}"
          >
            Снять блок
          </button>
        </div>
      `;
    })
    .join("");
}

function setText(id, value) {
  const node = document.getElementById(id);
  if (node) {
    node.textContent = value;
  }
}

function setHTML(id, value) {
  const node = document.getElementById(id);
  if (node) {
    node.innerHTML = value;
  }
}

function setValue(id, value) {
  const node = document.getElementById(id);
  if (node) {
    node.value = value ?? "";
  }
}

export const profilePage = {
  render({ services, store }) {
    const badges = store.getState().ui.badges;
    const currentUser = services.sessionService.getUser() || {};
    const profile = buildProfileSnapshot(currentUser);

    return renderAppShell({
      topbar: renderBrandTopbar({ 
        title: "Мэтч",
        actions: `<button id="logout-btn" type="button" aria-label="Выйти" style="background: none; border: none; padding: 8px; cursor: pointer; color: var(--danger, #ff4d4f); display: flex; align-items: center; justify-content: center; margin-right: -8px;">
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path>
            <polyline points="16 17 21 12 16 7"></polyline>
            <line x1="21" y1="12" x2="9" y2="12"></line>
          </svg>
        </button>`
      }),
      activeNav: "profile",
      badges,
      showBottomNav: true,
      content: `
        <div class="profile-screen-stack">
          <section class="profile-hero">
            <div class="profile-avatar-wrapper">
              <img id="my-profile-photo" src="${profile.photoUrl}" alt="Мое фото" class="profile-avatar" />
              <label for="upload-photo" class="profile-avatar-edit" aria-label="Загрузить фото">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="17 8 12 3 7 8"></polyline><line x1="12" y1="3" x2="12" y2="15"></line></svg>
              </label>
              <input type="file" id="upload-photo" accept="image/*" hidden />
            </div>
            <div class="profile-hero-copy">
              <div id="my-profile-name" class="profile-hero-name">${escapeHtml(profile.displayName)}${escapeHtml(profile.ageLabel)}</div>
              <div id="my-profile-meta" class="profile-hero-location">${escapeHtml(buildMetaLine(profile))}</div>
            </div>
          </section>

          <section class="profile-section">
            <div class="profile-section-head">
              <div class="profile-section-title profile-section-title-left">Основное</div>
            </div>
            <div id="profile-form" class="form profile-form-card profile-form-card-locked">
              <div class="form-field">
                <label for="profile-first-name">Имя</label>
                <input id="profile-first-name" class="input-field" type="text" placeholder="Имя" value="${escapeHtml(profile.firstName)}" disabled />
              </div>
              <div class="form-field">
                <label for="profile-last-name">Фамилия</label>
                <input id="profile-last-name" class="input-field" type="text" placeholder="Фамилия" value="${escapeHtml(profile.lastName)}" disabled />
              </div>
              <div class="form-field">
                <label for="profile-age">Возраст</label>
                <input id="profile-age" class="input-field" type="number" min="18" max="100" placeholder="Возраст" value="${escapeHtml(String(profile.age || ""))}" disabled />
              </div>
              <div class="profile-static-meta">
                <div class="profile-static-chip">Почта: <span id="profile-email">${escapeHtml(profile.email)}</span></div>
                <div class="profile-static-chip">Пол: <span id="profile-gender">${escapeHtml(profile.genderLabel)}</span></div>
              </div>
            </div>
          </section>

          <section class="profile-section">
            <div class="profile-section-title">Мои интересы</div>
            <div class="profile-section-copy">
              Эти теги сформированы на основе анализа вашего поведения и трат. Они помогают подбирать наиболее подходящих партнеров.
            </div>
            <div id="my-profile-interests" class="profile-chip-cloud">
              ${renderInterests(profile.interests)}
            </div>
          </section>

          <section class="profile-section">
            <div class="profile-section-title">Мои транзакции</div>
            <div class="profile-section-copy">
              Эти данные подгружаются из backend и используются для поведенческого мэтчинга.
            </div>
            <div id="my-profile-transactions" class="profile-transactions-list">
              <div class="profile-empty-state">
                <div class="global-spinner" style="width: 32px; height: 32px; border-width: 3px; margin-bottom: 12px;"></div>
                Загружаем транзакции...
              </div>
            </div>
          </section>

          <section class="profile-section">
            <div class="profile-section-title">Заблокированные пользователи</div>
            <div class="profile-section-copy" style="margin-bottom: 8px;">
              Здесь можно посмотреть, кого вы заблокировали, и при необходимости снять блокировку.
            </div>
            <div id="my-profile-blocks" class="profile-block-list">
              <div class="profile-empty-state" style="padding: 0; text-align: left; border: none; font-size: 14px; color: var(--muted);">
                <div class="global-spinner" style="width: 24px; height: 24px; border-width: 2px; display: inline-block; vertical-align: middle; margin-right: 8px;"></div>
                Загружаем...
              </div>
            </div>
          </section>
        </div>
      `,
    });
  },

  init({ actions, router, services, ui }) {
    const uploadInput = document.getElementById("upload-photo");
    const photo = document.getElementById("my-profile-photo");
    const logoutButton = document.getElementById("logout-btn");
    const transactionsRoot = document.getElementById("my-profile-transactions");
    const blocksRoot = document.getElementById("my-profile-blocks");
    let currentProfile = services.sessionService.getUser() || null;
    let currentTransactions = [];
    let currentBlocks = [];
    let visibleTransactionsCount = 5;

    const applyProfile = (profile) => {
      if (!profile) {
        return;
      }

      currentProfile = profile;
      const snapshot = buildProfileSnapshot(profile);
      const metaLine = buildMetaLine(snapshot);

      if (photo) {
        photo.src = snapshot.photoUrl;
      }

      setText("my-profile-name", `${snapshot.displayName}${snapshot.ageLabel}`);
      setText("my-profile-meta", metaLine);
      setText("profile-email", snapshot.email);
      setText("profile-gender", snapshot.genderLabel);
      setValue("profile-first-name", snapshot.firstName);
      setValue("profile-last-name", snapshot.lastName);
      setValue("profile-age", snapshot.age);
      setHTML("my-profile-interests", renderInterests(snapshot.interests));
    };

    const applyTransactions = (transactions = []) => {
      currentTransactions = transactions;
      setHTML("my-profile-transactions", renderTransactions(transactions, visibleTransactionsCount));
    };

    const applyBlocks = (blocks = []) => {
      currentBlocks = blocks;
      setHTML("my-profile-blocks", renderBlockedUsers(blocks));
    };

    const loadProfileData = async () => {
      try {
        const [profileResult, transactionsResult, blocksResult] = await Promise.allSettled([
          actions.loadMyProfile(),
          actions.loadMyTransactions({ page: 0, size: 100 }),
          actions.loadMyBlocks({ page: 0, size: 100 }),
        ]);

        if (profileResult.status === "fulfilled") {
          applyProfile(profileResult.value);
        } else {
          ui.toastManager.show(
            profileResult.reason?.message || "Не удалось загрузить профиль.",
            "error",
          );
        }

        if (transactionsResult.status === "fulfilled") {
          applyTransactions(transactionsResult.value.items || []);
        } else {
          setHTML(
            "my-profile-transactions",
            '<div class="profile-empty-state">Не удалось загрузить транзакции.</div>',
          );
          ui.toastManager.show(
            transactionsResult.reason?.message || "Не удалось загрузить транзакции.",
            "error",
          );
        }

        if (blocksResult.status === "fulfilled") {
          applyBlocks(blocksResult.value.items || []);
        } else {
          setHTML(
            "my-profile-blocks",
            '<div class="profile-empty-state">Не удалось загрузить блокировки.</div>',
          );
          ui.toastManager.show(
            blocksResult.reason?.message || "Не удалось загрузить список блокировок.",
            "error",
          );
        }
      } catch (error) {
        ui.toastManager.show(error.message || "Не удалось загрузить профиль.", "error");
        setHTML(
          "my-profile-transactions",
          '<div class="profile-empty-state">Не удалось загрузить транзакции.</div>',
        );
        setHTML(
          "my-profile-blocks",
          '<div class="profile-empty-state">Не удалось загрузить блокировки.</div>',
        );
      }
    };

    const handleUpload = async () => {
      const file = uploadInput?.files?.[0];
      if (!file) {
        return;
      }

      try {
        const response = await actions.uploadMyPhoto(file);
        applyProfile({
          ...(currentProfile || {}),
          ...response.user,
          photo_url: response.photo_url,
        });
        ui.toastManager.show("Фото профиля обновлено.", "success");
      } catch (error) {
        ui.toastManager.show(error.message || "Не удалось загрузить фото.", "error");
      } finally {
        if (uploadInput) {
          uploadInput.value = "";
        }
      }
    };

    const handleLogout = async () => {
      const overlay = document.createElement("div");
      overlay.className = "logout-modal-overlay";
      overlay.innerHTML = `
        <div class="logout-modal">
          <div class="logout-modal-title">Выйти из аккаунта?</div>
          <div class="logout-modal-subtitle">Вам придется заново ввести данные для входа.</div>
          <div class="logout-modal-actions">
            <button class="logout-modal-btn logout-modal-confirm" id="confirm-logout">Выйти</button>
            <button class="logout-modal-btn logout-modal-cancel" id="cancel-logout">Отмена</button>
          </div>
        </div>
      `;
      document.body.appendChild(overlay);

      setTimeout(() => overlay.classList.add("visible"), 10);

      const close = () => {
        overlay.classList.remove("visible");
        setTimeout(() => overlay.remove(), 300);
      };

      document.getElementById("cancel-logout").onclick = close;
      document.getElementById("confirm-logout").onclick = async () => {
        close();
        await actions.logout();
        router.navigate("/login");
      };
      
      overlay.onclick = (e) => {
        if (e.target === overlay) close();
      }
    };

    const handleBlocksClick = async (event) => {
      const button = event.target.closest("[data-action='unblock-user']");
      if (!button) {
        return;
      }

      const blockId = button.getAttribute("data-block-id");
      if (!blockId) {
        return;
      }

      const originalText = button.textContent;
      button.disabled = true;
      button.textContent = "Снимаем...";

      try {
        await actions.deleteBlock(blockId);
        applyBlocks(currentBlocks.filter((block) => block.id !== blockId));
        ui.toastManager.show("Блокировка снята.", "success");
      } catch (error) {
        button.disabled = false;
        button.textContent = originalText;
        ui.toastManager.show(error.message || "Не удалось снять блокировку.", "error");
      }
    };

    const handleTransactionsClick = async (event) => {
      if (event.target.closest("[data-action='show-more-transactions']")) {
        visibleTransactionsCount += 5;
        applyTransactions(currentTransactions);
        return;
      }

      if (event.target.closest("[data-action='show-less-transactions']")) {
        visibleTransactionsCount = 5;
        applyTransactions(currentTransactions);
        return;
      }

      const button = event.target.closest("[data-action='toggle-transaction-visibility']");
      if (!button) {
        return;
      }

      const transactionId = button.getAttribute("data-transaction-id");
      const nextVisible = button.getAttribute("data-next-visible") === "true";
      if (!transactionId) {
        return;
      }

      const originalText = button.textContent;
      button.disabled = true;
      button.textContent = nextVisible ? "Включаем..." : "Отключаем...";

      try {
        const updatedTransaction = await actions.updateTransactionVisibility(
          transactionId,
          nextVisible,
        );
        applyTransactions(
          currentTransactions.map((transaction) =>
            transaction.id === transactionId ? updatedTransaction : transaction,
          ),
        );
        ui.toastManager.show(
          nextVisible
            ? "Транзакция снова включена в отображение."
            : "Транзакция скрыта из отображения.",
          "success",
        );
      } catch (error) {
        button.disabled = false;
        button.textContent = originalText;
        ui.toastManager.show(
          error.message || "Не удалось изменить состояние транзакции.",
          "error",
        );
      }
    };

    applyProfile(currentProfile);
    loadProfileData();

    const handlePhotoClick = () => {
      if (!photo || !photo.src) return;
      const overlay = document.createElement("div");
      overlay.className = "photo-viewer-overlay";
      overlay.innerHTML = `
        <div class="photo-viewer-container">
          <button class="photo-viewer-close">
            <svg viewBox="0 0 24 24" width="24" height="24" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
          </button>
          <img src="${photo.src}" class="photo-viewer-img" />
        </div>
      `;
      document.body.appendChild(overlay);
      setTimeout(() => overlay.classList.add("visible"), 10);

      const closeViewer = () => {
        overlay.classList.remove("visible");
        setTimeout(() => overlay.remove(), 300);
      };

      overlay.querySelector(".photo-viewer-close").onclick = closeViewer;
      overlay.onclick = (e) => {
        if (e.target === overlay) closeViewer();
      };
    };

    if (photo) {
      photo.style.cursor = "pointer";
      photo.addEventListener("click", handlePhotoClick);
    }

    uploadInput?.addEventListener("change", handleUpload);
    logoutButton?.addEventListener("click", handleLogout);
    transactionsRoot?.addEventListener("click", handleTransactionsClick);
    blocksRoot?.addEventListener("click", handleBlocksClick);

    return () => {
      uploadInput?.removeEventListener("change", handleUpload);
      logoutButton?.removeEventListener("click", handleLogout);
      transactionsRoot?.removeEventListener("click", handleTransactionsClick);
      blocksRoot?.removeEventListener("click", handleBlocksClick);
    };
  },
};
