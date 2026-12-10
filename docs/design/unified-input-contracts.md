# Unified Counsel input contracts

The public contracts share the following primitives. Domain-specific unions are
allowed, but duplicate aliases are not.

## Canonical subject

```jsonc
{
  "standard_time": "1990-06-15T10:30:00+08:00",
  "longitude": 121.47,
  "gender": "female"
}
```

`standard_time` is a backend-resolved output from the MingliGo-aligned `subject_candidates` method; callers
must not construct it from wall time.

## Civil date/time

```jsonc
{
  "date": "2026-10-01",
  "time": "10:00",
  "timezone": "Asia/Shanghai"
}
```

`date` is always required. `time` is required for hour-level and event contexts.
`timezone` is an IANA name. The backend resolves the fixed standard-time offset.

## Flow window

```jsonc
{
  "scope": "liu_nian",
  "start": { "date": "2026-01-01", "timezone": "Asia/Shanghai" },
  "count": 10,
  "longitude": 116.4
}
```

`scope` selects `liu_nian`, `liu_yue`, `liu_ri`, or `liu_shi`. Query longitude
is required for `liu_ri` and `liu_shi`; `start.time` is required for `liu_shi`.
For `liu_nian`, `start.date` selects the requested civil year index; the two
technique sides retain their own annual boundaries in the returned facts.

## Event context

```jsonc
{
  "start": {
    "date": "2026-10-01",
    "time": "10:00",
    "timezone": "Asia/Shanghai"
  },
  "longitude": 116.4
}
```

`start.time` is required: QiMen and LiuYao events are instant-level facts.

## Natal flow output

`natal_liupan` returns one paired period per index:

```jsonc
{
  "scope": "liu_ri",
  "count": 7,
  "resolved_standard_time": "...",
  "periods": [
    {
      "index": 0,
      "bazi": {},
      "ziwei": {}
    }
  ]
}
```

## LiuYao event

`liuyao_qigua` returns:

```jsonc
{
  "event": {
    "qi_gua_ji_lu": {},
    "qi_gua_qing_jing": {}
  },
  "event_digest": "..."
}
```

`liuyao_ask` consumes the same immutable `event`; it does not accept a digest as
a substitute.
