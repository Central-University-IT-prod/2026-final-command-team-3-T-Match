import { renderAppShell, renderBrandTopbar } from "../components/layout.js";

export const onboardingPage = {
  render() {
    return renderAppShell({
      topbar: renderBrandTopbar({ title: "Мэтч" }),
      content: `
        <section class="hero">
          <div class="hero-text">
            <div class="hero-left">Просто сделай</div>
            <div class="hero-right">свайп вправо</div>
          </div>

          <div class="hero-description">
            Знакомства на основе реального образа жизни, транзакций <br />и поведенческих сигналов.
            Без спама и низкокачественных мэтчей.
          </div>

          <div class="hero-actions" style="margin-bottom: 40px;">
            <button class="btn-primary wide pulse-animation" type="button" data-link="/register">
              Создать профиль
            </button>
            <a class="link-muted" href="#" data-link="/login">Уже есть аккаунт? Войти</a>
          </div>

          <div class="hero-features" style="margin-bottom: 0;">
            <div class="hero-feature-item">
              <div class="feature-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><circle cx="12" cy="12" r="6"></circle><circle cx="12" cy="12" r="2"></circle></svg></div>
              <div class="feature-text-content">
                <div class="feature-text">Умный мэтчинг</div>
              </div>
            </div>
            <div class="hero-feature-item">
              <div class="feature-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path></svg></div>
              <div class="feature-text-content">
                <div class="feature-text">Без абьюза</div>
              </div>
            </div>
            <div class="hero-feature-item">
              <div class="feature-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path></svg></div>
              <div class="feature-text-content">
                <div class="feature-text">Понятная совместимость</div>
              </div>
            </div>
          </div>
        </section>
      `,
    });
  },
};
