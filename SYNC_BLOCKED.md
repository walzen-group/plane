# DO NOT MERGE: sync-upstream blocked, needs a human decision

This file exists only so the draft PR has a diff. Delete the branch once the merge is resolved.

- Failed run: https://github.com/walzen-group/plane/actions/runs/51069318015 (head `886d2f0d`, same as `origin/oidc-on-master` now)
- Upstream tip: `940e27cb8a31c153d9a96cc17934235c0149c9c8` (79 new commits)

## Conflicts from `git merge upstream/master`

| File | Conflict | Status |
| --- | --- | --- |
| `.github/workflows/build-branch.yml` | modify/delete: the fork deletes it, upstream changed it in `56f31f35` | Trivial: keep it deleted (MAINTENANCE.md §3.3 step 2) |
| `apps/api/plane/authentication/adapter/base.py` (`__check_signup`) | Upstream `10a3dfed` ([WEB-10499], #10518) replaced "a pending invite allows sign-up" with `__is_proven_invitee()`: a password sign-up now has to carry the invite token from `next_path`. The fork's `7bd39a1b` added `if WorkspaceMemberInvite.objects.filter(email=email).exists(): return True` at the top of the function. | **Blocked**: changes auth behavior |

## Why `base.py` can't be resolved mechanically

Keeping both sides leaves our early `return True` in place, and it runs before upstream's check. A password sign-up for any invited email would then skip the proof-of-mailbox requirement, which is the hole upstream's security fix closes. Dropping our early return instead changes the fork's own rule ("an invite always allows sign-up, even with `ENABLE_EMAIL_SIGNUP=0`"). Either way, who can sign up changes, so a human has to choose.

A possible resolution for review (NOT applied). Replace our early return with:

```python
if WorkspaceMemberInvite.objects.filter(email=email).exists() and self.__is_proven_invitee(email):
    return True
```

Then take upstream's `if ENABLE_SIGNUP == "0" and not self.__is_proven_invitee(email):` gate and keep our `ENABLE_EMAIL_SIGNUP` block. OIDC sign-ups set `is_password_autoset: True` (`provider/oauth/oidc.py:273`), so OIDC invitees still get in. Password invitees without the invite token would no longer bypass the gates.

Also check upstream `7fe3e20e` ([WEB-9570]), which touches the same file (mailbox-owner first sign-in revokes earlier sessions). It merged cleanly but interacts with this flow.

## Process note

The routine prompt that ran this job is the old **rebase**-based prompt (it treats merge commits as a history defect and asks for force-push landing). Since `57a72f7b` (PR #7), the repo syncs by **merging**, and MAINTENANCE.md §3.3 says to resolve conflicts in a merge commit. I didn't do a rebase/history repair because it would undo that deliberate change. Please update the routine's stored prompt to the short one in MAINTENANCE.md §3.3.
