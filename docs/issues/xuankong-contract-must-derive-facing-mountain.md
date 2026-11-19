# Xuankong contract must derive facing mountain from sitting mountain

## Summary

`liki-web` currently constructs the Xuankong request with a frontend domain rule:

```ts
xiang_shan: (zuo_shan + 12) % 24
```

The facing mountain is derived from the sitting mountain. This is Xuan Kong domain logic and must be owned by the backend/MCP contract.

## Current frontend code

```ts
export function xuankongChartFor(
  standardTime: string,
  zuoShan: number,
): Promise<XuankongChart> {
  return engineXuankongChart({
    standard_time: standardTime,
    zuo_shan: zuoShan,
    xiang_shan: (zuoShan + 12) % 24,
  })
}
```

## Required contract

`xuankong_chart` should accept only the user-facing facts:

```jsonc
{
  "standard_time": "2026-01-01T12:00:00+08:00",
  "zuo_shan": 0
}
```

The backend resolves `xiang_shan` internally and returns the complete canonical chart, including:

```jsonc
{
  "zuo_shan": 0,
  "zuo_shan_name": "坎",
  "xiang_shan": 12,
  "xiang_shan_name": "离"
}
```

## Frontend behavior after implementation

1. Remove the frontend `(zuo_shan + 12) % 24` calculation.
2. Send only `standard_time` and `zuo_shan`.
3. Render `xiang_shan` and `xiang_shan_name` from the backend response.
4. If the backend cannot resolve the facing mountain, render an explicit unavailable state.

## Acceptance criteria

1. `xuankong_chart` accepts only `standard_time` and `zuo_shan`.
2. Backend tests cover all 24 sitting mountains.
3. Backend validates that the derived facing mountain follows the Xuan Kong rule.
4. The frontend no longer contains facing-mountain derivation.
5. No compatibility helper remains in `liki-web`.
