# The built file: format 2.0.0

For somebody who writes a program that reads `settlement_calendar.json`, in any language.
[schema/built.schema.json](../schema/built.schema.json) is the exact description, and
[ADR 0006](decisions/0006-built-format.md) gives the reasons. [Query semantics](query_semantics.md) says what the data
answers.

## An example

One invented calendar, for one year that is listed and one that is predicted. The real file has the same fields, in
alphabetical order, with an indent of two spaces.

```json
{
  "meta": {
    "version": "0.0.0",
    "format_version": "2.0.0",
    "schema_version": "1.1.0",
    "updated": "2050-01-02",
    "description": "An invented registry.",
    "project": "https://example.org",
    "license": "Apache-2.0"
  },
  "calendars": [
    {
      "calendar_id": "ZZ-INVENTED",
      "name": "Invented system",
      "fpml_business_center": null,
      "kind": "payment_system",
      "authority": {"name": "Invented Authority", "mic": null, "lei": null},
      "currencies": ["QAA"],
      "country_code": "ZZ",
      "timezone": "Etc/UTC",
      "generation_range": ["2050-01-01", "2051-12-31"],
      "sources": {
        "sf1848172": {
          "source_title": "Invented holiday list",
          "source_url": "https://example.org/list",
          "checked_on": "2050-01-02"
        },
        "s31949188": {
          "source_title": "Invented law",
          "source_url": "https://example.org/law",
          "checked_on": "2050-01-02"
        }
      },
      "reasons": {
        "rc60666ba": "Invented Day falls on 1 June every year. The list for this year has not been read."
      },
      "weekend": [
        {"effective_from": "2050-01-01", "weekend_days": [5, 6], "source": "s31949188"}
      ],
      "rules": [],
      "closures": [
        {
          "date": "2050-06-01",
          "name": "Invented Day",
          "status": "closed",
          "predicted": false,
          "evidence": "published",
          "source": "sf1848172"
        },
        {
          "date": "2051-06-01",
          "name": "Invented Day",
          "status": "closed",
          "predicted": true,
          "evidence": "predicted",
          "source": "s31949188",
          "reason": "rc60666ba",
          "predicted_as_of": "2050-01-02",
          "prediction_confidence": "high",
          "recheck_date": "2050-12-01"
        }
      ],
      "ad_hoc_closures": [],
      "special_openings": [],
      "early_closes": [],
      "operating_hours": [],
      "cutoffs": [],
      "fetcher_status": "none",
      "verification": {
        "class": "single_source",
        "basis": "curated",
        "last_checked": "2050-01-02",
        "reference_note": "Invented note.",
        "coverage": {
          "from": "2050-01-01",
          "to": "2051-12-31",
          "sources": [
            {
              "from": "2050-01-01",
              "to": "2050-12-31",
              "source": "invented list",
              "evidence": "published",
              "documents": [
                {
                  "source_title": "Invented holiday list",
                  "source_url": "https://example.org/list",
                  "checked_on": "2050-01-02",
                  "covers_to": "2050-12-31"
                }
              ],
              "unconfirmed": [],
              "contradicted_by": [],
              "recheck_date": null
            },
            {
              "from": "2051-01-01",
              "to": "2051-12-31",
              "source": "invented law",
              "evidence": "predicted",
              "documents": [
                {
                  "source_title": "Invented law",
                  "source_url": "https://example.org/law",
                  "checked_on": "2050-01-02",
                  "covers_to": "2051-12-31"
                }
              ],
              "unconfirmed": [],
              "contradicted_by": [],
              "recheck_date": "2050-12-01"
            }
          ]
        },
        "hours": []
      },
      "note": "Invented."
    }
  ]
}
```

## Before you read the data

Read `meta.format_version` first. When its major number is not 2, stop with an error. Do not try to read the rest.

`meta.version` is the release of the registry. `meta.schema_version` is the version of the schema of its source files.
Neither tells a reader how to read this file.

## The two tables

Each calendar has its own `sources` and `reasons`. Never look for a key in the tables of another calendar.

An entry of one of these eight lists names its citation by a key: `weekend`, `rules`, `closures`, `ad_hoc_closures`,
`special_openings`, `early_closes`, `operating_hours` and `cutoffs`.

| Field of the entry | Always there | What it stands for |
| --- | --- | --- |
| `source` | yes | the three fields of `sources[source]`: `source_title`, `source_url` and `checked_on` |
| `reason` | only when `evidence` is `predicted` | `predicted_reason`, whose text is `reasons[reason]` |

To get the full form of an entry:

1. Remove `source`, and add the three fields of its row.
2. If there is a `reason`, remove it, and add `predicted_reason` with the text of its row.
3. Keep every other field as it is.

The full form of a calendar has these entries and no tables. The full form of the file has no `format_version`. A
program that only needs dates never has to do this.

- A key that is not in its table is an error in the file. Stop, and do not go on without a source.
- `verification` has no keys. Its `documents` and `hours` have their citation in full, and the `source` of a span in
  `verification.coverage.sources` is a label, not a key. [The verification contract](VERIFICATION_CONTRACT.md) says what
  its `class` means.
- Treat a key as a name without a meaning. It comes from the content of its row, so it changes when the row does.

## What the next versions may change

| Change | Number |
| --- | --- |
| A new field or a new table that a reader can ignore and still answer every question right, or a new value of `kind` | minor: 2.1.0 |
| A clearer description, with the same data | patch: 2.0.1 |
| A field that is removed, renamed or given another meaning, a new value of `status`, `evidence`, `scope`, `class` or `basis`, another way to expand the file, or **any addition that can change the answer for a day** | major: 3.0.0 |

A second list of closed days would be an addition that changes answers: a reader that ignored it would answer "open" on
them (D41, in [ADR 0007](decisions/0007-answers-and-python-wrapper.md)).

So a reader ignores a field that it does not know, and does not check the file against a schema of another version:
`schema/built.schema.json` describes exactly one.
