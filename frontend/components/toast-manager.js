export class ToastManager {
  show(message, type = "default") {
    let container = document.querySelector(".toast-container");
    if (!container) {
      container = document.createElement("div");
      container.className = "toast-container";
      document.body.appendChild(container);
    }

    // Limit visible toasts
    while (container.children.length >= 3) {
      container.removeChild(container.firstChild);
    }

    const toast = document.createElement("div");
    toast.className = `toast${type === "error" ? " toast-error" : ""}${
      type === "success" ? " toast-success" : ""
    }`;
    toast.textContent = message;
    
    // Allow manual dismiss
    toast.style.cursor = "pointer";
    toast.onclick = () => toast.remove();

    container.appendChild(toast);

    window.setTimeout(() => {
      // Check if still in DOM
      if (toast.parentNode) {
        toast.remove();
      }
    }, 3000);
  }
}
