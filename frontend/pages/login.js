import { renderAppShell, renderBrandTopbar } from "../components/layout.js";

export const loginPage = {
  render() {
    return renderAppShell({
      topbar: renderBrandTopbar({ title: "Мэтч", showBack: true, backFallback: "/" }),
      content: `
        <div class="auth-layout auth-layout-reversed">
          <section class="auth-card">
            <div class="auth-card-head">
              <div>
                <div class="auth-title">Вход</div>
                <div class="auth-subtitle">Войдите в свой профиль</div>
              </div>
            </div>

            <form class="form auth-form">
              <div>
                <label for="login-email">Введите вашу почту</label>
                <input id="login-email" class="input-field" type="email" placeholder="email" />
              </div>
              <div>
                <label for="login-pass">Введите пароль</label>
                <input id="login-pass" class="input-field" type="password" placeholder="password" />
              </div>
              <div class="form-actions auth-actions auth-actions-spaced">
                <button class="btn-primary wide pulse-animation" type="button" id="login-submit">
                  Войти
                </button>
                <div class="auth-alt auth-alt-center">
                  Нет аккаунта? <a href="#" data-link="/register">Создать профиль</a>
                </div>
              </div>
            </form>
          </section>

          <section class="auth-hero auth-hero-login">
            <div class="auth-badge">С возвращением!</div>
            <h1>Добро пожаловать</h1>
            <p>
              Рады видеть вас снова. Продолжите поиск идеального партнера с помощью поведенческого мэтчинга.
            </p>
          </section>
        </div>
      `,
      mainClass: "screen auth-screen",
    });
  },

  init({ actions, router, ui }) {
    const emailInput = document.getElementById("login-email");
    const passwordInput = document.getElementById("login-pass");
    const submitButton = document.getElementById("login-submit");

    if (!submitButton) {
      return null;
    }

    const submit = async () => {
      const email = emailInput?.value.trim() || "";
      const password = passwordInput?.value || "";

      if (!email || !password) {
        ui.toastManager.show("Введите email и пароль.", "error");
        return;
      }

      const originalText = submitButton.textContent;
      submitButton.disabled = true;
      submitButton.innerHTML = '<span class="spinner"></span> Вход...';

      try {
        await actions.login({ email, password });
        router.navigate("/feed");
      } catch (error) {
        ui.toastManager.show(error.message || "Не удалось войти.", "error");
      } finally {
        submitButton.disabled = false;
        submitButton.textContent = originalText;
      }
    };

    submitButton.addEventListener("click", submit);
    [emailInput, passwordInput].forEach((input) => {
      input?.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
          event.preventDefault();
          submit();
        }
      });
    });

    return null;
  },
};
