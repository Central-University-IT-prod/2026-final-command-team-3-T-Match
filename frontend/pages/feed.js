import { renderAppShell, renderBrandTopbar } from "../components/layout.js";
import { SwipeCards } from "../components/swipe-cards.js";
import { buildDisplayName, escapeHtml, formatGender, resolveMediaUrl } from "../utils.js";

function renderLoadingState() {
  return `
    <div class="empty-state">
      <div class="global-spinner" style="margin-bottom: 24px;"></div>
      <div class="empty-state-title">Подбираем рекомендации</div>
      <div class="empty-state-text">Сейчас загрузим для вас самые релевантные анкеты.</div>
    </div>
  `;
}

function renderEmptyState() {
  return `
    <div class="empty-state">
      <svg viewBox="0 0 24 24" width="64" height="64" stroke="currentColor" stroke-width="1.5" fill="none" class="empty-icon"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
      <div class="empty-state-title">Анкеты закончились</div>
      <div class="empty-state-text">Зайдите позже, мы найдем для вас новые рекомендации</div>
    </div>
  `;
}

function mapRecommendationToCard(recommendation) {
  const user = recommendation.recommended_user || {};
  const name = buildDisplayName([user.first_name, user.last_name]);
  const age = user.age ? `, ${user.age}` : "";
  const explanation = recommendation.explanation || {};
  const badges = explanation.badges?.length
    ? explanation.badges.slice(0, 3)
    : recommendation.explanation_reasons?.slice(0, 3) || recommendation.explanation_categories?.slice(0, 3) || [];
  const summary =
    explanation.summary ||
    recommendation.explanation_reasons?.[0] ||
    "Совместимость рассчитана по вашим поведенческим сигналам.";
  const meta = recommendation.explanation_categories?.length
    ? recommendation.explanation_categories.join(" • ")
    : formatGender(user.gender);

  return {
    id: recommendation.id,
    recommendationId: recommendation.id,
    userId: user.id,
    name,
    age,
    meta,
    image: resolveMediaUrl(user.photo_url, "assets/card-photo.svg"),
    matchScore: Math.max(1, Math.min(100, Math.round(recommendation.score || 0))),
    badges,
    summary,
    explanationReasons: recommendation.explanation_reasons || [],
    explanationCategories: recommendation.explanation_categories || [],
    explanation,
    recommendedUser: user,
  };
}

function buildCardSkeletonMarkup(cardClass = "back-1") {
  return `
    <div class="match-card match-card-skeleton ${cardClass}" data-skeleton="true" aria-hidden="true">
      <div class="card-photo skeleton-block"></div>
      <div class="profile-row">
        <div class="skeleton-line skeleton-line-name"></div>
      </div>
      <div class="profile-meta skeleton-line skeleton-line-meta"></div>

      <div class="compatibility-container">
        <div class="skeleton-pill"></div>
        <div class="skeleton-line skeleton-line-summary"></div>
        <div class="match-criteria">
          <span class="criterion criterion-skeleton"></span>
          <span class="criterion criterion-skeleton criterion-skeleton-wide"></span>
          <span class="criterion criterion-skeleton"></span>
        </div>
        <div class="skeleton-line skeleton-line-meta-note"></div>
      </div>

      <div class="card-actions card-actions-skeleton">
        <div class="action-circle action-circle-skeleton"></div>
        <div class="action-hint action-hint-skeleton">
          <span class="skeleton-line skeleton-line-hint"></span>
          <span class="skeleton-line skeleton-line-hint skeleton-line-hint-short"></span>
        </div>
        <div class="action-circle action-circle-skeleton action-circle-skeleton-primary"></div>
      </div>
    </div>
  `;
}

function buildCardMarkup(profile, cardClass, isVisible) {
  const badges = profile.badges
    .map((criterion) => `<span class="criterion">${escapeHtml(criterion)}</span>`)
    .join("");

  return `
    <div
      class="match-card ${cardClass}"
      ${isVisible ? "" : 'style="display:none;"'}
      data-id="${escapeHtml(profile.recommendationId)}"
      data-recommendation-id="${escapeHtml(profile.recommendationId)}"
      data-user-id="${escapeHtml(profile.userId)}"
    >
      <img class="card-photo" src="${profile.image}" alt="Фото ${escapeHtml(profile.name)}" />
      <div class="profile-row">
        <div class="profile-name">${escapeHtml(profile.name)}${escapeHtml(profile.age)}</div>
      </div>

      <div class="compatibility-container">
        <button
          class="compatibility-badge"
          type="button"
          data-action="show-explanation"
          data-tooltip="Нажмите, чтобы увидеть объяснение совместимости"
          aria-label="Почему мы подходим"
        >
          <span class="match-score">${profile.matchScore}%</span>
          <span class="match-label">совпадение</span>
        </button>
        <div class="match-summary">${escapeHtml(profile.summary)}</div>
        <div class="match-meta-note">${escapeHtml(profile.meta)}</div>
      </div>

      <div class="card-actions">
        <button class="action-circle" type="button" data-swipe-direction="left" aria-label="Пропустить">&times;</button>
        <div class="action-hint">Влево - пропустить<br />вправо - лайк</div>
        <button class="action-circle" type="button" data-swipe-direction="right" aria-label="Лайкнуть">&#10003;</button>
      </div>
    </div>
  `;
}

function buildCards(recommendations) {
  const reversed = [...recommendations].reverse();
  const length = reversed.length;

  return reversed
    .map((profile, index) => {
      let cardClass = "ghost";
      let isVisible = false;

      if (index === length - 1) {
        cardClass = "main";
        isVisible = true;
      } else if (index === length - 2) {
        cardClass = "back-1";
        isVisible = true;
      } else if (index === length - 3) {
        cardClass = "back-2";
        isVisible = true;
      }

      return buildCardMarkup(profile, cardClass, isVisible);
    })
    .join("");
}

export const feedPage = {
  render({ store }) {
    const badges = store.getState().ui.badges;

    return renderAppShell({
      mainClass: "screen feed-screen",
      topbar: renderBrandTopbar({ title: "Мэтч" }),
      activeNav: "feed",
      badges,
      showBottomNav: true,
      content: `
        <div class="feed-flex-container">
          <div class="section-title">Найди себе пару</div>
          <div class="card-stack" id="feed-card-stack">${renderLoadingState()}</div>
        </div>
      `,
    });
  },


  init({ actions, router, ui, services }) {
    const cardStack = document.getElementById("feed-card-stack");
    if (!cardStack) {
      return null;
    }

    let swipeCards = null;
    let recommendations = [];
    let loadNextPromise = null;

    const destroySwipeCards = () => {
      if (swipeCards) {
        swipeCards.destroy();
        swipeCards = null;
      }
    };

    const findRecommendation = ({ recommendationId = null, userId = null } = {}) =>
      recommendations.find(
        (item) =>
          item.recommendationId === recommendationId || (userId && item.userId === userId),
      ) || null;

    const createSwipeCards = () => {
      swipeCards = new SwipeCards(cardStack, {
        onAction: async ({ action, cardElement }) => {
          const recommendationId = cardElement?.dataset.recommendationId;
          const targetUserId = cardElement?.dataset.userId;
          const swipedRecommendation = findRecommendation({ recommendationId, userId: targetUserId });

          let result;

          try {
            result = await actions.sendSwipeAction(targetUserId, action, recommendationId);
          } catch (error) {
            recommendations = swipedRecommendation ? [swipedRecommendation] : [];
            renderStack();
            throw error;
          }

          recommendations = recommendations.filter(
            (item) =>
              item.recommendationId !== recommendationId &&
              (!targetUserId || item.userId !== targetUserId),
          );

          cardStack.classList.add("is-loading-next");

          try {
            await loadNextRecommendation();
          } catch (error) {
            cardStack.classList.remove("is-loading-next");
            ui.toastManager.show(
              error.message || "Не удалось дозагрузить следующие рекомендации.",
              "error",
            );
          }

          if (result?.match_id) {
            ui.matchOverlay.show({
              matchedUser: swipedRecommendation?.recommendedUser || {},
              currentUser: services.sessionService.getUser(),
              onComplete: () => {
                 router.navigate(`/chat?match=${result.match_id}`);
              }
            });
          }
        },
        onActionError: (error) => {
          ui.toastManager.show(error.message || "Не удалось совершить действие.", "error");
        },
      });
    };

    const renderStack = () => {
      destroySwipeCards();

      if (!recommendations.length) {
        cardStack.classList.remove("is-loading-next");
        cardStack.innerHTML = renderEmptyState();
        return;
      }

      cardStack.classList.remove("is-loading-next");
      cardStack.innerHTML = `${buildCardSkeletonMarkup()}${buildCards(recommendations)}`;
      createSwipeCards();
    };

    const loadNextRecommendation = () => {
      if (loadNextPromise) {
        return loadNextPromise;
      }

      loadNextPromise = (async () => {
        try {
          const recommendation = await actions.loadNextRecommendation();
          recommendations = [mapRecommendationToCard(recommendation)];
          renderStack();
          return recommendations[0];
        } catch (error) {
          recommendations = [];
          destroySwipeCards();
          cardStack.classList.remove("is-loading-next");

          if (error?.status === 404) {
            cardStack.innerHTML = renderEmptyState();
            return null;
          }

          cardStack.innerHTML = renderEmptyState();
          throw error;
        }
      })();

      return loadNextPromise.finally(() => {
        loadNextPromise = null;
      });
    };

    const handleClick = (event) => {
      const badge = event.target.closest("[data-action='show-explanation']");
      if (badge) {
        const card = badge.closest(".match-card");
        const recommendation = recommendations.find(
          (item) => item.recommendationId === card?.dataset.recommendationId,
        );

        ui.explanationModal.open({
          userId: recommendation?.userId || "unknown",
          userName: recommendation?.name || "Пара",
          score: recommendation?.matchScore || null,
          explanation: recommendation?.explanation || {},
          reasons: recommendation?.explanationReasons || [],
          categories: recommendation?.explanationCategories || [],
        });
        return;
      }

      const button = event.target.closest("[data-swipe-direction]");
      if (!button || !swipeCards) {
        return;
      }

      const direction = button.getAttribute("data-swipe-direction");
      swipeCards.programmaticSwipe(direction);
    };

    const load = async () => {
      cardStack.innerHTML = renderLoadingState();

      try {
        await loadNextRecommendation();
      } catch (error) {
        cardStack.innerHTML = renderEmptyState();
        ui.toastManager.show(error.message || "Не удалось загрузить рекомендации.", "error");
      }
    };

    cardStack.addEventListener("click", handleClick);
    load();

    return () => {
      cardStack.removeEventListener("click", handleClick);
      destroySwipeCards();
    };
  },
};
