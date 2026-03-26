export class BaseModal {
  constructor({ className = "" } = {}) {
    this.className = className;
    this.overlay = null;
    this.modal = null;
    this.handleEscape = this.handleEscape.bind(this);
  }

  open({ title, content }) {
    this.close({ immediate: true });

    this.overlay = document.createElement("div");
    this.overlay.className = "modal-overlay";
    this.overlay.innerHTML = `
      <div class="modal ${this.className}">
        <div class="modal-header">
          <h2 class="modal-title">${title}</h2>
          <button class="modal-close" aria-label="Закрыть">&times;</button>
        </div>
        <div class="modal-content">${content}</div>
      </div>
    `;

    document.body.appendChild(this.overlay);
    this.modal = this.overlay.querySelector(".modal");

    this.overlay.querySelector(".modal-close")?.addEventListener("click", () => this.close());
    this.overlay.addEventListener("click", (event) => {
      if (event.target === this.overlay) {
        this.close();
      }
    });

    document.addEventListener("keydown", this.handleEscape);
    window.requestAnimationFrame(() => {
      this.overlay?.classList.add("active");
    });

    document.body.style.overflow = "hidden";
    return this.overlay;
  }

  close({ immediate = false } = {}) {
    if (!this.overlay) {
      return;
    }

    const overlay = this.overlay;
    document.removeEventListener("keydown", this.handleEscape);

    const remove = () => {
      overlay.remove();
      if (this.overlay === overlay) {
        this.overlay = null;
        this.modal = null;
      }
      document.body.style.overflow = "";
    };

    if (immediate) {
      remove();
      return;
    }

    overlay.classList.remove("active");
    window.setTimeout(remove, 300);
  }

  handleEscape(event) {
    if (event.key === "Escape") {
      this.close();
    }
  }
}
