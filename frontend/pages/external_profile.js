import { renderAppShell, renderBrandTopbar } from "../components/layout.js";
import {
  buildDisplayName,
  escapeHtml,
  formatGender,
  resolveMediaUrl,
  toOptionalAge,
} from "../utils.js";

function buildProfileFromQuery(query) {
  const firstName = query.get("firstName") || "";
  const lastName = query.get("lastName") || "";
  const age = toOptionalAge(query.get("age"));
  const gender = query.get("gender") || "";

  return {
    id: query.get("userId") || "",
    firstName,
    lastName,
    age,
    gender,
    photoUrl: resolveMediaUrl(query.get("photoUrl"), "assets/card-photo.svg"),
    subtitle:
      query.get("subtitle") ||
      [formatGender(gender), age ? `${age} лет` : null].filter(Boolean).join(" • ") ||
      "Открыт для знакомства",
  };
}

export const externalProfilePage = {
  render({ route }) {
    const profile = buildProfileFromQuery(route.query);
    const displayName = buildDisplayName([profile.firstName, profile.lastName]);
    const ageLabel = profile.age ? `, ${profile.age}` : "";
    const backFallback = route.query.get("back") || "/feed";

    return renderAppShell({
      topbar: renderBrandTopbar({ title: "Профиль", showBack: true, backFallback }),
      content: `
        <div class="external-profile-screen">
          <img src="${profile.photoUrl}" alt="${escapeHtml(displayName)}" class="external-profile-avatar" />
          <div class="external-profile-name">${escapeHtml(displayName)}${escapeHtml(ageLabel)}</div>
          <div class="external-profile-subtitle">${escapeHtml(profile.subtitle)}</div>
          <div class="external-profile-actions">
            <button
              class="external-profile-block"
              id="external-block-btn"
              type="button"
              ${profile.id ? "" : "disabled"}
            >
              Заблокировать
            </button>
          </div>
        </div>
      `,
    });
  },

  init({ actions, route, router, ui }) {
    const blockButton = document.getElementById("external-block-btn");
    const profile = buildProfileFromQuery(route.query);

    const handleBlock = async () => {
      if (!profile.id) {
        ui.toastManager.show("Не удалось определить пользователя.", "error");
        return;
      }

      if (blockButton) {
        blockButton.disabled = true;
        blockButton.textContent = "Блокируем...";
      }

      try {
        await actions.blockUser(profile.id);
        ui.toastManager.show("Пользователь заблокирован.", "success");
        router.navigate("/profile");
      } catch (error) {
        if (blockButton) {
          blockButton.disabled = false;
          blockButton.textContent = "Заблокировать";
        }
        ui.toastManager.show(error.message || "Не удалось заблокировать пользователя.", "error");
      }
    };

    blockButton?.addEventListener("click", handleBlock);

    return () => {
      blockButton?.removeEventListener("click", handleBlock);
    };
  },
};
