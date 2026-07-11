# Legacy pre-Q1 archive

This directory contains historical generated evidence from the custom
accumulator/ZKP and simulated-threshold architecture.

The contents are preserved for provenance and baseline analysis only. They must
not be cited as measurements of the upgraded native AnonCreds/FROST path and
must not be combined with new Q1 results.

## Layout

```text
evaluation-results/  historical JSON/PDF/CSV evaluation outputs
reports/             standalone generated evaluation reports
uat/                 historical UAT results and not-run instructions
```

Legacy source scripts remain in `Eval/` and `test/` temporarily because they are
useful for labelled baselines and because replacements do not yet exist. Move
them here only after the Q1 runners are implemented and all references are
updated.

No secret, signer share, production credential, or personal data may be stored
in this archive.
