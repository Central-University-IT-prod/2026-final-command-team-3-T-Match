import { renderAppShell, renderBrandTopbar } from "../components/layout.js";

const slides = [
  {
    title: "Умный подбор",
    text: "Мы анализируем ваши интересы, чтобы найти идеальную пару.",
    color: "#ffdd2d"
  },
  {
    title: "Безопасность",
    text: "Ваши личные данные надежно защищены, мы не раскрываем их никому.",
    color: "#ffdd2d"
  },
  {
    title: "Просто начните",
    text: "Свайпайте вправо, если человек вам нравится. Влево — если не очень.",
    color: "#ffdd2d"
  }
];

export const introPage = {
  render() {
    return renderAppShell({
      topbar: renderBrandTopbar({ title: "Мэтч", showBack: false }),
      content: `
        <div class="intro-screen t-bank-style">
          <div class="intro-slider" id="intro-slider">
            <div class="intro-slides-container" id="intro-slides-track">
              ${slides.map((slide, index) => `
                <div class="intro-slide" style="min-width: 100%;">
                  <div class="intro-icon-wrapper">
                    <div class="intro-icon-circle">
                      ${index === 0 ? '<svg viewBox="0 0 24 24" width="48" height="48" stroke="currentColor" stroke-width="2" fill="none"><circle cx="12" cy="12" r="10"></circle><path d="M12 6v6l4 2"></path></svg>' : ''}
                      ${index === 1 ? '<svg viewBox="0 0 24 24" width="48" height="48" stroke="currentColor" stroke-width="2" fill="none"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect><path d="M7 11V7a5 5 0 0 1 10 0v4"></path></svg>' : ''}
                      ${index === 2 ? '<svg viewBox="0 0 24 24" width="48" height="48" stroke="currentColor" stroke-width="2" fill="none"><path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"></path></svg>' : ''}
                    </div>
                  </div>
                  <h2 class="intro-title">${slide.title}</h2>
                  <p class="intro-text">${slide.text}</p>
                </div>
              `).join('')}
            </div>
          </div>
          
          <div class="intro-footer">
            <div class="intro-dots">
              ${slides.map((_, i) => `<div class="intro-dot ${i === 0 ? 'active' : ''}"></div>`).join('')}
            </div>
            <button class="btn-primary wide pulse-animation" id="intro-next-btn">Далее</button>
          </div>
        </div>
      `,
      showBottomNav: false
    });
  },

  init({ router }) {
    let currentSlide = 0;
    const track = document.getElementById("intro-slides-track");
    const dots = document.querySelectorAll(".intro-dot");
    const btn = document.getElementById("intro-next-btn");

    if (!track || !btn) return;

    const updateSlide = () => {
      track.style.transform = `translateX(-${currentSlide * 100}%)`;
      dots.forEach((dot, index) => {
        dot.classList.toggle("active", index === currentSlide);
      });

      if (currentSlide === slides.length - 1) {
        btn.textContent = "Начать";
        btn.classList.add("btn-success");
      } else {
        btn.textContent = "Далее";
        btn.classList.remove("btn-success");
      }
    };

    btn.addEventListener("click", () => {
      if (currentSlide < slides.length - 1) {
        currentSlide++;
        updateSlide();
      } else {
        // Complete onboarding
        router.navigate("/feed");
      }
    });
  }
};
