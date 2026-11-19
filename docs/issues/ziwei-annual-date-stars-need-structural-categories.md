# Ziwei annual and date stars need structural categories

## Summary

The base Ziwei chart exposes each star with a structural category:

```jsonc
{ "ming": "紫微", "lei": ["zhu_xing"] }
```

The frontend uses `lei` to choose presentation classes. However, annual and date chart payloads expose only star-name strings. The frontend previously hardcoded main-star, auspicious-star, and malefic-star name lists to infer styling. That is Ziwei domain classification and must move to the backend.

## Required contract

Annual and date star entries should use the same structural contract as the base Ziwei chart, or provide an equivalent category:

```jsonc
{
  "liu_nian": [
    { "ming": "紫微", "lei": ["zhu_xing"] }
  ],
  "liu_ri": [
    { "ming": "擎羊", "lei": ["sha_xing"] }
  ]
}
```

If changing the wire shape is too large, a minimal contract may add a category field alongside the name, but the canonical long-term shape should reuse `ZiweiStar`.

## Frontend behavior after backend implementation

1. Remove hardcoded Ziwei star-name classification lists.
2. Style stars only from backend-provided `lei`.
3. If `lei` is absent, render the star without a structural style rather than inferring one.

## Acceptance criteria

1. Annual and date chart contracts include structural star categories.
2. Contract tests cover main, auspicious, malefic, and minor stars.
3. Contract validation rejects unknown categories.
4. The frontend contains no hardcoded Ziwei star-name classification table.
