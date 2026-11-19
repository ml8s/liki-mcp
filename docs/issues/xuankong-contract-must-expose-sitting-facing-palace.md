# Xuankong contract must expose sitting and facing palace projection

## Summary

`liki-web` currently derives which Luoshu palace corresponds to the sitting and facing mountain. Although the result is only used to highlight and label a palace in the UI, the mapping is Xuan Kong domain geometry, not generic layout projection.

The backend `xuankong_chart` response should expose this relationship explicitly. The frontend should render backend-provided palace roles instead of deriving them from mountain indices.

## Current frontend behavior

The frontend has this mapping:

```ts
/** 二十四山 → 洛书宫数（坎1 坤2 震3 巽4 乾6 兑7 艮8 离9）。 */
export function mountainGong(mountain: number): number {
  if (mountain < 0 || mountain > 23) return 0
  const gua = Math.floor(((mountain + 1) % 24) / 3)
  return [1, 8, 3, 4, 9, 2, 7, 6][gua]
}
```

It is used as:

```ts
const sitGong = mountainGong(chart.zuo_shan)
const faceGong = mountainGong(chart.xiang_shan)
```

The UI then:

1. highlights the matching palace as sitting or facing;
2. adds the 坐 / 向 label to that palace;
3. includes the relationship in accessibility text.

No auspiciousness, judgment, or interpretation is calculated here. However, the mountain-to-palace mapping is still a Xuan Kong structural rule.

## Required backend contract

`xuankong_chart` must explicitly identify the projected palaces. Either shape is acceptable, but the backend should choose one canonical form:

```jsonc
{
  "zuo_shan": 0,
  "xiang_shan": 12,
  "zuo_gong_num": 1,
  "xiang_gong_num": 4
}
```

Or tag palace objects:

```jsonc
{
  "gong_wei": [
    { "gong_num": 1, "role": "sitting", "...": "..." },
    { "gong_num": 4, "role": "facing", "...": "..." }
  ]
}
```

The response must guarantee:

1. both palace numbers are present;
2. both are valid Luoshu palace numbers from 1 to 9;
3. sitting and facing palaces are not the same;
4. the mapping follows the engine's Xuan Kong mountain-to-palace rule;
5. invalid or unresolved charts omit the fields instead of returning placeholder values.

## Frontend change

After the backend contract lands:

1. remove `mountainGong` from the frontend;
2. read the backend-provided sitting/facing palace directly;
3. preserve current highlighting, labels, and accessibility;
4. if the fields are absent, leave highlighting and labels blank rather than deriving them.

## Acceptance criteria

1. Backend contract includes explicit sitting/facing palace projection.
2. Backend tests cover representative mountains and reject same sitting/facing palaces.
3. Frontend no longer contains the 24-mountain to Luoshu-palace mapping.
4. Visual and accessible sitting/facing labels come only from backend fields.

## Resolution

Closed after review. The backend already returns the canonical 24-mountain
indices. Mapping those indices to the Luoshu grid cell is UI projection: it
selects which existing palace card is highlighted and labeled. It does not
create a new canonical domain field, payload, or persisted fact.

The frontend owns this grid mapping and keeps it inside the owning View. If a
future backend response explicitly provides palace roles, the frontend may
consume them, but it is not required by the chart contract.
