import { html, nothing, type TemplateResult } from "lit";
import {
  type AutoOverviewCallbacks,
  type AutoOverviewState,
  type HaRepoMeta,
  type OverviewHassApi,
  fmtNumber,
  renderAutoOverview,
  renderStatusPill,
} from "@faserf/ha-ui";
import { getStrings, resolvePanelLang } from "../i18n";

function findEntityState(
  hass: OverviewHassApi | undefined,
  state: AutoOverviewState,
  pattern: RegExp,
): string | null {
  const states = hass?.states;
  if (!states) return null;
  for (const ent of state.entities) {
    if (pattern.test(ent.entity_id)) {
      const val = states[ent.entity_id]?.state;
      if (val && val !== "unknown" && val !== "unavailable") {
        return val;
      }
    }
  }
  return null;
}

/**
 * Hybrid Overview matching ha-openwrt: compact router KPI cards passed via
 * `HaPanelBase.getOverviewSlots().beforeDevicesSlot`.
 */
export function renderHomeKpis(
  hass: OverviewHassApi | undefined,
  meta: HaRepoMeta,
  state: AutoOverviewState,
): TemplateResult | typeof nothing {
  if (state.entities.length === 0) return nothing;
  const t = getStrings(resolvePanelLang(hass));
  const onlineVal = findEntityState(hass, state, /online|connected|internet_status|link_status/i);
  const wanIp = findEntityState(hass, state, /external_ip|wan_ip|ip_address/i);
  const clientCount = state.entities.filter(
    (e) => e.platform === meta.domain && e.entity_id.startsWith("device_tracker.") && hass?.states?.[e.entity_id]?.state === "home",
  ).length;
  const isOnline = onlineVal === "on" || onlineVal === "connected" || onlineVal === "online" || onlineVal === "true";

  return html`
    <div class="ha-tab-enter" style="margin-bottom:12px">
      <div class="ha-ov-kpi-row">
        <div class="ha-ov-kpi">
          <div class="ha-hero-eyebrow">${t.routerStatus}</div>
          <div style="margin-top:6px">
            ${onlineVal !== null
              ? renderStatusPill(isOnline ? t.online : t.offline, isOnline ? "pos" : "neg")
              : renderStatusPill("—", "neutral")}
          </div>
        </div>
        <div class="ha-ov-kpi">
          <div class="ha-hero-eyebrow">${t.clients}</div>
          <div class="ha-ov-kpi-val">${clientCount > 0 ? fmtNumber(clientCount) : "—"}</div>
        </div>
        <div class="ha-ov-kpi">
          <div class="ha-hero-eyebrow">${t.wanIp}</div>
          <div style="margin-top:6px;font-weight:700;font-size:0.92rem;word-break:break-all">
            <code>${wanIp ?? "—"}</code>
          </div>
        </div>
      </div>
    </div>
  `;
}

export function renderHomeView(
  hass: OverviewHassApi | undefined,
  meta: HaRepoMeta,
  state: AutoOverviewState,
  callbacks: AutoOverviewCallbacks,
): TemplateResult {
  return renderAutoOverview(hass, meta, state, callbacks, {
    beforeDevicesSlot: renderHomeKpis(hass, meta, state),
  });
}
