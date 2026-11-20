# Liki MCP brand assets

This directory is the repository-local runtime brand package for **Liki MCP**.
It follows the shared Liki ecosystem fish geometry and uses the semantic color
**石绿 / Shilv (`#22A374`)** so that the product mark remains part of the brand
family while staying distinct from:

- Liki: Qinglian purple (`#5541F6`)
- MingliGo: Jilan blue (`#006BCF`)

AgentGo owns the full five-color fish school as its intelligence identity; Liki
MCP uses one monochrome fish from the same system.

The ecosystem token source remains external; this package does not define a
competing palette.

## Canonical assets

| Asset | Purpose |
| --- | --- |
| [`mark.svg`](./mark.svg) | Canonical transparent vector mark |
| [`png/`](./png/) | Standard PNG package |
| [`webp/`](./webp/) | Standard lossless WebP package |
| [`SHA256SUMS`](./SHA256SUMS) | Integrity manifest for generated assets |

The runtime README copies `mark.svg` to `assets/logo.svg`. Product code must
not embed an independently recolored variant.

## Standard sizes

Raster assets are generated only at the ecosystem-standard sizes:

```text
16, 24, 32, 48, 64, 128, 180, 256, 512, 1024, 2048 px
```

To regenerate them from the canonical vector, export every size from
`mark.svg`, write lossless WebP files from the corresponding PNG, then update
`SHA256SUMS`.
