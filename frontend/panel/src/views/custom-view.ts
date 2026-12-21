import { html, type TemplateResult } from "lit";
import {
  type AutoOverviewState,
  type HaRepoMeta,
  type OverviewHassApi,
  renderEmptyState,
  renderHeroCard,
  renderStatusPill,
} from "@faserf/ha-ui";
import { getStrings, resolvePanelLang } from "../i18n";

/**
 * Speedport Router Details view — mirrors ha-openwrt solid-surface cards
 * and surfaces live router metadata & telemetry from HA entities.
 */
export function renderCustomView(
  meta: HaRepoMeta,
  hass?: OverviewHassApi,
  overview?: AutoOverviewState,
): TemplateResult {
  const t = getStrings(resolvePanelLang(hass));
  const devices = Object.values(overview?.devices ?? {});
  const primaryDev = devices[0];
  const sensors = (overview?.entities ?? []).filter(
    (e) => e.entity_id.startsWith("sensor.") || e.entity_id.startsWith("binary_sensor."),
  );

  return html`
    <div class="ha-tab-enter" style="display:flex;flex-direction:column;gap:12px">
      ${renderHeroCard({
        eyebrow: meta.domain,
        value: primaryDev?.name_by_user || primaryDev?.name || t.detailsTitle,
        subtitle: [primaryDev?.manufacturer || "Telekom", primaryDev?.model, primaryDev?.sw_version]
          .filter(Boolean)
          .join(" · "),
        badge: renderStatusPill(`v${meta.version}`, "accent"),
      })}

      <div
        style="padding:14px;border-radius:var(--faserf-radius-lg,16px);background:var(--faserf-surface,var(--surface));border:1px solid var(--faserf-border,var(--border));box-shadow:var(--faserf-shadow-1)"
      >
        <div class="ha-hero-eyebrow" style="margin-bottom:8px">${t.diagnostics}</div>
        ${sensors.length === 0
          ? renderEmptyState({ title: t.detailsTitle, subtitle: t.noDetails })
          : html`
              <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px">
                ${sensors.slice(0, 16).map((ent) => {
                  const st = hass?.states?.[ent.entity_id];
                  const val = st?.state;
                  const unit = typeof st?.attributes?.unit_of_measurement === "string" ? st.attributes.unit_of_measurement : "";
                  const label = ent.name || ent.original_name || ent.entity_id.split(".")[1];
                  const display = val && val !== "unknown" && val !== "unavailable" ? `${val}${unit ? ` ${unit}` : ""}` : "—";
                  return html`
                    <div
                      style="padding:10px 12px;border-radius:10px;background:var(--faserf-surface-2,var(--surface-2));border:1px solid var(--faserf-border,var(--border))"
                    >
                      <div style="font-size:0.74rem;color:var(--faserf-text-muted,var(--muted))">${label}</div>
                      <div style="font-size:0.98rem;font-weight:700;margin-top:2px;word-break:break-word">${display}</div>
                    </div>
                  `;
                })}
              </div>
            `}
      </div>
    </div>
  `;
}
