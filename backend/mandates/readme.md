# Mandates

A mandate is a user's promise to upload an oral exam transcript for a category that requires payments.
A mandate allows access to that category immedaitely but requires the user upload the mandate at a later date.

## States

The API returns the state as `status` (`Mandate.status()`), together with `blocking`, `grants_access` and the `allowed_actions` of the requesting user, so clients never derive it themselves.

| `status`           | Condition                                                 | Account                          |
| ------------------ | --------------------------------------------------------- | -------------------------------- |
| –                  | no row                                                    | ok                               |
| `open`             | `fulfilled_time` null, now < `due_at`                     | ok                               |
| `overdue`          | `fulfilled_time` null, now >= `due_at`                    | **blocked** unless extended      |
| `awaiting_check`   | `fulfilled_time` set, `checked_state` null                | ok                               |
| `rejected`         | `rejected`, now < `grace_until`                           | ok                               |
| `rejected_overdue` | `rejected`, now >= `grace_until`                          | **blocked** unless extended      |
| `accepted`         | `accepted`                                                | ok                               |
| `excused`          | `excused`                                                 | ok                               |

- **Active extension**: nullable column `extended_time`, set to now when a category admin grants the extension. It is active while now < `extended_time` + `MANDATE_EXTENSION_PERIOD` (1 day), returned as `extended_until`. An extended mandate keeps its overdue `status` but has `blocking: false`.
- **Blocked**: If the user is blocked due to any mandate, they lose access. This is enforced on every request (`Mandate.overdue_q`, which matches `Mandate.is_overdue`), so the user cannot access anything.
- **Exam access**: any mandate for the category while now < `due_at`, whatever its state, and permanently once it is accepted or excused (`Mandate.categories_with_access`). Otherwise only a legacy payment gives access. Viewing, search, `hasAccess` in the exam metadata, and the exam's cuts, answers and comments all use this rule (`Exam.current_user_can_view_q`, `Category.current_user_can_view`).
- **Excused** needs no upload, so `fulfilled_time` can be null there.

## Timeline

All deadlines are exclusive timestamps.

1. **Accept**: `due_at` is the next 2 March or 2 October, 00:00 Europe/Zurich (i.e. the end of 1 March / 1 October), at least 1 day and at most about 7 months away.
2. **Until `due_at`**: access to the category's paid exams. This is also the upload deadline.
3. **From `due_at`**: blocked unless `fulfilled_time` is set or the mandate is excused.
4. **Awaiting check**: no deadline for admins. Waiting never blocks the user.
5. **Rejected**: until `grace_until` = `max(due_at, checked_time + 10 d)` (`MANDATE_REJECTION_GRACE_PERIOD`) to resubmit, so never blocked before `due_at`. Uploading again clears the rejection.
6. **Extension**: a category admin unblocks a blocking mandate for 24 hours from `extended_time`, so the user can log in and submit their PDF.
   - Submitted in time: the mandate is Awaiting check and no longer blocks.
   - Not submitted: it blocks again after 24 hours. The admin can grant another extension, which restarts the 24 hours.
   - It only stops this mandate from blocking. Other blocking mandates of the user need their own extension, and access to the category's paid exams does not come back.
7. **Accepted / excused**: final, never blocks. Access is permanent so the user will always be able to access the exams once accepted.

## Transitions

| Transition                                   | Endpoint                             | Who                                                                |
| -------------------------------------------- | ------------------------------------ | ------------------------------------------------------------------ |
| → `open` (one mandate per user and category) | `POST /api/mandates/`                | user for themselves, (category) admin for anyone in that category |
| `open` / rejected → `awaiting_check`         | `POST /api/exam/upload/transcript/`  | owner, by uploading to the category                                |
| `awaiting_check` / rejected → `accepted`     | `POST /api/mandates/{id}/accept/`    | (category) admin                                                   |
| `awaiting_check` → `rejected`                | `POST /api/mandates/{id}/reject/`    | (category) admin                                                   |
| any but `accepted` / `excused` → `excused`   | `POST /api/mandates/{id}/excuse/`    | (category) admin                                                   |
| overdue → extension                          | `POST /api/mandates/{id}/extend/`    | (category) admin                                                   |
| → no mandate (only way to cancel)            | `DELETE /api/mandates/{id}/`         | (category) admin                                                   |

- Each endpoint is only allowed when its action is in `allowed_actions`, otherwise it returns 400.
- An upload sets `fulfilled_time` and `uploaded_transcript` on the uploader's open or rejected mandate in that category and clears a rejection. Mandates in other states stay unchanged.
- `accept/` and `reject/` need an upload (`fulfilled_time`), even if the file was deleted since. Accepting also marks the transcript as checked and public.
- `excuse/` and `extend/` require a `reason`. Excusing works without an upload and leaves `fulfilled_time` null.
- `extend/` only works on an overdue mandate (ignoring extensions); granting it again restarts the 24 hours.
- The exam metadata of a transcript contains the mandate it was uploaded for (`mandate`, category admins only), so the exam page accepts and rejects through these endpoints. `POST /api/payment/markexamchecked/{file}/` only marks the exam checked and handles legacy payments; it does not change mandates.
- Deleting the transcript (`remove/exam/`, (category) admin only) only clears `uploaded_transcript`. The mandate keeps its state, whatever it is.
