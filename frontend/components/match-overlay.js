import { resolveMediaUrl } from "../utils.js";

export class MatchOverlay {
  constructor() {
    this.element = null;
    this.timer = null;
  }

  show({ matchedUser, currentUser, onComplete }) {
    if (this.element) {
      this.element.remove();
    }

    const currentPhoto = resolveMediaUrl(currentUser?.photo_url || currentUser?.photoUrl, "assets/avatar.svg");
    const matchedPhoto = resolveMediaUrl(matchedUser?.photo_url || matchedUser?.photoUrl || matchedUser?.image, "assets/card-photo.svg");

    const markup = `
      <div class="match-overlay active">
        <div class="match-content">
          <h1 class="match-title">Это Мэтч!</h1>
          <div class="match-avatars">
            <img src="${currentPhoto}" alt="Вы" />
            <div class="match-decoration">
               <span class="match-heart">💛</span>
            </div>
            <img src="${matchedPhoto}" alt="Собеседник" />
          </div>
          <div class="match-subtitle">Скорее начните общение</div>
        </div>
      </div>
    `;

    document.body.insertAdjacentHTML("beforeend", markup);
    this.element = document.body.lastElementChild;

    // Vibrate if supported
    if (navigator.vibrate) {
      navigator.vibrate([100, 50, 100, 50, 100]);
    }

    // Auto-close after 2 seconds
    this.timer = window.setTimeout(() => {
      this.close();
      if (typeof onComplete === "function") {
        onComplete();
      }
    }, 2000);
  }

  close() {
    if (this.timer) {
      window.clearTimeout(this.timer);
      this.timer = null;
    }

    if (this.element) {
      this.element.classList.remove("active");
      const el = this.element;
      this.element = null;
      
      // Wait for fade out transition
      window.setTimeout(() => {
        el.remove();
      }, 300);
    }
  }
}
