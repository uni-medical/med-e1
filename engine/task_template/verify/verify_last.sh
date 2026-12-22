#!/bin/sh
# Run by root when the session has ended (the task's README says with what). Write the result into $AE_VERIFY_LAST.
# result.json holds "environment_reward": 1 when the session did the task, 0 when it did not: by this task's own
# rule. It is the one key the engine reads (a step's reward is the share of its tasks that have 1); everything else
# in the directory is for this run's report_verification.sh.
set -eu
mkdir -p "$AE_VERIFY_LAST"
printf '{"environment_reward": 0, "note": "verify_last.sh is the scaffold: write the check"}\n' > "$AE_VERIFY_LAST/result.json"
