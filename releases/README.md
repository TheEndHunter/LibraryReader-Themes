# Release histories

Use one `releases/<manifest-id>_Releases.json` per theme, with `schemaVersion: 1`, `id`, and a `releases` array of complete release records (see `schemas/release-history-v1.schema.json`). Append a record for each new stable numeric version; never replace old records. Each record must match the history ID and the exact flat package file, size and SHA-256. Duplicate versions are rejected. Increment `source.json` sequence and update its UTC timestamp when publishing. Only submit artwork you may distribute; NOASSERTION does not grant a license.
