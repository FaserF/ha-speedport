import { html, type TemplateResult } from "lit";
import {
  type AsyncViewState,
  type AutoOverviewState,
  type HaRepoMeta,
  type OverviewHassApi,
  fmtValue,
  renderAsyncView,
  renderEmptyState,
  renderHeroCard,
  renderStatusPill,
} from "@faserf/ha-ui";
import { getStrings, resolvePanelLang } from "../i18n";

function buildViewState(overview?: AutoOverviewState): AsyncViewState<AutoOverviewState> {
  if (overview?.loading && !overview.entities.length) return { status: "loading" };
  if (overview?.error) return { status: "error", error: overview.error, message: overview.error };
  const data: AutoOverviewState = overview ?? {
    entities: [],
    devices: {},
    query: "",
    platformFilter: "all",
    expandedEntityIds: {},
  };
  return { status: "data", data };
}

/**
 * Speedport Router Details view — preserves rich router metadata & live telemetry
 * using @faserf/ha-ui v10 renderAsyncView, fmtValue, and shared ha-std-* tokens.
 */
export function renderCustomView(
  meta: HaRepoMeta,
  hass?: OverviewHassApi,
  overview?: AutoOverviewState,
): TemplateResult {
  const t = getStrings(resolvePanelLang(hass));
  const rendered = renderAsyncView(buildViewState(overview), {
    renderData: (data) => {
      const devices = Object.values(data.devices ?? {});
      const primaryDev = devices[0];
      const sensors = (data.entities ?? []).filter(
        (e) => e.entity_id.startsWith("sensor.") || e.entity_id.startsWith("binary_sensor."),
      );

      return html`
        <div class="ha-tab-enter ha-std-shell">
          ${renderHeroCard({
            eyebrow: meta.domain,
            value: primaryDev?.name_by_user || primaryDev?.name || t.detailsTitle,
            subtitle: [primaryDev?.manufacturer || "Telekom", primaryDev?.model, primaryDev?.sw_version]
              .filter(Boolean)
              .join(" · "),
            badge: renderStatusPill(`v${meta.version}`, "accent"),
          })}

          <div class="ha-std-card">
            <div class="ha-hero-eyebrow">${t.diagnostics}</div>
            ${sensors.length === 0
              ? renderEmptyState({ title: t.detailsTitle, subtitle: t.noDetails })
              : html`
                  <div class="ha-std-kpi-grid">
                    ${sensors.slice(0, 16).map((ent) => {
                      const st = hass?.states?.[ent.entity_id];
                      const val = st?.state;
                      const unit = typeof st?.attributes?.unit_of_measurement === "string" ? st.attributes.unit_of_measurement : "";
                      const label = ent.name || ent.original_name || ent.entity_id.split(".")[1];
                      const display = val && val !== "unknown" && val !== "unavailable" ? `${fmtValue(val)}${unit ? ` ${unit}` : ""}` : "—";
                      return html`
                        <div class="ha-std-row">
                          <span class="ha-std-kpi-label">${label}</span>
                          <strong class="ha-std-kpi-value">${display}</strong>
                        </div>
                      `;
                    })}
                  </div>
                `}
          </div>
        </div>
      `;
    },
  });
  return html`${rendered}`;
}
