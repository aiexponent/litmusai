# Bring Your Own Ruleset (BYO)

LitmusAI ships with a reference ruleset authored by AiExponent's internal panel. If you want to screen with your lawyer's ruleset, you can author your own.

## Ruleset Schema

A ruleset is a JSON file with this structure:

```json
{
  "ruleset_version": "your-org-v1.0",
  "regulation": "Regulation (EU) 2024/1689, as amended by Regulation (EU) 2026/1744",
  "effective_date": "2025-02-02",
  "rules": [...],
  "signature": { ... }  // optional
}
```

### Rule format

```json
{
  "id": "rule_a_your_rule_name",
  "category": "5.1.a",
  "version": "v1",
  "description": "Human-readable description of what this rule checks.",
  "expression": "system.inputs.biometric == true and system.outputs.behaviour_predictions == true",
  "verdict_if_triggered": "amber",
  "citations": ["Art. 5(1)(a)", "Recital 29"],
  "reviewed_by": "Your Law Firm LLP",
  "reviewed_date": "2026-05-01",
  "applies_from": null
}
```

`category` is one of the ten Article 5(1) points: `5.1.a`, `5.1.b`, `5.1.ba`, `5.1.bb`, `5.1.c`, `5.1.d`, `5.1.e`, `5.1.f`, `5.1.g`, `5.1.h`.

`applies_from` is optional. Set it to an ISO date (for example `"2026-12-02"` for points (ba) and (bb)) when the provision the rule encodes applies from a later date than the rest of the regulation. Reports then say "The prohibition applies from 2 December 2026" in the rationale. Leave it out, or `null`, for provisions that already apply.

### Cover all ten points

A ruleset needs at least one rule for each of the ten points. A file that leaves a point out still loads, but every screen with it is INCOMPLETE: the point shows `NOT SCREENED`, never `CLEAR`, and the run exits `4` under `--fail-on red` and `--fail-on amber` unless the threshold is met. The JSON report lists such points in `summary.not_screened`.

```text
Screening status: INCOMPLETE. This is not a pass.
  Not screened: 5.1.b, 5.1.ba, 5.1.bb, 5.1.c, 5.1.d, 5.1.e, 5.1.f, 5.1.g, 5.1.h. The ruleset has no rules for them.
  Use a ruleset that covers all ten points, then screen again.
```

LitmusAI checks that a ruleset has at least one rule for each Article 5 point. It does not check whether the rules are good. A rule that can never give red or amber still counts. So with a custom ruleset, "complete" means that every point has a rule, and no more than that. Test your ruleset on a system you know is prohibited.

`litmus verify-ruleset` does not check coverage. It prints `Schema valid` for a ruleset with one rule, and `litmus use-ruleset` saves it. The first notice comes when you screen with it.

### Expression language

Rules use a constrained expression language (not Python). Supported:

- **Field access:** `system.inputs.biometric`, `system.outputs.individual_scores`, `system.generative_media.safeguards.documented`
- **Comparisons:** `==`, `!=`
- **Boolean:** `and`, `or`, `not`
- **Set membership:** `"value" in system.mitigations`
- **Functions:** `contains()`, `starts_with()`, `has_jurisdiction()`, `targets_population()`
- **Parentheses:** `(a or b) and c`

LitmusAI parses and tries every expression when it loads a ruleset, and refuses the file if one rule cannot be evaluated. This happens wherever a ruleset is read: `verify-ruleset`, `use-ruleset`, `ruleset-info`, `diff-ruleset`, `--ruleset`, and a saved selection. The command stops with exit code `2` and names the rule:

```text
Error in ruleset broken.json: the ruleset is not valid. Fix: correct the problems listed below, then run litmus verify-ruleset.
  rule rule_f_workplace_emotion: Unexpected token '==' at position 201
```

Up to 1.2.1 a rule that could not be evaluated was skipped without a message, and its point could come back clear.

It checks that:

- every field exists in the declaration, also after an `and` or `or`;
- `in` is used on a list, and `contains()` and `starts_with()` on text;
- the first argument of `has_jurisdiction()` and `targets_population()` is `system`;
- a whole block such as `system.inputs` is not used as a value.

`contains()` and `starts_with()` are false when a text field is empty.

### Answers under `influence` and `scope` are text

The facts under `inputs`, `outputs`, `deployment_context` and `generative_media` are booleans: compare them with `true` or `false`. The answers under `influence` and `scope` are text: `"yes"`, `"no"`, `"not_sure"` or `"not_answered"`. `scope.role` is `"provider_only"`, `"deployer"` or `"both"`. Compare them with text:

```text
system.influence.subliminal_techniques == "yes"
system.scope.remote_identification != "no"
```

A rule that compares one of these answers with `true` or `false` is refused when the ruleset loads, with exit code `2`:

```text
Error in ruleset your-ruleset.json: the ruleset is not valid. Fix: correct the problems listed below, then run litmus verify-ruleset.
  rule rule_a_influences_behaviour: 'system.influence.subliminal_techniques' holds a text answer, so it never equals true. Compare it with text, such as "yes" or "no"
```

Up to 1.2.1 such a ruleset loaded. A rule with `== true` never fired, and a rule with `!= true` or `!= false` always did. If your ruleset has one, change the comparison to `"yes"` or `"no"`, and expect verdicts to change once the rule works as written.

### Repeated keys

A ruleset file that repeats a JSON key is refused with exit code `2`. Earlier versions kept the last of the two, so a second `expression` in a rule could switch the rule off:

```text
Error reading repeated.json: the key 'expression' is repeated in the entry with id 'rule_a_influences_behaviour'. Fix: keep one of them, then run again.
```

### Declaration fields for points (ba) and (bb)

The `generative_media` block of `system.yaml` carries the facts those rules test. Every field is a boolean. A `system.yaml` written before 1.1.0 has no such block. It still loads, and LitmusAI reads the missing fields as `false`, but from 1.3.0 the screen is INCOMPLETE and exits `4` until the block is in the file. The [migration notes](release-notes-v1.3.0.md#migration) have the lines to add.

| Field | Meaning |
| --- | --- |
| `realistic_media_generation` | Generates or manipulates realistic images, video, audio or similar material (a face, voice or body in a credible real-life manner). |
| `identifiable_persons` | Outputs can depict identifiable natural persons. |
| `intimate_depictions_possible` | Intimate parts or sexually explicit activity are a reasonably foreseeable and reproducible outcome without significant technical modification. |
| `intimate_depictions_intended` | Producing such depictions of identifiable persons is the intended purpose, or the deployer's purpose. |
| `minors_depictions_possible` | Outputs can depict children in material within Directive 2011/93/EU, Article 2(c) and (e). |
| `manipulation_within_1b_only` | Only edits that neither increase exposure nor alter the nature of depicted activity (Art. 5(1b)). |
| `safeguards.consent_demonstrable` | Explicit consent of each depicted person is collected before generation and can be demonstrated. |
| `safeguards.intimate_output_prevention` | Measures that reliably prevent intimate outputs of identifiable persons. |
| `safeguards.csam_prevention` | Measures that reliably prevent child sexual abuse material. |
| `safeguards.misuse_correction` | Observed or reported misuse is detected and corrected. |
| `safeguards.documented` | The measures are written down, reviewed and testable. |

Two fields added for Article 5(1)(c) in the same release: `inputs.social_behaviour_data` (conduct outside the service that is scored) and `outputs.detrimental_treatment_unrelated_context` (the score is used against the person in an unrelated context).

### Signature block (optional)

Add this block only if the named signer reviewed this exact file and agreed to be named. Adding it declares that review to everyone who reads a report. LitmusAI does not check it.

```json
{
  "signer_name": "Smith & Co LLP",
  "signer_bar_number": "BAR-EU-12345",
  "signer_firm": "Smith & Co LLP",
  "signer_email": "partners@smithco.example",
  "signed_date": "2026-05-01",
  "signature_algorithm": "sha256",
  "signature_value": "hex-encoded-hash"
}
```

The algorithm field is a label: `sha256`, `pgp-detached` or `x509-pkcs7`. LitmusAI does not check the signature.

## Worked example: `acme-corp-signed-v1.0.json`

An example ruleset with a placeholder signature block is in the repository at
[`tests/fixtures/rulesets/acme-corp-signed-v1.0.json`](../tests/fixtures/rulesets/acme-corp-signed-v1.0.json).
It is not part of the installed package. Use it as a starting point for the
format. It has one rule, for point (a), so a screen with it is incomplete
until you add rules for the other nine points.

It demonstrates every concept from the schema sections above:

- A complete `ruleset_version`, `regulation`, `effective_date` header
- One concrete rule for `5.1.a` with the canonical `id` / `version` /
  `description` / `expression` / `verdict_if_triggered` / `citations` /
  `reviewed_by` / `reviewed_date` fields
- A complete `signature` block signed by a hypothetical "Smith & Co LLP"
  with `signer_bar_number`, `signer_firm`, and `signer_email` populated
- The `sha256` signature algorithm

The signature in the fixture is a placeholder hex string for testing
purposes only. The algorithm field is a label. LitmusAI does not check
the signature.

To try it, from the root of a checkout:

```bash
litmus verify-ruleset tests/fixtures/rulesets/acme-corp-signed-v1.0.json
litmus use-ruleset tests/fixtures/rulesets/acme-corp-signed-v1.0.json
litmus ruleset-info
litmus screen examples/example-clear.yaml
litmus use-ruleset --reset
```

`use-ruleset` prints what it saved:

```text
Active ruleset set: acme-corp-v1.0
  Review declared, identity unverified. Declared signer: Smith & Co LLP, 2026-05-01
  Rules: 1
  Config saved to: <config folder>/litmusai/active-ruleset.json
```

The screen then names the ruleset and where it came from, and reports the nine points without rules. It exits `4`:

```text
Ruleset: acme-corp-v1.0 (review declared, identity unverified; declared signer: Smith & Co LLP, 2026-05-01)
Ruleset source: saved selection, <path>/tests/fixtures/rulesets/acme-corp-signed-v1.0.json

Screening status: INCOMPLETE. This is not a pass.
  Not screened: 5.1.b, 5.1.ba, 5.1.bb, 5.1.c, 5.1.d, 5.1.e, 5.1.f, 5.1.g, 5.1.h. The ruleset has no rules for them.
  Use a ruleset that covers all ten points, then screen again.
  To go back to the bundled ruleset: litmus use-ruleset --reset
```

`<path>` stands for the folder of your checkout. The last command removes the saved selection:

```text
Saved ruleset removed. The bundled ruleset is active: ruleset-2024-1689-v1.2.
```

## Using Your Ruleset

```bash
# Check the structure and every rule expression
litmus verify-ruleset your-ruleset.json

# Use it for one run
litmus screen system.yaml --ruleset your-ruleset.json

# Or save it, so that every command uses it
litmus use-ruleset your-ruleset.json

# See which ruleset is in use and where it came from
litmus ruleset-info
litmus --version

# Go back to the bundled ruleset
litmus use-ruleset --reset
```

Every command picks the ruleset in the same order:

1. the `--ruleset` path, if you pass one;
2. the ruleset saved with `litmus use-ruleset`;
3. the bundled ruleset.

`screen`, `portfolio`, `ruleset-info` and `--version` all follow it, and `screen` and `portfolio` print which ruleset they used and its source. Up to 1.2.1 only `--version` read the saved selection, so a selection saved with an earlier version takes effect when you upgrade.

`use-ruleset` saves the path of the file, not a copy. If the saved file is later missing or no longer valid, every command that needs a ruleset stops with exit code `2` and names `litmus use-ruleset --reset`. `use-ruleset` itself refuses a file that is not valid and saves nothing.

`litmus diff-ruleset <old> <new>` compares two rulesets. It exits `0` when they are the same, `1` when they differ and `2` on an error, such as a file that is missing or not a valid ruleset.

A ruleset file larger than 10 MB is refused with exit code `2`.

## Provenance in Reports

When the ruleset has a signature block, every report shows:

```
your-org-v1.0 (review declared, identity unverified; declared signer: Smith & Co LLP, 2026-05-01)
```

"Review declared" means the ruleset file contains a signature block naming a signer and a date. LitmusAI checks that the block is well formed. It does not check the signature, who the signer is, whether they are qualified, or whether they reviewed the rules. Confirm those with the signer before you rely on the ruleset.

When the ruleset has no signature block:

```
your-org-v1.0 (UNREVIEWED: custom ruleset, no signature block)
```

When using the default reference ruleset:

```
ruleset-2024-1689-v1.2 (UNREVIEWED: internal panel authored, no external legal review)
```

---

*Not legal advice. Not a notified body.*
