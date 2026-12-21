export type PanelLang = "en" | "de";

export function resolvePanelLang(hass?: object): PanelLang {
  const h = hass as { locale?: { language?: string }; language?: string } | undefined;
  const raw = (h?.locale?.language ?? h?.language ?? "").toLowerCase();
  return raw.startsWith("de") ? "de" : "en";
}

const EN = {
  routerStatus: "Router Status",
  online: "Online",
  offline: "Offline",
  unknown: "Unknown",
  devices: "Entities",
  wanIp: "WAN / External IP",
  clients: "Connected Devices",
  wifi: "Wi-Fi",
  detailsTitle: "Speedport Router Details",
  noDetails: "No live router state available yet.",
  refresh: "Refresh",
  settings: "Settings",
  diagnostics: "Live Telemetry",
};

const DE: typeof EN = {
  routerStatus: "Router-Status",
  online: "Online",
  offline: "Offline",
  unknown: "Unbekannt",
  devices: "Entitäten",
  wanIp: "WAN- / Externe IP",
  clients: "Verbundene Geräte",
  wifi: "WLAN",
  detailsTitle: "Speedport Router-Details",
  noDetails: "Noch keine Live-Routerdaten verfügbar.",
  refresh: "Aktualisieren",
  settings: "Einstellungen",
  diagnostics: "Live-Telemetrie",
};

export type PanelStrings = typeof EN;

export function getStrings(lang: PanelLang): PanelStrings {
  return lang === "de" ? DE : EN;
}
