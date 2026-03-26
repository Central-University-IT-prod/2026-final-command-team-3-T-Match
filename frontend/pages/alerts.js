import { escapeHtml } from "../utils.js";

function renderAlert(alert) {
  const action = alert.actionLabel
    ? `<button class="btn-soft alert-action-button" type="button" data-link="${alert.actionPath}">${escapeHtml(alert.actionLabel)}</button>`
    : "";

  return `
    <div class="alert-card">
      <div class="alert-card-row">
        <div class="alert-card-icon ${alert.iconClass}">${escapeHtml(alert.icon)}</div>
        <div class="alert-card-body">
          <div class="alert-card-title">${escapeHtml(alert.title)}</div>
          <div class="alert-card-text">${escapeHtml(alert.description)}</div>
          <div class="alert-card-time">${escapeHtml(alert.time)}</div>
          ${action}
        </div>
      </div>
    </div>
  `;
}

export const alertsPage = {
  render({ store }) {
    const badges = store.getState().ui.badges;
    const alerts = getMockAlerts();

    return renderAppShell({
      topbar: renderBrandTopbar({ title: "Мэтч" }),
      activeNav: "alerts",
      badges,
      showBottomNav: true,
      content: `
        <div class="section-title">Уведомления и действия</div>
        <div class="alerts-screen-list">
          ${alerts.map(renderAlert).join("")}
        </div>
      `,
    });
  },
};
