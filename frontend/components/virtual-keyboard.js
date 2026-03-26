// Simulates an iOS onscreen keyboard
export class VirtualKeyboard {
  constructor({ inputSelector, containerSelector }) {
    this.keyLayouts = {
      default: [
        "й ц у к е н г ш щ з х ъ",
        "ф ы в а п р о л д ж э",
        "{shift} я ч с м и т ь б ю {backspace}",
        "{123} {space} {enter}",
      ],
      shift: [
        "Й Ц У К Е Н Г Ш Щ З Х Ъ",
        "Ф Ы В А П Р О Л Д Ж Э",
        "{shift} Я Ч С М И Т Ь Б Ю {backspace}",
        "{123} {space} {enter}",
      ],
      numbers: [
        "1 2 3 4 5 6 7 8 9 0",
        "- / : ; ( ) $ & @ \"",
        "{abc} . , ? ! ' {backspace}",
        "{abc} {space} {enter}",
      ],
    };

    this.currentLayout = "default";
    this.isShift = false;
    this.isVisible = false;
    this.inputElement = document.querySelector(inputSelector);
    this.container = document.querySelector(containerSelector);

    if (!this.inputElement || !this.container) {
      console.warn("VirtualKeyboard: Input or Container not found");
      return;
    }

    this.init();
  }

  init() {
    this.render();

    // Prevent default keyboard on mobile
    this.inputElement.setAttribute("inputmode", "none");
    this.inputElement.addEventListener("focus", (e) => {
      this.show();
    });

    // Close on click outside (optional, simplified for chat)
    document.addEventListener("click", (e) => {
      if (
        !this.container.contains(e.target) &&
        !this.inputElement.contains(e.target) &&
        !e.target.closest(".chat-footer-wrapper") // keep open if interacting with input area
      ) {
        this.hide();
      }
    });
  }

  render() {
    const layout = this.keyLayouts[this.currentLayout];
    const keyContainer = document.createElement("div");
    keyContainer.classList.add("virtual-keyboard");
    keyContainer.id = "virtual-keyboard"; // For easy finding

    layout.forEach((rowKeys) => {
      const rowDiv = document.createElement("div");
      rowDiv.classList.add("kb-row");

      rowKeys.split(" ").forEach((key) => {
        const keyBtn = document.createElement("button");
        keyBtn.setAttribute("type", "button");
        keyBtn.classList.add("kb-key");

        switch (key) {
          case "{backspace}":
            keyBtn.innerHTML = "⌫";
            keyBtn.classList.add("kb-special");
            keyBtn.addEventListener("click", () => this.handleBackspace());
            break;

          case "{shift}":
            keyBtn.innerHTML = "⇧";
            keyBtn.classList.add("kb-special");
            if (this.isShift) keyBtn.classList.add("kb-active");
            keyBtn.addEventListener("click", () => this.toggleShift());
            break;

          case "{enter}":
            keyBtn.innerHTML = "↵";
            keyBtn.classList.add("kb-special", "kb-enter");
            keyBtn.addEventListener("click", () => this.handleEnter());
            break;

          case "{space}":
            keyBtn.innerHTML = "";
            keyBtn.classList.add("kb-space");
            keyBtn.addEventListener("click", () => this.handleInput(" "));
            break;

          case "{123}":
            keyBtn.innerHTML = "123";
            keyBtn.classList.add("kb-special");
            keyBtn.addEventListener("click", () => this.switchLayout("numbers"));
            break;

          case "{abc}":
            keyBtn.innerHTML = "ABC";
            keyBtn.classList.add("kb-special");
            keyBtn.addEventListener("click", () => this.switchLayout("default"));
            break;

          default:
            keyBtn.textContent = key;
            keyBtn.addEventListener("click", () => this.handleInput(key));
            break;
        }

        rowDiv.appendChild(keyBtn);
      });

      keyContainer.appendChild(rowDiv);
    });

    // Replace existing if any
    const existing = document.getElementById("virtual-keyboard");
    if (existing) {
      existing.replaceWith(keyContainer);
    } else {
      document.body.appendChild(keyContainer); // Append to body to be fixed at bottom
    }

    this.el = keyContainer;
    
    if (this.isVisible) {
      this.el.classList.add("visible");
    }
  }

  handleInput(char) {
    const start = this.inputElement.selectionStart;
    const end = this.inputElement.selectionEnd;
    const value = this.inputElement.value;

    this.inputElement.value = value.substring(0, start) + char + value.substring(end);
    this.inputElement.selectionStart = this.inputElement.selectionEnd = start + 1;
    this.inputElement.focus();
    
    // Trigger input event for bound listeners
    this.inputElement.dispatchEvent(new Event("input", { bubbles: true }));

    if (this.isShift) {
        this.toggleShift(); // Auto-unshift after character
    }
  }

  handleBackspace() {
    const start = this.inputElement.selectionStart;
    const end = this.inputElement.selectionEnd;
    const value = this.inputElement.value;

    if (start === end && start > 0) {
      this.inputElement.value = value.substring(0, start - 1) + value.substring(end);
      this.inputElement.selectionStart = this.inputElement.selectionEnd = start - 1;
    } else if (start !== end) {
      this.inputElement.value = value.substring(0, start) + value.substring(end);
      this.inputElement.selectionStart = this.inputElement.selectionEnd = start;
    }
    
    this.inputElement.focus();
    this.inputElement.dispatchEvent(new Event("input", { bubbles: true }));
  }

  toggleShift() {
    this.isShift = !this.isShift;
    this.currentLayout = this.isShift ? "shift" : "default";
    this.render();
  }

  switchLayout(name) {
    this.currentLayout = name;
    this.isShift = false;
    this.render();
  }

  toggle() {
    this.isVisible = !this.isVisible;
    this.updateVisibility();
  }

  show() {
    this.isVisible = true;
    this.updateVisibility();
  }

  hide() {
    this.isVisible = false;
    this.updateVisibility(false);
  }

  updateVisibility(showInputFocus = true) {
    const kb = document.getElementById("virtual-keyboard");
    const footer = document.querySelector(".chat-footer-wrapper");
    const appShell = document.querySelector(".app");
    
    if (this.isVisible) {
      kb?.classList.add("visible");
      const kbHeight = kb?.offsetHeight || 280;
      
      if (footer) {
        footer.style.bottom = `${kbHeight}px`;
      }
      
      // Push content up effectively
      if (appShell) {
          appShell.classList.add("keyboard-open");
      }
      
      // Scroll to bottom of chat
      const messageList = document.getElementById("chat-message-list");
      if (messageList) {
          messageList.scrollTop = messageList.scrollHeight;
      }

    } else {
      kb?.classList.remove("visible");
      
      if (footer) {
        footer.style.bottom = "0";
      }
      
       if (appShell) {
          appShell.classList.remove("keyboard-open");
      }
    }
  }

  handleEnter() {
      // Trigger "Find" button click or form submit
      const sendBtn = document.getElementById("chat-send-btn");
      if (sendBtn && !sendBtn.disabled) {
          sendBtn.click();
      }
  }
}
