# Backend must own StandardTime resolution

## Summary

The frontend currently converts user-provided wall time, dates, timezones, and year boundaries into `standard_time`. This includes historical timezone behavior, DST ambiguity, nonexistent local times, calendar boundary handling, and engine input normalization. These are calendar/domain rules and must not be implemented in `liki-web`.

## Current frontend logic to remove

The frontend derives values such as:

```ts
standard_time: wallTimeToStandardTime(date, time, timezone)
standard_time: standardTimeFromInstant(instant, timezone)
standard_time: standardTimeForDate(date, timezone)
standard_time: yearToStandardTime(year)
```

It also detects ambiguous or nonexistent wall times through Temporal.

## Required backend contract

Add an explicit resolver, or accept unresolved civil input directly in each chart tool. The preferred canonical contract is:

```jsonc
POST /api/time/resolve-standard-time
{
  "wall_time": { "date": "1958-05-12", "time": "06:00", "timezone": "Asia/Shanghai" }
}
```

Resolved response:

```jsonc
{
  "status": "resolved",
  "standard_time": "1958-05-12T06:00:00+08:00"
}
```

Ambiguous or nonexistent response:

```jsonc
{
  "status": "ambiguous",
  "candidates": [
    { "standard_time": "..." },
    { "standard_time": "..." }
  ]
}
```

For chart tools that currently require `standard_time`, an alternative contract is to accept:

```jsonc
{
  "wall_time": { "date": "...", "time": "...", "timezone": "..." }
}
```

and resolve internally before calculation.

## Frontend behavior after backend implementation

1. Delete browser-side StandardTime construction.
2. Keep only a canonical `StandardTime` value received from backend, or send unresolved civil input to backend.
3. Timezone selectors remain UI input.
4. Display formatting remains View projection.
5. The frontend must not infer a historical/ambiguous result.

## Acceptance criteria

1. Backend owns all wall-time-to-StandardTime resolution.
2. Backend tests cover historical offsets, DST gaps, DST overlaps, and product calendar boundaries.
3. Ambiguous or nonexistent times return structured candidate/error responses.
4. Frontend StandardTime construction helpers are removed.
5. No frontend compatibility resolver is retained.
