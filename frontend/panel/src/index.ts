import { customElement } from "lit/decorators.js";
import repoMeta from "virtual:ha-repo-meta";
import { HaPanelBase, haStandardPanelStyles, type HaRepoMeta } from "@faserf/ha-ui";
import { renderCustomView } from "./views/custom-view";
import { renderHomeView } from "./views/home-view";

@customElement("speedport-panel")
export class HaIntegrationPanel extends HaPanelBase {
  static styles = [...HaPanelBase.baseStyles, haStandardPanelStyles];

  protected get repoMeta(): HaRepoMeta {
    return repoMeta;
  }

  protected renderHomeSection() {
    return renderHomeView(this.hass, repoMeta, this._overview, this.getOverviewCallbacks());
  }

  protected renderCustomSection() {
    return renderCustomView(repoMeta, this.hass, this._overview);
  }
}
