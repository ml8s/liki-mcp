# LiuYao chart lines need explicit polarity

## Summary

The web frontend previously inferred yin/yang from `yao_value`:

```text
6 -> old yin
7 -> young yang
8 -> young yin
9 -> old yang
```

This is LiuYao domain logic and must not live in the frontend. `liuyao_chart` already returns `yao_value`, moving state, six relatives, and analysis, but it does not expose an explicit line polarity field.

## Required contract

Add explicit polarity to every projected line in both arrays:

```jsonc
{
  "lines": [
    {
      "position": 1,
      "yao_value": 7,
      "yin_yang": "yang"
    }
  ],
  "bian_lines": [
    {
      "position": 1,
      "yao_value": 8,
      "yin_yang": "yin"
    }
  ]
}
```

The canonical enum may use either stable English codes or the existing Chinese domain labels, but it must be explicit and documented:

```ts
type LinePolarity = 'yang' | 'yin'
```

## Frontend behavior after backend implementation

1. Remove all `value === 6/7/8/9` polarity inference.
2. Render `yin_yang` directly.
3. If `yin_yang` is absent, render an empty or unavailable line state.
4. Do not add a frontend compatibility inference layer.

## Acceptance criteria

1. `LiuyaoLine` and changed-line contracts include explicit polarity.
2. Backend tests cover all four yao values and transformed moving lines.
3. Contract validation rejects missing or unknown polarity.
4. The frontend renders only backend-provided polarity.
