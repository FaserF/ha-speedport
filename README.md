<!-- readme:header-start -->
<!-- ha-marketplace:exclude-start -->
<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=03a9f4&height=200&section=header&text=Telekom%20Speedport&fontSize=44&fontColor=ffffff&fontAlignY=40&desc=Home%20Assistant%20integration%20for%20Telekom%20Speedport%20Modem/Router&descAlignY=68&descSize=18" alt="Telekom Speedport Banner" width="100%">
</p>
<!-- ha-marketplace:exclude-end -->

# Telekom Speedport

<!-- ha-marketplace:exclude-start -->
[![CI](https://github.com/FaserF/ha-speedport/actions/workflows/ci.yml/badge.svg)](https://github.com/FaserF/ha-speedport/actions/workflows/ci.yml)
[![Downloads (Current release)](https://img.shields.io/github/downloads/FaserF/ha-speedport/latest/speedport.zip?label=Downloads%20(Current%20release)&style=flat-square)](https://github.com/FaserF/ha-speedport/releases)
[![GitHub Release](https://img.shields.io/github/v/release/FaserF/ha-speedport?style=flat-square)](https://github.com/FaserF/ha-speedport/releases)
[![License](https://img.shields.io/github/license/FaserF/ha-speedport.svg?style=flat-square)](LICENSE)
[![Home Assistant Marketplace (fka HACS)](https://img.shields.io/badge/HA-Marketplace-blue.svg?style=flat-square)](https://my.home-assistant.io/redirect/marketplace_repository/?repository=FaserF/ha-speedport&category=integration)
[![Add to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=speedport)
[![Documentation](https://img.shields.io/badge/docs-Astro_Starlight-blue.svg?style=flat-square)](https://faserf.github.io/ha-speedport/)
<!-- ha-marketplace:exclude-end -->

Home Assistant integration for Telekom Speedport Modem/Router

## 🧭 Quick Links

| | | | |
| :--- | :--- | :--- | :--- |
| [📖 Docs](https://faserf.github.io/ha-speedport/) | [✨ Features](#-features) | [📦 Installation](#-installation) | [🐛 Issues](https://github.com/FaserF/ha-speedport/issues) |
| [🏠 All HA Projects](https://fabiseitz.de/ha) | [🤝 Contributing](#-contributing) | [❤️ Support](#-support-this-project) | [📄 License](#-license) |
<!-- readme:header-end -->

<!-- readme:docs-start -->
## 📖 Documentation & Guides

> Browse the interactive documentation UI at **[https://faserf.github.io/ha-speedport/](https://faserf.github.io/ha-speedport/)** — featuring full-text search, dark/light mode, configuration guides, and FAQ.

[🛡️ Security](https://faserf.github.io/ha-speedport/security/)
<!-- readme:docs-end -->

<!-- readme:custom-start -->
[![Downloads (Current release)](https://img.shields.io/github/downloads/FaserF/ha-speedport/latest/speedport.zip?label=Downloads%20(Current%20release)&style=flat-square)](https://github.com/FaserF/ha-speedport/releases)
<!-- ha-marketplace:exclude-end -->

A high-performance, modern Home Assistant integration for Telekom Speedport routers. Monitor your internet connection, track connected devices, manage WiFi, and control your router directly from Home Assistant.

> [!IMPORTANT]
> **Testing Disclaimer**: This integration is primarily developed and tested using a **Speedport W 724V**. While it is designed to be theoretically compatible with all Speedport routers using the native web API, I cannot guarantee full functionality for other models. Bug reports for other models can only be addressed with limited support as I lack the hardware for live testing.

---

---

## ❤️ Support This Project

> I maintain this integration in my **free time alongside my regular job** — bug hunting, new features, and testing on real hardware. Test devices cost money, and every donation helps me stay independent and free up more time for open-source work.
>
> Donations are completely voluntary — but the more support I receive, the less I depend on other income sources and the more time I can realistically invest into these GitHub projects. 💪

<div align="center">

[![GitHub Sponsors](https://img.shields.io/badge/Sponsor%20on-GitHub-%23EA4AAA?style=for-the-badge&logo=github-sponsors&logoColor=white)](https://github.com/sponsors/FaserF)&nbsp;&nbsp;

</div>

---

## 🔌 Recommended Hardware & Ecosystem Links

| Device / Service | Integration Use Case | Link |
| :--- | :--- | :--- |
| **OpenWrt-kompatible Wi-Fi 6/7 Router & Gateways** | Native Ubus/RPC, WireGuard, SQM & Präsenz-Erkennung in Home Assistant | [Offizielle Geräte-Seite →](https://fabiseitz.de/go/ha-router) |
| **Home Assistant Green / Yellow Zentrale** | Dedizierter, stromsparender 24/7 Smart-Home-Host | [Offizielle Geräte-Seite →](https://fabiseitz.de/go/ha-hardware) |

---

## 🧭 Quick Links

| | | | |
| :--- | :--- | :--- | :--- |
| [✨ Features](#-features) | [📦 Installation](#-installation) | [⚙️ Configuration](#-configuration) | [🛠️ Options](#-options) |
| [🧱 Entities](#-entities) | [📶 Supported Models](#-supported-models) | [🧑‍💻 Development](#-development) | [📄 License](#-license) |

### Why use this integration?

Most Telekom Speedport routers are closed systems with limited external access. This integration uses the native web interface APIs (JSON-based) to provide real-time monitoring and control without needing any special firmware or hacks. It is designed to be stable, lightweight, and fully compatible with modern Home Assistant standards.

## 📶 Supported Models

| Model | Status | Notes |
| :--- | :--- | :--- |
| **Speedport W 724V** | ✅ **Tested** | Primary development model. |
| **Speedport Smart 4R Typ A** | ✅ **Tested** | Confirmed working by user ([#10](https://github.com/FaserF/ha-speedport/issues/10)). Supports AES-CCM encrypted `getChallenge`, CSRF `httoken`, and automatic HTTP → HTTPS redirect upgrade. |
| **Speedport Smart 4 Typ B** | ✅ **Tested** | Confirmed working by user ([#23](https://github.com/FaserF/ha-speedport/issues/23)). |
| **Speedport Smart 4 Typ A** | ✅ **Tested** | Confirmed working by user ([#186](https://github.com/FaserF/ha-speedport/issues/186)). |
| Speedport Smart 1 / 2 / 3 / 4 | ⚠️ Theoretical | Should work via encrypted API, but untested. |
| Speedport Smart 3 / 4 (other types) | ⚠️ Theoretical | Should work via encrypted/plain API, but untested. |
| Speedport Pro / Pro Plus | ⚠️ Theoretical | Should work via encrypted API, but untested. |
| Speedport Hybrid / Hybrid 2 | ⚠️ Theoretical | Should work via native web API, but untested. |
| Speedport Entry / Entry 2 / Entry 21 | ⚠️ Theoretical | Basic sensors should work, untested. |
| Speedport Neo | ⚠️ Theoretical | Basic sensors should work, untested. |
| Speedport W 723V / W 921V / W 922V | ⚠️ Theoretical | Basic sensors should work, untested. |

## ✨ Features

- **Real-time Monitoring**:
  - Track **Online Status**, **Public IP (IPv4/IPv6)**, and **DSL Sync speeds**.
  - Monitor live **Internet Throughput** (Download/Upload rates).
  - Track the number of **Connected Devices**.
- **WiFi Management**:
  - Toggle **Main WiFi** and **Guest WiFi** via switches.
  - View **SSIDs** for 2.4 GHz, 5 GHz, and Guest networks.
  - Trigger **WPS Pairing** via a button.
  - Generate **Wi-Fi QR Codes** to easily share the main or guest network.
- **Router Control**:
  - **Reboot** the router directly from HA.
  - Trigger an **Internet Reconnect** to get a new IP address.
- **Device Tracking**:
  - Automatically discovers and tracks all devices connected to the router.
  - Provides reliable presence detection for your home network.
- **Native Experience**:
  - **Full Localization**: English and German translations included.
  - **Visit Button**: Direct link to your router's web interface from the device page.
  - **Firmware & Model**: Accurate display of your router's hardware model and current firmware version.

<!-- ha-marketplace:exclude-start -->
## 📦 Installation

### Home Assistant Marketplace (fka HACS) (Recommended)


1. Open Home Assistant Marketplace (fka HACS) in Home Assistant.
2. Click on the three dots in the top right corner and select **Custom repositories**.
3. Add `https://github.com/FaserF/ha-speedport` with category **Integration**.
4. Search for "Speedport".
5. Install and restart Home Assistant.

### Manual Installation

1. Download the latest release from the [Releases page](https://github.com/FaserF/ha-speedport/releases).
2. Extract the `custom_components/speedport` folder into your Home Assistant's `custom_components` directory.
3. Restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## ⚙️ Configuration

1. Navigate to **Settings > Devices & Services** in Home Assistant.
2. Click **Add Integration** and search for **Telekom Speedport**.
3. Enter your router's **IP Address** (usually `192.168.2.1` or `speedport.ip`) and your **Router Password**.

## 🛠️ Options

Click **Configure** on the integration page to adjust the **Update Interval** (default: 60 seconds), enable/disable device tracking, or configure the logout behavior.

## ⚠️ Troubleshooting & Known Limitations

### Telekom Zuhause App — "The device list could not be loaded"

Speedport routers typically enforce a single active session lock. Because Home Assistant periodically polls the router's API to fetch updates, keeping the session open continuously blocks background administration synchronization (like TR-069 / EasySupport) that the Telekom cloud uses to query the router. As a result, the **Telekom Zuhause app** eventually fails to show connected devices and displays:
> *"The device list could not be loaded. Please try again."*

**Solution/Workaround:**

1. Navigate to **Settings > Devices & Services** in Home Assistant.
2. Find the **Telekom Speedport** integration and click **Configure**.
3. Check the option **Log out after each fetch (prevents Telekom Zuhause App lockout)**.

This will log out the integration at the end of each update cycle, releasing the session lock and allowing the Telekom Zuhause app to query the router normally. Note that this adds a small amount of network overhead for the integration, as it must log in on every poll.

## 🧱 Entities

The integration provides the following entities (depending on your router model):

| Platform | Entity | Description |
| :--- | :--- | :--- |
| **Sensor** | Router State | Current state of the router system. |
| **Sensor** | Online Status | Detailed connectivity status. |
| **Sensor** | Public IPv4/v6 | Your external IP addresses. |
| **Sensor** | DSL Up/Down | Synchronized DSL speeds. |
| **Sensor** | Internet Up/Down | Real-time traffic throughput. |
| **Sensor** | Internet Uptime | When the current session started. |
| **Sensor** | DSL PoP | The DSL access point (Point of Presence). |
| **Binary Sensor** | Internet Connection | Overall connectivity status. |
| **Binary Sensor** | DSL Link / WiFi | State of the physical link and radios. |
| **Switch** | WiFi / Guest WiFi | Control your wireless networks. |
| **Button** | Reboot / Reconnect | Remote management controls. |
| **Button** | WPS Pairing | Trigger WPS connection process. |
| **Update** | Firmware Update | Monitor and install router updates. |
| **Image** | Wi-Fi QR Code | Dynamically generated QR codes to join Wi-Fi. |
| **Device Tracker** | [Device Name] | Presence tracking for all network clients. |

## 🧑‍💻 Development

This project uses modern Python development tools:

- `ruff` for linting and formatting
- `mypy` for static typing
- `pytest` for unit testing

### Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements_test.txt
```

## 📄 License

## Credits & Acknowledgements

- **[stevenrudolphcom/telekom-devices](https://github.com/stevenrudolphcom/telekom-devices)** ([@stevenrudolphcom](https://github.com/stevenrudolphcom)): Contributed the Speedport Pro Plus Sagemcom XMO/SHA-512 integration, `Refresh Router Details` button entity, additional diagnostics redactions, and the optional Lovelace Router Flyout Card.

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
<!-- readme:custom-end -->

<!-- readme:install-start -->
<!-- ha-marketplace:exclude-start -->
## 📦 Installation

### Home Assistant Marketplace (fka HACS) (Recommended)

1. Open **Home Assistant Marketplace** (or **HACS**) in Home Assistant.
2. Search for **ha-speedport** (or add `https://github.com/FaserF/ha-speedport` as a custom repository).
3. Download the integration and restart Home Assistant.
4. Add the integration via **Settings → Devices & Services → Add Integration** (`speedport`).

> 💡 **Browse all FaserF Home Assistant integrations & add-ons:** [https://fabiseitz.de/ha](https://fabiseitz.de/ha)

<!-- ha-marketplace:exclude-end -->
<!-- readme:install-end -->

<!-- readme:support-start -->
## ❤️ Support This Project

> I maintain this project in my **free time** — bug hunting, new features, and testing on real hardware. Every donation helps keep open-source projects independent and 100% free.

<div align="center">

[![GitHub Sponsors](https://img.shields.io/badge/Sponsor%20on-GitHub-%23EA4AAA?style=for-the-badge&logo=github-sponsors&logoColor=white)](https://github.com/sponsors/FaserF)&nbsp;&nbsp;
[![PayPal](https://img.shields.io/badge/Donate%20via-PayPal-%2300457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/FaserF)

</div>

More sponsorship options: [https://fabiseitz.de/sponsor.html](https://fabiseitz.de/sponsor.html)
<!-- readme:support-end -->

<!-- readme:footer-start -->
## 🤖 Autonomous Agent Commands

Interact with `faserf-hermes-agent[bot]` in issues and pull requests:

- `@faserf-hermes-agent review` — Request an on-demand automated code review.
- `@faserf-hermes-agent resolve` — Request autonomous investigation and bugfix PR generation.
- `@faserf-hermes-agent help` — Display supported commands and capabilities.

## 🤝 Contributing

Contributions, issues, and feature requests are welcome via the [issues page](https://github.com/FaserF/ha-speedport/issues).

## 📄 License

Distributed under the [MIT License](LICENSE).
<!-- readme:footer-end -->
