"""Pure Tactical Weather Modifiers (LAW-6, ZERO I/O allowed)."""
from __future__ import annotations

from enum import Enum

from app.core.types import Element


class WeatherType(str, Enum):
    CLEAR = "clear"
    RAIN = "rain"
    GALE = "gale"


def weather_element_pct(weather: WeatherType, element: Element) -> int:
    """Return bounded [50, 150] elemental potency multiplier for weather (LAW-6)."""
    if weather == WeatherType.RAIN:
        if element == Element.FIRE:
            return 85
        if element == Element.WATER:
            return 115
    return 100


def weather_bow_hit_delta(weather: WeatherType) -> int:
    """Return bounded [-20, 0] parabolic/direct ranged accuracy delta under wind/rain."""
    if weather == WeatherType.GALE:
        return -15
    if weather == WeatherType.RAIN:
        return -5
    return 0
