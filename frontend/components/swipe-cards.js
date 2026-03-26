export class SwipeCards {
  constructor(container, { onAction, onActionError } = {}) {
    this.container = container;
    this.onAction = onAction;
    this.onActionError = onActionError;
    this.cards = [];
    this.currentCard = null;
    this.startX = 0;
    this.startY = 0;
    this.isDragging = false;
    if (this.currentCard) this.currentCard.classList.remove("dragging");
    this.threshold = 100;

    this.boundStart = this.onStart.bind(this);
    this.boundMove = this.onMove.bind(this);
    this.boundEnd = this.onEnd.bind(this);

    this.init();
  }

  init() {
    if (!this.container) {
      return;
    }

    this.cards = Array.from(this.container.querySelectorAll(".match-card"));
    this.currentCard = this.cards.find((card) => card.classList.contains("main"));

    if (this.currentCard) {
      this.attachEventListeners(this.currentCard);
    }
  }

  destroy() {
    if (!this.currentCard) {
      return;
    }

    this.detachEventListeners(this.currentCard);
  }

  attachEventListeners(card) {
    card.addEventListener("touchstart", this.boundStart, { passive: true });
    card.addEventListener("touchmove", this.boundMove, { passive: false });
    card.addEventListener("touchend", this.boundEnd);
    card.addEventListener("mousedown", this.boundStart);
    card.addEventListener("mousemove", this.boundMove);
    card.addEventListener("mouseup", this.boundEnd);
    card.addEventListener("mouseleave", this.boundEnd);
  }

  detachEventListeners(card) {
    card.removeEventListener("touchstart", this.boundStart);
    card.removeEventListener("touchmove", this.boundMove);
    card.removeEventListener("touchend", this.boundEnd);
    card.removeEventListener("mousedown", this.boundStart);
    card.removeEventListener("mousemove", this.boundMove);
    card.removeEventListener("mouseup", this.boundEnd);
    card.removeEventListener("mouseleave", this.boundEnd);
  }

  onStart(event) {
    if (!this.currentCard) {
      return;
    }

    // Do not start drag when user taps action controls inside the card.
    if (event.target?.closest("[data-swipe-direction], [data-action='show-explanation']")) {
      return;
    }

    this.isDragging = true;
    this.currentCard.style.transition = "none";
    this.currentCard.classList.add("dragging");

    const pointer = event.type.includes("touch") ? event.touches[0] : event;
    this.startX = pointer.clientX;
    this.startY = pointer.clientY;
  }

  onMove(event) {
    if (!this.isDragging || !this.currentCard) {
      return;
    }

    const pointer = event.type.includes("touch") ? event.touches[0] : event;
    this.currentDeltaX = pointer.clientX - this.startX;
    this.currentDeltaY = pointer.clientY - this.startY;

    if (Math.abs(this.currentDeltaX) > 5 && event.cancelable) {
      event.preventDefault();
    }

    if (!this.ticking) {
      window.requestAnimationFrame(() => {
        this.updateCardPosition();
        this.ticking = false;
      });
      this.ticking = true;
    }
  }

  updateCardPosition() {
    if (!this.isDragging || !this.currentCard) return;
    
    const deltaX = this.currentDeltaX;
    const deltaY = this.currentDeltaY;
    const rotation = deltaX / 15; // smoother rotation
    
    this.currentCard.style.transform = `translate(${deltaX}px, ${deltaY}px) rotate(${rotation}deg)`;
    
    const opacity = Math.min(Math.abs(deltaX) / this.threshold, 1);
    if (deltaX > 0) {
      this.showIndicator("like", opacity);
    } else if (deltaX < 0) {
      this.showIndicator("pass", opacity);
    }
  }

  onEnd(event) {
    if (!this.isDragging || !this.currentCard) {
      return;
    }

    this.isDragging = false;
    this.currentCard.classList.remove("dragging");
    const pointer = event.type.includes("touch") ? event.changedTouches[0] : event;
    const deltaX = pointer.clientX - this.startX;
    
    // Smooth reset or out
    this.currentCard.style.transition = "transform 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275), opacity 0.4s ease";
    
    if (Math.abs(deltaX) > this.threshold) {
      const direction = deltaX > 0 ? "right" : "left";
      const action = deltaX > 0 ? "like" : "dislike";
      this.performSwipe(direction, action);
    } else {
      this.resetCard();
      this.hideIndicators();
    }
  }

  programmaticSwipe(direction) {
    if ((!this.currentCard) || (this.isAnimating)) {
      return;
    }

    if (direction !== "right" && direction !== "left") {
      return;
    }

    this.isAnimating = true;
    const isRight = direction === "right";
    const card = this.currentCard;

    // Remove dragging class to ensure clean state
    card.classList.remove("dragging");
    
    // 1. Initial "kick" movement
    card.style.willChange = "transform, opacity";
    card.style.transition = "transform 0.2s cubic-bezier(0.175, 0.885, 0.32, 1.275)";
    
    requestAnimationFrame(() => {
      card.style.transform = `translate(${isRight ? 40 : -40}px, -10px) rotate(${isRight ? 5 : -5}deg)`;
      this.showIndicator(isRight ? "like" : "pass", 0.4, card);
    });

    // 2. Trigger the full swipe after a short delay
    setTimeout(() => {
      this.performSwipe(direction, isRight ? "like" : "dislike");
    }, 200);
  }

  // Extracted logic from onEnd to be reusable
  async performSwipe(direction, action) {
    if (!this.currentCard) return;

    const swipedCard = this.currentCard;
    const cardId = swipedCard.dataset.id;
    
    if (navigator.vibrate) {
      action === "like" ? navigator.vibrate([30]) : navigator.vibrate([15, 30, 15]);
    }

    this.currentCard = null;
    swipedCard.classList.remove("dragging");
    swipedCard.classList.add("swiped-out");
    this.detachEventListeners(swipedCard);

    // Show next card immediately
    this.showNextCard(null);
    this.showIndicator(action === "like" ? "like" : "pass", 1, swipedCard);

    // Animate the card out
    try {
        await this.animateOut(direction, swipedCard);
    } finally {
        if (swipedCard.parentNode) {
            swipedCard.remove();
        }
        this.isAnimating = false;
        this.rebuildStack();
        if (this.cards.length === 0 && this.container.querySelectorAll(".swiped-out").length === 0) {
            this.showEmptyState();
        }
    }

    if (!this.onAction || !cardId) return;

    try {
      await this.onAction({ action, cardId, cardElement: swipedCard });
    } catch (error) {
       if (typeof this.onActionError === "function") {
        this.onActionError(error, { action, cardId, cardElement: swipedCard });
      }
    }
  }

  swipe(direction, action) {
      // Legacy method signature if called from elsewhere, redirect to performSwipe
      this.performSwipe(direction, action);
  }

  animateOut(direction, card) {
    const multiplier = direction === "right" ? 1 : -1;
    const screenWidth = window.innerWidth || 500;
    
    // Lock dimensions before animating to prevent layout collapse when classes change
    const rect = card.getBoundingClientRect();
    card.style.width = rect.width + "px";
    card.style.height = rect.height + "px";

    return new Promise((resolve) => {
      // Use requestAnimationFrame to ensure we are in a fresh paint frame
      requestAnimationFrame(() => {
        // Now set the transition for the exit flight
        card.style.transition = "transform 0.4s ease-in, opacity 0.4s ease-in";
        card.style.transform = `translate(${multiplier * screenWidth * 1.2}px, -60px) rotate(${multiplier * 30}deg)`;
        card.style.opacity = "0";
        
        // Listen for transition end
        const handleTransitionEnd = () => {
          card.removeEventListener("transitionend", handleTransitionEnd);
          resolve();
        };
        card.addEventListener("transitionend", handleTransitionEnd);
        
        // Safety timeout in case transitionend gets swallowed
        setTimeout(resolve, 500);
      });
    });
  }

  resetCard() {
    if (!this.currentCard) {
      return;
    }
    this.currentCard.style.transform = "translate(0px, 0px) rotate(0deg)";
  }

  showNextCard(previousCard) {
    if (previousCard) {
      this.detachEventListeners(previousCard);
      previousCard.remove();
    }

    this.rebuildStack();

    const hasAnimatingCards = this.container.querySelectorAll(".swiped-out").length > 0;
    if (this.cards.length === 0 && !hasAnimatingCards) {
      this.showEmptyState();
    }
  }

  restoreCard(card) {
    card.classList.remove("swiped-out");
    this.container.appendChild(card);
    card.style.transform = "translateY(0) scale(1) rotate(0deg)";
    card.style.opacity = "1";

    this.rebuildStack();
  }

  rebuildStack() {
    this.cards = Array.from(this.container.querySelectorAll(".match-card:not(.swiped-out)"));
    const reversedCards = [...this.cards].reverse();
    const previousCurrent = this.currentCard;
    const wasDragging = this.isDragging;
    this.currentCard = null;

    reversedCards.forEach((card, index) => {
      card.classList.remove("main", "back-1", "back-2", "ghost", "dragging");
      
      const isActivelyDragging = wasDragging && previousCurrent === card;
      
      if (!isActivelyDragging) {
        card.style.transform = "";
        card.style.opacity = "";
      }

      if (index === 0) {
        card.classList.add("main");
        card.style.display = "";
        this.currentCard = card;
        if (isActivelyDragging) {
          card.classList.add("dragging");
        }
      } else if (index === 1) {
        card.classList.add("back-1");
        card.style.display = "";
      } else if (index === 2) {
        card.classList.add("back-2");
        card.style.display = "";
      } else {
        card.classList.add("ghost");
        card.style.display = "none";
      }

      if (!isActivelyDragging) {
        const indicators = card.querySelectorAll(".swipe-indicator");
        indicators.forEach((indicator) => {
          indicator.style.opacity = "0";
        });
      }
    });

    if (this.currentCard && this.currentCard !== previousCurrent) {
      if (previousCurrent) {
        this.detachEventListeners(previousCurrent);
      }
      this.attachEventListeners(this.currentCard);
    }
  }

  showEmptyState() {
    this.container.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">💫</div>
        <div class="empty-title">Все просмотрено!</div>
        <div class="empty-subtitle">Возвращайтесь позже для новых рекомендаций</div>
      </div>
    `;
  }

  showIndicator(type, opacity, card = this.currentCard) {
    if (!card) {
      return;
    }

    const selector = type === "like" ? ".like-indicator" : ".pass-indicator";
    let indicator = card.querySelector(selector);

    if (!indicator) {
      indicator = document.createElement("div");
      indicator.className = `swipe-indicator ${type}-indicator`;
      indicator.textContent = type === "like" ? "❤️" : "✕";
      card.appendChild(indicator);
    }

    indicator.style.opacity = opacity;
  }

  hideIndicators() {
    if (!this.currentCard) {
      return;
    }

    const indicators = this.currentCard.querySelectorAll(".swipe-indicator");
    indicators.forEach((indicator) => {
      indicator.style.opacity = "0";
    });
  }
}
