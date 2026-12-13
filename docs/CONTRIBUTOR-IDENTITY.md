# PPK Contributor Identity Contract

PPK uses stable contributor identifiers for attribution across knowledge records,
research artifacts, reviews, and future public profiles.

## Identity format

A contributor identifier has this form:

    ppk:contributor/{stable-local-identifier}

The machine-readable contract is
`schemas/contributor.schema.json` (JSON Schema Draft 2020-12).

A contributor object contains:
- `id`: stable PPK contributor identifier.
- `display_name`: attribution name shown to readers.
- `kind`: person, organization, AI system, or unknown.
- `identifiers`: optional external identifiers such as ORCID, with an optional
  resolvable URL.
- `affiliations`: optional declared affiliations.
- `profile_url`: optional public profile URL.
- `created_at`: optional identity-record creation timestamp.
- `attribution_note`: optional context about attribution.
- `visibility`: public or unlisted.

## Use in knowledge records

The existing knowledge-record author object accepts an `identifier` string.
When a contributor identity exists, use its `ppk:contributor/...` identifier
there. Keep the display name and contributor kind in the author object so
exported records remain understandable without a live profile lookup.

Example:

    {
      "name": "Example Contributor",
      "kind": "person",
      "identifier": "ppk:contributor/example-person",
      "role": "author"
    }

## Trust and privacy boundaries

This schema is an attribution contract, not an account, login, identity-proofing,
or authorization system. A PPK identifier does not prove that a person controls
an external identifier or that an affiliation is genuine. Authentication,
verified claims, profile APIs, consent workflows, and role-based permissions
remain future work.

Do not put email addresses, phone numbers, private addresses, credentials, or
other private contact information in contributor records. Unknown or disputed
identity claims must remain explicitly unverified rather than being presented
as facts.

Contributor identity records must not be used to infer sensitive personal
attributes. External identifiers should be included only when their publication
is appropriate and permitted.
