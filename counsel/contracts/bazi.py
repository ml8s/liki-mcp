"""Shared closed Bazi symbol aliases for typed product contracts.

The complete ``bazi_chart`` canonical View is owned by the MingliGo contract
snapshot and projected through :mod:`counsel.contracts.upstream`.
"""

from typing import Literal

Gan = Literal["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
Zhi = Literal["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
Wuxing = Literal["木", "火", "土", "金", "水"]

__all__ = ["Gan", "Wuxing", "Zhi"]
