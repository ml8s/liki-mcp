# Bazhai contract should accept birth year and gender

## Summary

The frontend currently constructs a Bazhai subject from birth year and gender by inventing a fixed mid-year timestamp:

```ts
standard_time: `${year}-06-01T12:00:00+08:00`
```

This embeds a calendar-boundary rule in the frontend. Bazhai subject determination should be owned by the backend/MCP contract.

## Required contract

`bazhai_chart` should accept the user-facing facts directly:

```jsonc
{
  "birth_year": 1990,
  "gender": "female"
}
```

The backend resolves the required calendar subject internally and returns the complete Bazhai chart.

## Frontend behavior after backend implementation

1. Remove `bazhaiSubjectFromBirthYear`.
2. Remove frontend mid-year StandardTime construction.
3. Send only `birth_year` and `gender`.
4. If the backend cannot resolve the subject, render an explicit unavailable state.

## Acceptance criteria

1. `bazhai_chart` accepts birth year and gender directly.
2. Backend tests cover years before and after the Bazhai calendar boundary.
3. The frontend no longer constructs a Bazhai subject timestamp.
4. No frontend compatibility helper is retained.
