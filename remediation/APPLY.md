# Applying the SAANJH remediation patch

This is for the person applying the fixes to GitHub. Everything was implemented and verified in advance: the patch reproduces the verified `remediation` tree exactly (same git tree hash).

## What you received
| File | What it is |
|---|---|
| `0001-SAANJH-remediation-fix-every-issue-from-the-evaluati.patch` | One squashed commit with every fix, regenerated results and tests (about 35 MB; it includes regenerated data and figures) |
| `remediation-backup.bundle` | The same work as full git history (alternative to the patch) |
| `VERIFY_REPORT_final.txt` | The verification run on a fresh clone with **this exact patch** applied; its `tree` line is the hash to compare against |

## Option A: apply the patch (recommended)
Run these from a clean clone of `atharveeee-netizen/saanjh` at `main` (`d098fb2`):

```bash
git checkout -b remediation d098fb2
```

```bash
git am --keep-cr 0001-SAANJH-remediation-fix-every-issue-from-the-evaluati.patch
```

```bash
git push -u origin remediation
```

Then open a pull request from `remediation` into `main`.

- **`--keep-cr` is required.** Some files in the repo use Windows (CRLF) line endings, and without the flag `git am` corrupts them and stops. You will see "whitespace errors" warnings; they are expected, so don't pass `--whitespace=fix`.
- If `main` has moved past `d098fb2`, apply onto `d098fb2` as above, then merge `main` into the branch and resolve the conflicts. Don't rebase the patch by hand.

## Option B: use the bundle (keeps the full commit history)
```bash
git fetch remediation-backup.bundle remediation:remediation
```

```bash
git push -u origin remediation
```

## Check that it applied correctly
After applying, print the tree hash of the result:

```bash
git rev-parse HEAD^{tree}
```

It must equal the `tree` value in `VERIFY_REPORT_final.txt` (delivered with the patch). If it does, the files are byte-for-byte what was verified.

To re-run the full verification yourself, you need Python 3.11+, Node 22, PlatformIO, and optionally Docker:

```bash
pip install -r requirements.txt platformio
```

```bash
bash remediation/verify.sh .
```

## New settings the team must know about
| Setting | Where | Why |
|---|---|---|
| `SAANJH_LORA_KEY_HEX` (64 hex chars) | Firmware node builds (`pio run -e node101`) | Node images refuse to build without a per-deployment key. `bench1` and `native` use the public dev key |
| `SAANJH_LORA_KEY` | Live gateway | Same key; live mode refuses the dev key unless `--insecure-dev` |
| `SAANJH_API_TOKEN="token:Operator Name,..."` | Backend API | All write routes need a bearer token; the operator identity comes from the token |
| `SAANJH_API_INSECURE_DEV=1` | Backend API, local demo only | Allows writes without a token when no tokens are configured |
| `python scripts/sync_ui_data.py` | Before `npm run build` | `ui/public/data` is generated, not committed; the build stops with a message if it's missing |
| `SAANJH_PYTHON` | UI e2e | Python used by Playwright to start the API for the API-mode tests |

**CI.** `.github/workflows/ci.yml` is updated: it builds the nodes with a throwaway key, checks that keyless builds fail, builds `bench1`, runs the doc-link check and installs the API dependencies for the e2e. Check that the first CI run on the PR is green.

## What the patch does not do (open items for the team)
See `remediation/REMEDIATION_PLAN.md` §E and `docs/SUBMISSION_CHECKLIST.md`:
- Bench build of the control path (radio link, relay, INA226, battery). The one-board demo (`BENCH_ONE_BOARD.md`) can be recorded now with just the RAK4631.
- A DISCOM letter or meeting note, and AMISP head-end latency for an essential-band push.
- A SERC order for meter-based load limiting.
- A native-speaker review of the Hindi/Marathi text.
- A USSD short code through an aggregator.
- A protection-coordination study for the battery inverter.
