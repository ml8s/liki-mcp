# Backend owns the complete metaphysical chart contract

## Summary

`liki-web` must stop deriving metaphysical facts in the frontend. The backend / MCP contract must return complete, canonical chart data so the web client can render a one-to-one projection of backend domain facts.

If a frontend view currently needs to infer, complete, reinterpret, or enrich chart data before rendering, that is a backend contract defect, not frontend presentation logic.

## Principle

1. The backend owns all metaphysical computation and chart derivation.
2. The frontend only:
   - collects explicit user input;
   - sends canonical requests;
   - receives canonical models;
   - localizes stable codes;
   - manages UI state;
   - renders the returned data.
3. Frontend code must not derive a missing chart fact to make the UI work.
4. If required data is absent, the backend contract must be extended.
5. Historical calendar ambiguity, calendar boundary rules, and StandardTime resolution belong to the backend.
6. Frontend presentation transforms may rearrange backend data for layout, but must not create new domain facts.

## Current concrete defect

`liki-web` contains a frontend helper deriving LiuYao hexagram facts from raw casting values.

Input:

```ts
interface LiuyaoCasting {
  yaos: Array<6 | 7 | 8 | 9>
  dong_yao: Array<1 | 2 | 3 | 4 | 5 | 6>
  mode: 'coins' | 'yaos'
  order: 'bottom_up'
}
```

The frontend derives:

```ts
interface YiGuaReading {
  yaos: number[]
  dong: boolean[]
  benGua: string
  bianGua: string | null
}
```

This is metaphysical derivation. The frontend should not know or implement:

- the six-yao yin/yang mapping;
- moving-line transformation;
- lower/upper trigram derivation;
- resulting hexagram naming.

## Required backend contract

For a saved LiuYao case or LiuYao chart, the API/MCP response must expose the complete casting facts directly:

```jsonc
{
  "casting": {
    "yaos": [7, 8, 8, 9, 7, 8],
    "dong_yao": [4],
    "ben_gua": "天风姤",
    "bian_gua": "天泽履"
  }
}
```

Rules:

- `ben_gua` must be provided by the backend.
- `bian_gua` must be provided by the backend when moving lines exist.
- `bian_gua` must be `null` or omitted only when there are no moving lines.
- The frontend must not derive these values from raw numeric lines.
- Existing responses may keep raw lines, but raw lines alone are no longer sufficient as a render contract.

## General contract requirement

The same ownership rule applies to every chart family:

- BaZi;
- ZiWei;
- LiuYao;
- QiMen;
- Bazhai;
- Xuankong;
- Huangli;
- Naming;
- Date selection.

For each domain chart, the backend response must contain all stable domain facts required by the UI. The frontend may convert stable enum codes into localized labels, but it must not infer new metaphysical facts.

Examples of frontend-forbidden logic:

- deriving useful gods;
- deriving ten gods;
- deriving shen sha;
- deriving palace relationships;
- deriving compatibility conclusions;
- interpreting auspiciousness;
- calculating calendar suitability;
- resolving historical timezone ambiguity;
- filling in missing chart fields.

## Acceptance criteria

1. LiuYao API/MCP responses expose `ben_gua` and `bian_gua` directly.
2. `liki-web` removes its frontend LiuYao hexagram derivation helper.
3. LiuYao UI renders only backend-provided hexagram names.
4. If data is missing or unresolved, the frontend renders an explicit unavailable / retry state.
5. A contract test prevents responses that contain raw casting lines without canonical hexagram names.
6. Documentation states that backend owns all metaphysical derivation.

## Notes

No backward-compatible frontend inference layer should be added. The correct fix is to extend the backend contract and remove frontend derivation.
