import { renderAppShell, renderBrandTopbar } from "../components/layout.js";
import { toOptionalAge } from "../utils.js";

export const registerPage = {
  render() {
    return renderAppShell({
      topbar: renderBrandTopbar({ title: "Мэтч", showBack: true, backFallback: "/" }),
      content: `
        <div class="auth-layout">
          <section class="auth-hero">
            <div class="auth-badge auth-badge-primary">T-style matching</div>
            <h1>Регистрация</h1>
            <p>Создайте профиль и получите персональную выдачу по безопасным поведенческим сигналам. Приватные данные не раскрываются.</p>

            <div class="auth-feature-list">
              <div class="auth-feature-row">
                <div class="auth-feature-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><circle cx="12" cy="12" r="6"></circle><circle cx="12" cy="12" r="2"></circle></svg></div>
                <div>Персональные рекомендации</div>
              </div>
              <div class="auth-feature-row">
                <div class="auth-feature-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path></svg></div>
                <div>Защита от абьюза</div>
              </div>
              <div class="auth-feature-row">
                <div class="auth-feature-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path></svg></div>
                <div>Прозрачные объяснения</div>
              </div>
            </div>
          </section>

          <section class="auth-card auth-card-slider">
            <div id="register-slider" class="register-slider">
              
              <!-- Страница 1: Личные данные (была 2) -->
              <div class="register-slide">
                <div class="auth-card-head auth-card-head-split">
                  <div>
                    <div class="auth-title">О себе</div>
                    <div class="auth-subtitle">Расскажите подробнее</div>
                  </div>
                  <div class="auth-step-badge">1/3</div>
                </div>

                <form class="form auth-form auth-form-stretch">
                  <div style="display: flex; gap: 12px; margin-bottom: 0;">
                    <div class="form-field" style="flex: 1; min-width: 0;">
                      <label for="reg-first-name">Имя</label>
                      <input id="reg-first-name" class="input-field" type="text" placeholder="Алексей" maxlength="18" />
                    </div>
                    <div class="form-field" style="flex: 1; min-width: 0;">
                      <label for="reg-last-name">Фамилия</label>
                      <input id="reg-last-name" class="input-field" type="text" placeholder="Иванов" maxlength="18" />
                    </div>
                  </div>

                  <div class="form-field">
                    <label for="reg-age">Ваш возраст</label>
                    <input id="reg-age" class="input-field" type="number" min="18" max="100" placeholder="25" />
                  </div>

                  <div class="form-field">
                    <label>Ваш пол</label>
                    <div class="gender-toggle-container" id="gender-toggle" data-value="MALE">
                      <div class="gender-toggle-slider"></div>
                      <div class="gender-toggle-option active" data-option="MALE">Мужской</div>
                      <div class="gender-toggle-option" data-option="FEMALE">Женский</div>
                      <input type="hidden" id="reg-gender" value="MALE" />
                    </div>
                  </div>

                  <div class="form-actions auth-actions register-step-actions" style="margin-top: auto;">
                    <button class="btn-primary wide pulse-animation" type="button" id="register-step1-btn">
                      Продолжить
                    </button>
                    <div class="auth-alt auth-alt-center">
                      Уже есть аккаунт? <a href="#" data-link="/login">Войти</a>
                    </div>
                  </div>
                </form>
              </div>

              <!-- Страница 2: Фото (была 3) -->
              <div class="register-slide">
                <div class="auth-card-head auth-card-head-split">
                  <div>
                    <div class="auth-title">Ваше фото</div>
                    <div class="auth-subtitle">Добавьте фото профиля</div>
                  </div>
                  <div class="auth-step-badge">2/3</div>
                </div>

                <form class="form auth-form auth-form-stretch">
                  <label class="photo-upload-placeholder" id="photo-upload-container" style="flex:1; display:flex; flex-direction:column; justify-content:center; align-items:center; position: relative;">
                    <div class="photo-upload-icon" id="photo-icon-container">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                        <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
                        <circle cx="8.5" cy="8.5" r="1.5"></circle>
                        <polyline points="21 15 16 10 5 21"></polyline>
                      </svg>
                    </div>
                    <img id="reg-photo-preview" src="" alt="" style="display: none; position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; border-radius: 10px;" />
                    <div class="photo-upload-label" id="photo-label-container">Нажмите для загрузки</div>
                    <input id="reg-photo" type="file" accept="image/*" hidden />
                  </label>

                  <div class="form-actions auth-actions register-step-actions" style="margin-top: auto;">
                    <button class="btn-primary wide pulse-animation" type="button" id="register-step2-btn">
                      Продолжить
                    </button>
                    <div class="auth-alt auth-alt-center">
                      <a href="#" id="register-back-1">Вернуться назад</a>
                    </div>
                  </div>
                </form>
              </div>

               <!-- Страница 3: Учетные данные (была 1) -->
               <div class="register-slide">
                <div class="auth-card-head auth-card-head-split">
                  <div>
                    <div class="auth-title">Создать аккаунт</div>
                    <div class="auth-subtitle">Ваши данные для входа</div>
                  </div>
                  <div class="auth-step-badge">3/3</div>
                </div>

                <form class="form auth-form auth-form-stretch">
                  <div class="form-field">
                    <label for="reg-email">Введите вашу почту</label>
                    <input id="reg-email" class="input-field" type="email" placeholder="email" />
                  </div>
                  <div class="form-field">
                    <label for="reg-pass">Придумайте пароль</label>
                    <input id="reg-pass" class="input-field" type="password" placeholder="password" />
                  </div>
                  <div class="form-field">
                    <label for="reg-pass-confirm">Подтвердите пароль</label>
                    <input id="reg-pass-confirm" class="input-field" type="password" placeholder="password confirm" />
                  </div>

                  <div class="form-actions auth-actions register-step-actions" style="margin-top: auto;">
                    <button class="btn-primary wide pulse-animation" type="button" id="register-submit-btn">
                      Завершить регистрацию
                    </button>
                    <div class="auth-alt auth-alt-center">
                      <a href="#" id="register-back-2">Вернуться назад</a>
                    </div>
                  </div>
                </form>
              </div>

            </div>
          </section>
        </div>
      `,
      mainClass: "screen auth-screen",
    });
  },

  init({ actions, router, ui }) {
    const slider = document.getElementById("register-slider");

    // Inputs
    const firstNameInput = document.getElementById("reg-first-name");
    const lastNameInput = document.getElementById("reg-last-name");
    const ageInput = document.getElementById("reg-age");
    const genderToggle = document.getElementById("gender-toggle");
    const genderHiddenInput = document.getElementById("reg-gender");
    const genderOptions = genderToggle?.querySelectorAll(".gender-toggle-option");

    const photoInput = document.getElementById("reg-photo");

    const emailInput = document.getElementById("reg-email");
    const passwordInput = document.getElementById("reg-pass");
    const confirmInput = document.getElementById("reg-pass-confirm");

    // Navigation Buttons
    const step1Btn = document.getElementById("register-step1-btn");
    const step2Btn = document.getElementById("register-step2-btn");
    const submitBtn = document.getElementById("register-submit-btn");
    const back1 = document.getElementById("register-back-1");
    const back2 = document.getElementById("register-back-2");

    // Input Validation: Allow only Cyrillic characters for Names
    [firstNameInput, lastNameInput].forEach(input => {
      input?.addEventListener("input", (e) => {
        // Replace everything that is NOT a Cyrillic letter, space or hyphen
        e.target.value = e.target.value.replace(/[^а-яА-ЯёЁ\s\-]/g, '');
      });
    });

    // Gender Logic
    genderOptions?.forEach(option => {
      option.addEventListener("click", () => {
        const val = option.getAttribute("data-option");
        genderToggle.setAttribute("data-value", val);
        if (genderHiddenInput) genderHiddenInput.value = val;
        genderOptions.forEach(opt => opt.classList.remove("active"));
        option.classList.add("active");
      });
    });

    // Photo Preview Logic
    photoInput?.addEventListener("change", () => {
      const file = photoInput.files?.[0];
      const preview = document.getElementById("reg-photo-preview");
      const icon = document.getElementById("photo-icon-container");
      const label = document.getElementById("photo-label-container");
      const container = document.getElementById("photo-upload-container");
      
      if (file) {
        if (file.size > 5 * 1024 * 1024) {
          ui.toastManager.show("Размер фото не должен превышать 5 МБ.", "error");
          photoInput.value = "";
          
          if (preview) {
            preview.src = "";
            preview.style.display = "none";
          }
          if (icon) icon.style.display = "flex";
          if (label) {
            label.textContent = "Нажмите для загрузки";
            label.style.display = "block";
          }
          if (container) container.style.border = "";
          return;
        }

        const reader = new FileReader();
        reader.onload = (e) => {
          if (preview) {
            preview.src = e.target.result;
            preview.style.display = "block";
          }
          if (icon) icon.style.display = "none";
          if (label) label.style.display = "none";
          if (container) container.style.border = "none";
        };
        reader.readAsDataURL(file);
      } else {
        if (preview) {
          preview.src = "";
          preview.style.display = "none";
        }
        if (icon) icon.style.display = "flex";
        if (label) {
          label.textContent = "Нажмите для загрузки";
          label.style.display = "block";
        }
        if (container) container.style.border = "";
      }
    });

    // Step 1 Click (Personal -> Photo)
    step1Btn?.addEventListener("click", () => {
      const age = toOptionalAge(ageInput?.value);
      if (!age || age < 18 || age > 100) {
        ui.toastManager.show("Укажите возраст от 18 до 100 лет.", "error");
        return;
      }

      const firstName = firstNameInput?.value.trim() || "";
      const lastName = lastNameInput?.value.trim() || "";

      if (firstName.length > 18) {
        ui.toastManager.show("Имя слишком длинное (макс. 18 символов).", "error");
        return;
      }

      if (lastName.length > 18) {
        ui.toastManager.show("Фамилия слишком длинная (макс. 18 символов).", "error");
        return;
      }
      
      slider?.classList.remove("register-slider-step-3");
      slider?.classList.add("register-slider-step-2");
    });

    // Step 2 Click (Photo -> Creds)
    step2Btn?.addEventListener("click", () => {
      slider?.classList.remove("register-slider-step-2");
      slider?.classList.add("register-slider-step-3");
    });

    // Back 1 Click (Photo -> Personal)
    back1?.addEventListener("click", (event) => {
      event.preventDefault();
      slider?.classList.remove("register-slider-step-2");
      slider?.classList.remove("register-slider-step-3");
    });

    // Back 2 Click (Creds -> Photo)
    back2?.addEventListener("click", (event) => {
      event.preventDefault();
      slider?.classList.remove("register-slider-step-3");
      slider?.classList.add("register-slider-step-2");
    });

    // Submit Logic (Creds -> Finish)
    submitBtn?.addEventListener("click", async () => {
      const email = emailInput?.value.trim() || "";
      const password = passwordInput?.value || "";
      const confirmation = confirmInput?.value || "";

      // Validate Creds
      if (!email || !password) {
        ui.toastManager.show("Заполните email и пароль.", "error");
        return;
      }

      const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      if (!emailRegex.test(email)) {
         ui.toastManager.show("Введите корректный email.", "error");
         return;
      }

      if (/[а-яА-ЯёЁ]/.test(email)) {
        ui.toastManager.show("Email не должен содержать русские буквы.", "error");
        return;
      }

      if (password.length < 8) {
        ui.toastManager.show("Пароль должен быть не короче 8 символов.", "error");
        return;
      }

      if (password !== confirmation) {
        ui.toastManager.show("Пароли не совпадают.", "error");
        return;
      }

      // Gather other data
      const gender = genderHiddenInput?.value || "MALE";
      const firstName = firstNameInput?.value.trim() || "";
      const lastName = lastNameInput?.value.trim() || "";
      const age = toOptionalAge(ageInput?.value);

      if (!gender) {
        ui.toastManager.show("Пожалуйста, выберите ваш пол.", "error");
        return;
      }

      if (!age || age < 18 || age > 100) {
        ui.toastManager.show("Для завершения регистрации корректно заполните возраст.", "error");
        return;
      }

      const payload = {
        email,
        password,
        gender,
        first_name: firstName || null,
        last_name: lastName || null,
        age,
      };

      const originalText = submitBtn.textContent;
      submitBtn.disabled = true;
      submitBtn.innerHTML = '<span class="spinner"></span> Создание...';

      try {
        await actions.register(payload);
        if (photoInput?.files?.[0]) {
          await actions.uploadMyPhoto(photoInput.files[0]);
        }
        await actions.loadMyProfile();

        router.navigate("/intro");
      } catch (error) {
        ui.toastManager.show(error.message || "Не удалось завершить регистрацию.", "error");
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = originalText;
      }
    });

    return null;
  },
};
