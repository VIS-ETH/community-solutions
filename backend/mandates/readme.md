# Mandates

A mandate is a user's promise to upload an oral exam transcript for a category that requires payments.
A mandate allows access to that category immediately but requires the user to upload a transcript at a later date.

## High-level Overview of States

This is an exhaustive overview of the states a user's mandate is in. These states are unique to a student and category.
A mandate's state might differ from category to category.

| `status`            | Condition                                  | Account                      |
| ------------------- | ------------------------------------------ | ---------------------------- |
| –                   | no mandate                                 | ok                           |
| `open`              | no transcript uploaded, not due yet        | ok                           |
| `overdue`           | no transcript uploaded, overdue            | **blocked**                  |
| `awaiting_check`    | transcript uploaded, not checked yet       | ok                           |
| `rejected`          | transcript rejected, in grace period       | ok                           |
| `rejected_overdue`  | transcript rejected, grace period expired  | **blocked**                  |
| `accepted`          | transcript accepted                        | ok                           |
| `excused`           | mandate excused                            | ok                           |

- **Active extension:** Admins are allowed to grant an extension if a student is blocked. In that case, the student gets 24 hours to upload another transcript.
- **Blocked:** If the user is blocked, they are blocked from all of Community Solutions. They must talk to an admin / board member to find a solution. This is the case if any mandate in any category is `overdue` or `rejected_overdue`.
  - A mandate expires on `March 1st, 24:00` or `October 1st, 24:00` depending on when the student made the mandate, whichever is sooner.
    This is true even if the user makes the mandate, e.g., on February 28th.
- **Exam access:** A mandate that is `open`, `awaiting_check`, `accepted`, or `excused` grants access to the transcripts of the category of that mandate. If a mandate is not due yet, access is granted, even if `rejected`.
  - Notably, mandates are category-specific. Unlike legacy payments, a mandate only grants access to a specific category.
  - Further, unlike legacy payments, mandates grant permanent access. Once a transcript is accepted or a mandate is excused, the student has access to the category forever.
- **Extension:** An admin can extend a user's access as often as they like. This is up to the discretion of the board or the admins.
- **Grace Period:** A mandate enters its grace period as soon as an admin rejects a transcript. In that case, the student has ten days or until the due date to upload another transcript before being blocked, whichever is later. However, the grace period never extends past ten days after the due date. Repeated resubmissions cannot extend a mandate indefinitely.
