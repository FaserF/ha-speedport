<!-- readme:header-start -->
<!-- ha-marketplace:exclude-start -->
<p align="center">
  <img src="https://opengraph.githubassets.com/1/FaserF/ha-speedport" alt="Telekom Speedport Banner" width="100%">
</p>
<!-- ha-marketplace:exclude-end -->

# Telekom Speedport

<!-- ha-marketplace:exclude-start -->
[![CI](https://img.shields.io/github/actions/workflow/status/FaserF/ha-speedport/ci.yml?label=CI&style=flat-square)](https://github.com/FaserF/ha-speedport/actions/workflows/ci.yml)
[![Downloads](https://img.shields.io/github/downloads/FaserF/ha-speedport/latest/speedport.zip?label=Downloads&style=flat-square)](https://github.com/FaserF/ha-speedport/releases)
[![GitHub Release](https://img.shields.io/github/v/release/FaserF/ha-speedport?style=flat-square)](https://github.com/FaserF/ha-speedport/releases)
[![License](https://img.shields.io/github/license/FaserF/ha-speedport?style=flat-square)](LICENSE)
[![Home Assistant Marketplace](https://img.shields.io/badge/HA-Marketplace-blue?style=flat-square)](https://my.home-assistant.io/redirect/marketplace_repository/?repository=FaserF/ha-speedport&category=integration)
[![Add to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=speedport)
[![Documentation](https://img.shields.io/badge/docs-Documentation-blue?style=flat-square)](https://faserf.github.io/ha-speedport/)
<!-- ha-marketplace:exclude-end -->

Home Assistant integration for Telekom Speedport Modem/Router

## 🧭 Quick Links

[📖 Docs](https://faserf.github.io/ha-speedport/) · [🚀 Quickstart](#-quickstart) · [📦 Installation](#-installation) · [🐛 Issues](https://github.com/FaserF/ha-speedport/issues) · [🏠 All HA Projects](https://faserf.github.io/hassio-addons/store/) · [🤝 Contributing](#-contributing) · [❤️ Support](#-support-this-project) · [📄 License](#-license)
<!-- readme:header-end -->

<!-- readme:docs-start -->
## 📖 Website, Live Demo & Documentation

> Explore the documentation at **[https://faserf.github.io/ha-speedport/](https://faserf.github.io/ha-speedport/)** — configuration guides, usage examples, and troubleshooting.

[🛡️ Security](https://faserf.github.io/ha-speedport/security/)
<!-- readme:docs-end -->

<!-- readme:auto-start -->

## 🏗️ Overview

Home Assistant integration for Telekom Speedport Modem/Router

- **Home Assistant Domain:** `speedport` (`local_polling`)

## 📋 Prerequisites

- Home Assistant `2026.3.0+`
- HACS / Home Assistant Marketplace (recommended) or manual copy

## 🚀 Quickstart

1. Install via **Home Assistant Marketplace** or copy `custom_components/speedport` into your HA `/config/custom_components/`.
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration** and select **Telekom Speedport**.

## ⚙️ Configuration

| Key | Scope | Type | Description |
| :--- | :--- | :--- | :--- |
| `host` | `config:user, config:reconfigure` | `string/auto` | Host or IP address |
| `password` | `config:user, config:reconfigure, config:reauth_confirm` | `string/auto` | Router password |
| `use_https` | `config:user` | `string/auto` | Use HTTPS |
| `privacy_accepted` | `config:privacy` | `string/auto` | I understand and accept this data processing |
| `sentinel_issues_opt_in` | `config:privacy` | `string/auto` | Optional: Share redacted error & diagnostic reports via HA Sentinel |
| `sentinel_analytics_opt_in` | `config:privacy` | `string/auto` | Optional: Share anonymous usage counters via HA Sentinel |
| `update_interval` | `options:init` | `option` | Update interval (seconds) |
| `enable_device_tracker` | `options:init` | `option` | Enable device tracking |
| `logout_after_fetch` | `options:init` | `option` | Log out after each fetch (prevents Telekom Zuhause App lockout) |
| `auto_backup` | `options:backup_init` | `option` | Automatic Backup before Update |
| `backup_retention_days` | `options:backup_init` | `option` | Backup retention period (days) |

## 🔌 Services & Endpoints

**Home Assistant Services:** `speedport.create_backup`, `speedport.generate_report`, `speedport.get_raw_data`, `speedport.reboot`, `speedport.reconnect`, `speedport.wps_on`

## 🔌 Integrations & Protocols

| Integration | Protocol | Description |
| :--- | :--- | :--- |
| **Home Assistant Supervisor / Core** | `native` | Standardized `faserf-ha-templates` / `faserf-addon-sdk` lifecycle & repairs |

## 🛠️ Troubleshooting

- `cannot_connect`: Unable to connect to the Speedport router
- `invalid_auth`: Invalid password
- `invalid_url`: Invalid URL format.
- `no_results`: No matching results found. Please adjust your search.
- `privacy_required`: Please confirm the data processing notice to continue.
- `timeout`: Connection timed out. Please try again.
- `unknown`: An unexpected error occurred

<!-- readme:auto-end -->

<!-- readme:install-start -->
<!-- ha-marketplace:exclude-start -->
## 📦 Installation

### Home Assistant Marketplace (fka HACS) (Recommended)

1. Open **Home Assistant Marketplace** (or **HACS**) in Home Assistant.
2. Search for **ha-speedport** (or add `https://github.com/FaserF/ha-speedport` as a custom repository).
3. Download the integration and restart Home Assistant.
4. Add the integration via **Settings → Devices & Services → Add Integration** (`speedport`).

> 💡 **Browse all FaserF Home Assistant integrations & add-ons:** [https://faserf.github.io/hassio-addons/store/](https://faserf.github.io/hassio-addons/store/)

<!-- ha-marketplace:exclude-end -->
<!-- readme:install-end -->

<!-- readme:ecosystem-start -->
## 🌐 FaserF Ecosystem

Part of the **FaserF Home Assistant Ecosystem** — discover more integrations and Supervisor apps in the **[Unified HA Store](https://faserf.github.io/hassio-addons/store/)**.

[Store Listing](https://faserf.github.io/hassio-addons/store/ha-speedport/) · [Browse All HA Apps & Integrations](https://faserf.github.io/hassio-addons/store/) · [Optional: HA Sentinel Docs](https://faserf.github.io/ha-sentinel/)
<!-- readme:ecosystem-end -->

<!-- readme:support-start -->
## ❤️ Support This Project

> I maintain this project in my **free time** — bug hunting, new features, and testing on real hardware. Every donation helps keep open-source projects independent and 100% free.

<div align="center">

[![GitHub Sponsors](https://img.shields.io/badge/Sponsor%20on-GitHub-%23EA4AAA?style=for-the-badge&logo=github-sponsors&logoColor=white)](https://github.com/sponsors/FaserF)&nbsp;&nbsp;
[![PayPal](https://img.shields.io/badge/Donate%20via-PayPal-%2300457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/FaserF)

</div>

More sponsorship options: [https://github.com/sponsors/FaserF](https://github.com/sponsors/FaserF)
<!-- readme:support-end -->

<!-- readme:footer-start -->
## 🤝 Contributing

Contributions, issues, and feature requests are welcome via the [issues page](https://github.com/FaserF/ha-speedport/issues).

## 📄 License

Distributed under the [MIT License](LICENSE).
<!-- readme:footer-end -->
