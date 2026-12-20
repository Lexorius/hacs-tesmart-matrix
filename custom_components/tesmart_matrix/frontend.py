"""Mitgelieferte Lovelace-Karte ausliefern und als Ressource eintragen."""
from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

CARD_FILE = "tesmart-matrix-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILE}"


async def async_register_card(hass: HomeAssistant) -> None:
    """Karte unter CARD_URL bereitstellen und in den Lovelace-Ressourcen anlegen/aktualisieren."""
    path = Path(__file__).parent / "www" / CARD_FILE
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(path), cache_headers=False)]
    )
    version = (await async_get_integration(hass, DOMAIN)).version
    url = f"{CARD_URL}?v={version}"

    lovelace = hass.data.get(LOVELACE_DATA)
    if lovelace is None or lovelace.resource_mode != "storage":
        _LOGGER.info("Lovelace not in storage mode – add resource %s manually (type: module)", url)
        return
    resources = lovelace.resources
    try:
        if not resources.loaded:
            await resources.async_load()
            resources.loaded = True
        for item in resources.async_items():
            if str(item.get("url", "")).split("?", 1)[0] != CARD_URL:
                continue
            if item["url"] != url:
                await resources.async_update_item(item["id"], {"url": url})
                _LOGGER.debug("Lovelace resource updated: %s", url)
            return
        await resources.async_create_item({"res_type": "module", "url": url})
        _LOGGER.info("Lovelace resource added: %s", url)
    except Exception as err:  # noqa: BLE001 — Karte ist Komfort, darf das Setup nicht stoppen
        _LOGGER.warning("Could not register Lovelace resource %s: %s", url, err)
