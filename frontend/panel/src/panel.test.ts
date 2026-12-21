import { describe, expect, it } from "vitest";
import { resolveInitialPanelRoute } from "@faserf/ha-ui";
import { getStrings, resolvePanelLang } from "./i18n";

describe("ha-speedport", () => {
  it("resolves initial panel route", () => {
    expect(resolveInitialPanelRoute({ startTab: "overview" }, "")).toEqual({
      tab: "overview",
      sysTab: "config",
    });
  });

  it("resolves DE/EN panel language from hass locale", () => {
    expect(resolvePanelLang({ locale: { language: "de" } })).toBe("de");
    expect(resolvePanelLang({ locale: { language: "en" } })).toBe("en");
    expect(getStrings("de").routerStatus).toBe("Router-Status");
    expect(getStrings("en").routerStatus).toBe("Router Status");
  });
});
