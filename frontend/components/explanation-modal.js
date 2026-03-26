import { BaseModal } from "./base-modal.js";
import { escapeHtml } from "../utils.js";

function factorIcon(type) {
  switch (type) {
    case "shared_categories":
      return "🧺";
    case "time_rhythm":
      return "⏰";
    case "shared_merchants":
      return "📍";
    case "preference_alignment":
      return "❤️";
    default:
      return "✨";
  }
}

function strengthLabel(strength) {
  switch (strength) {
    case "high":
      return "Сильный сигнал";
    case "medium":
      return "Хорошее совпадение";
    default:
      return "Дополнительный сигнал";
  }
}

function buildFallbackExplanation({ reasons = [], categories = [], summary = "" } = {}) {
  const sections = [
    ...categories.map((category) => ({
      icon: factorIcon("shared_categories"),
      title: category,
      description: "Категория совместимости, рассчитанная на основе ваших поведенческих паттернов.",
      strength: "Совпадение по категориям",
    })),
    ...reasons.map((reason) => ({
      icon: factorIcon("fallback"),
      title: reason,
      description: "Один из факторов, который повлиял на высокий скор совместимости.",
      strength: "Агрегированный сигнал",
    })),
  ].slice(0, 5);

  if (sections.length) {
    return {
      summary: summary || "Рекомендация собрана из нескольких поведенческих совпадений.",
      badges: categories.slice(0, 2).concat(reasons.slice(0, 2)).slice(0, 4),
      sections,
      note:
        "Объяснения строятся на анонимизированных сигналах и показывают только агрегированные причины совпадения.",
    };
  }

  return {
    summary:
      summary || "Совместимость рассчитана по обезличенным сигналам: привычкам, ритму жизни и пользовательским реакциям.",
    badges: ["Поведенческий профиль", "Ритм жизни"],
    sections: [
      {
        icon: factorIcon("fallback"),
        title: "Совместимость рассчитана",
        description: "Мы пока не получили детальную расшифровку, но пара уже выглядит многообещающе.",
        strength: "Базовый сигнал",
      },
      {
        icon: factorIcon("shared_categories"),
        title: "Похожие паттерны",
        description: "Алгоритм нашел пересечения в поведенческих сигналах и потребительских привычках.",
        strength: "Агрегированные категории",
      },
      {
        icon: factorIcon("time_rhythm"),
        title: "Близкий ритм жизни",
        description: "Ваши ежедневные сценарии и интересы выглядят достаточно согласованными.",
        strength: "Временные паттерны",
      },
    ],
    note:
      "Детальные объяснения появятся, когда бэкенд начнет отдавать расширенные причины совместимости для каждой рекомендации.",
  };
}

export class ExplanationModal {
  constructor() {
    this.modal = new BaseModal();
  }

  open({ userName = "Пара", score = null, explanation = {}, reasons = [], categories = [] } = {}) {
    const sectionsFromApi = Array.isArray(explanation?.factors)
      ? explanation.factors
          .filter((factor) => factor?.title)
          .slice(0, 5)
          .map((factor) => ({
            icon: factorIcon(factor.type),
            title: factor.title,
            description:
              factor.details?.length
                ? factor.details.join(" • ")
                : "Один из факторов, который повлиял на высокий скор совместимости.",
            strength: strengthLabel(factor.strength),
          }))
      : [];
    const explanationView = sectionsFromApi.length
      ? {
          summary:
            explanation.summary ||
            "Совместимость рассчитана по нескольким обезличенным поведенческим сигналам.",
          badges: Array.isArray(explanation.badges) ? explanation.badges.slice(0, 4) : [],
          sections: sectionsFromApi,
          note:
            "Все объяснения показываются в агрегированном виде: без сумм, адресов и отдельных транзакций.",
        }
      : buildFallbackExplanation({ reasons, categories, summary: explanation.summary });

    const badges = explanationView.badges?.length
      ? `
        <div class="explanation-badges">
          ${explanationView.badges
            .map((badge) => `<span class="explanation-badge-pill">${escapeHtml(badge)}</span>`)
            .join("")}
        </div>
      `
      : "";
    const sections = explanationView.sections
      .map(
        (section) => `
          <div class="explanation-item">
            <div class="explanation-icon">${escapeHtml(section.icon)}</div>
            <div class="explanation-text">
              <div class="explanation-strength">${escapeHtml(section.strength || "Сигнал совместимости")}</div>
              <div class="explanation-title">${escapeHtml(section.title)}</div>
              <div class="explanation-desc">${escapeHtml(section.description)}</div>
            </div>
          </div>
        `,
      )
      .join("");

    this.modal.open({
      title: "Объяснение совместимости",
      content: `
        <div class="explanation-hero">
          <div>
            <div class="explanation-eyebrow">Почему вы подходите</div>
            <div class="explanation-hero-title">${escapeHtml(userName)}</div>
          </div>
          ${score ? `<div class="explanation-score-pill">${escapeHtml(String(score))}% мэтч</div>` : ""}
        </div>
        <div class="explanation-summary">${escapeHtml(explanationView.summary)}</div>
        ${badges}
        <div class="explanation-section">
          ${sections}
        </div>
        <div class="explanation-note">
          <span>${escapeHtml(explanationView.note)}</span>
        </div>
      `,
    });
  }
}
