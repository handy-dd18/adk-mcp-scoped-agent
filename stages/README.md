# Verification stages

Go in order; do not start a stage until the previous one passes. Record results in `RESULTS.md`.

| Stage | Folder | Where it runs | Status in this repo |
|---|---|---|---|
| 1 | `stage1_local` | laptop | tests included |
| 2 | `stage2_gcp` | Google Cloud | Terraform and scripts included |
| 3 | `stage3_attacks` | local + GCP | local tests included, GCP checklist |
| 4 | `stage4_real_service` | one real service, test users | templates |

Run what exists locally: `pytest`.
