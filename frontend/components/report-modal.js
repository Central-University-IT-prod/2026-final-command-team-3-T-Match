import { BaseModal } from "./base-modal.js";

export class ReportModal {
  constructor({ toastManager }) {
    this.toastManager = toastManager;
    this.modal = new BaseModal({ className: "report-modal" });
  }

  open({ userName = "Пользователя" } = {}) {
    const overlay = this.modal.open({
      title: `Жалоба на ${userName}`,
      content: `
        <div class="report-modal-body">
          <p class="report-modal-copy">Укажите причину жалобы, мы обязательно примем меры.</p>
          <textarea class="report-modal-textarea" placeholder="Причина жалобы..."></textarea>
          <div class="report-modal-success" hidden>Жалоба отправлена</div>
          <button class="btn-primary wide report-modal-submit" type="button">Отправить</button>
        </div>
      `,
    });

    const textarea = overlay.querySelector(".report-modal-textarea");
    const success = overlay.querySelector(".report-modal-success");
    const submitButton = overlay.querySelector(".report-modal-submit");

    submitButton?.addEventListener("click", () => {
      if (!textarea.value.trim()) {
        textarea.classList.add("report-modal-textarea-error");
        this.toastManager.show("Опишите причину жалобы.", "error");
        return;
      }

      textarea.classList.remove("report-modal-textarea-error");
      textarea.hidden = true;
      submitButton.hidden = true;
      success.hidden = false;

      window.setTimeout(() => {
        this.modal.close();
      }, 1200);
    });
  }
}
