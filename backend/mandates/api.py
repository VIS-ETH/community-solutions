from datetime import datetime
from typing import Literal

from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Form, Query, Router, Schema

from categories.models import Category
from mandates.models import Mandate, MandateStatus
from myauth import auth_check
from notifications import notification_util
from users.api import UserSchema
from util import response
from util.schemas import ErrorSchema

router = Router(tags=["Mandates"])

MandateAction = Literal["accept", "reject", "excuse", "extend", "delete"]


class MandateSchema(Schema):
    id: str

    user: UserSchema

    category: str
    category_display_name: str

    created_at: datetime
    last_edited_at: datetime
    due_at: datetime
    fulfilled_at: datetime | None
    checked_at: datetime | None
    checked_state: Literal["accepted", "rejected", "excused"] | None

    status: MandateStatus
    blocking: bool
    grants_access: bool
    grace_until: datetime | None
    extended_until: datetime | None
    excuse_reason: str
    extension_reason: str
    rejection_reason: str

    uploaded_transcript: str | None
    uploaded_transcript_display_name: str | None

    allowed_actions: list[MandateAction]


class CreateMandateSchema(Schema):
    category: str
    username: str | None = None


class ReasonSchema(Schema):
    reason: str


class Filters(Schema):
    username: str | None = None
    checked_state: Literal["accepted", "rejected", "excused"] | None = None


def allowed_actions(request, mandate: Mandate) -> list[MandateAction]:
    if not auth_check.has_admin_rights_for_category(request, mandate.category):
        return []
    status = mandate.status()
    actions: list[MandateAction] = []
    if status in (
        MandateStatus.AWAITING_CHECK,
        MandateStatus.REJECTED,
        MandateStatus.REJECTED_OVERDUE,
    ):
        actions.append("accept")
    if status == MandateStatus.AWAITING_CHECK:
        actions.append("reject")
    if status not in (MandateStatus.ACCEPTED, MandateStatus.EXCUSED):
        actions.append("excuse")
    if mandate.is_overdue():
        actions.append("extend")
    actions.append("delete")
    return actions


def mandate_to_schema_resp(request, mandate: Mandate) -> MandateSchema:
    return MandateSchema(
        id=str(mandate.pk),
        user=mandate.user,
        category=mandate.category.slug,
        category_display_name=mandate.category.displayname,
        created_at=mandate.created_time,
        last_edited_at=mandate.edited_time,
        due_at=mandate.due_at,
        fulfilled_at=mandate.fulfilled_time,
        checked_at=mandate.checked_time,
        checked_state=mandate.checked_state or None,
        status=mandate.status(),
        blocking=mandate.is_blocking(),
        grants_access=mandate.grants_access(),
        grace_until=mandate.grace_until(),
        extended_until=mandate.extended_until(),
        excuse_reason=mandate.excuse_reason,
        extension_reason=mandate.extension_reason,
        rejection_reason=mandate.rejection_reason,
        uploaded_transcript=mandate.uploaded_transcript.filename
        if mandate.uploaded_transcript
        else None,
        uploaded_transcript_display_name=mandate.uploaded_transcript.displayname
        if mandate.uploaded_transcript
        else None,
        allowed_actions=allowed_actions(request, mandate),
    )


@router.post(
    "/",
    response={
        200: MandateSchema,
        400: ErrorSchema,
        # Unauthenticated
        401: ErrorSchema,
        # Unauthorised
        403: ErrorSchema,
    },
    operation_id="createMandate",
)
@auth_check.require_login
def create_mandate(request, data: Form[CreateMandateSchema]):
    category = get_object_or_404(Category, slug=data.category)
    if data.username not in (
        None,
        request.user.username,
    ) and not auth_check.has_admin_rights_for_category(request, category):
        return response.not_allowed()
    user = (
        request.user
        if data.username is None
        else get_object_or_404(User, username=data.username)
    )
    if not category.has_payments:
        return response.not_possible(
            "Cannot create mandate for a category without payments"
        )

    if Mandate.objects.filter(user=user, category=category).exists():
        return response.not_possible("User already has a mandate for this category")

    created_mandate = Mandate.objects.create(
        user=user,
        category=category,
        due_at=Mandate.next_due_at(),
    )
    mandate = Mandate.objects.select_related("user", "category").get(
        pk=created_mandate.pk
    )
    return mandate_to_schema_resp(request, mandate)


@router.get(
    "/",
    response={
        200: list[MandateSchema],
        # Unauthenticated
        401: ErrorSchema,
        # Unauthorised
        403: ErrorSchema,
    },
    operation_id="listMandates",
)
@auth_check.require_login
def list_mandates(request, filters: Query[Filters]):
    # category admins only see mandates of their own categories
    only_admin_categories = (
        not auth_check.has_admin_rights(request)
        and request.user.username != filters.username
    )
    if only_admin_categories and not auth_check.has_admin_rights_for_any_category(
        request
    ):
        return response.not_allowed()
    db_filters = {"user__username": filters.username} if filters.username else {}
    db_filters |= (
        {"checked_state": Mandate.CheckedState(filters.checked_state)}
        if filters.checked_state
        else {}
    )
    mandates = Mandate.objects.select_related(
        "category", "user", "uploaded_transcript"
    ).filter(**db_filters)
    if only_admin_categories:
        mandates = mandates.filter(category__in=request.user.category_admin_set.all())
    return [mandate_to_schema_resp(request, mandate) for mandate in mandates]


def _locked_mandate(mandate_id: str) -> Mandate:
    return get_object_or_404(
        Mandate.objects.select_for_update(of=("self",)).select_related(
            "user", "category", "uploaded_transcript"
        ),
        pk=mandate_id,
    )


def _set_checked(mandate: Mandate, state: Mandate.CheckedState):
    now = timezone.now()
    mandate.checked_state = state
    mandate.checked_time = now
    mandate.edited_time = now


@router.delete(
    "/{mandate_id}/",
    response={
        204: None,
        # Unauthenticated
        401: ErrorSchema,
        # Unauthorised
        403: ErrorSchema,
        404: ErrorSchema,
    },
    operation_id="deleteMandate",
)
@auth_check.require_login
def delete_mandate(request, mandate_id: str):
    with transaction.atomic():
        mandate = _locked_mandate(mandate_id)
        if not auth_check.has_admin_rights_for_category(request, mandate.category):
            return response.not_allowed()
        mandate.delete()
    return 204, None


@router.post(
    "/{mandate_id}/accept/",
    response={
        200: MandateSchema,
        400: ErrorSchema,
        # Unauthenticated
        401: ErrorSchema,
        # Unauthorised
        403: ErrorSchema,
        404: ErrorSchema,
    },
    operation_id="acceptMandate",
)
@auth_check.require_login
def accept_mandate(request, mandate_id: str):
    with transaction.atomic():
        mandate = _locked_mandate(mandate_id)
        if not auth_check.has_admin_rights_for_category(request, mandate.category):
            return response.not_allowed()
        if "accept" not in allowed_actions(request, mandate):
            return response.not_possible("Mandate has no transcript to accept")

        _set_checked(mandate, Mandate.CheckedState.ACCEPTED)
        mandate.save()
        if exam := mandate.uploaded_transcript:
            exam.oral_transcript_checked = True
            exam.public = True
            exam.save()
        notification_util.mandate_accepted(request.user, mandate)
    return mandate_to_schema_resp(request, mandate)


@router.post(
    "/{mandate_id}/reject/",
    response={
        200: MandateSchema,
        400: ErrorSchema,
        # Unauthenticated
        401: ErrorSchema,
        # Unauthorised
        403: ErrorSchema,
        404: ErrorSchema,
    },
    operation_id="rejectMandate",
)
@auth_check.require_login
def reject_mandate(request, mandate_id: str, data: Form[ReasonSchema]):
    with transaction.atomic():
        mandate = _locked_mandate(mandate_id)
        if not auth_check.has_admin_rights_for_category(request, mandate.category):
            return response.not_allowed()
        if "reject" not in allowed_actions(request, mandate):
            return response.not_possible("Mandate is not awaiting a check")
        reason = data.reason.strip()
        if not reason:
            return response.not_possible("Rejecting requires a reason")

        mandate.rejection_reason = reason
        _set_checked(mandate, Mandate.CheckedState.REJECTED)
        mandate.save()
        notification_util.mandate_rejected(request.user, mandate)
    return mandate_to_schema_resp(request, mandate)


@router.post(
    "/{mandate_id}/excuse/",
    response={
        200: MandateSchema,
        400: ErrorSchema,
        # Unauthenticated
        401: ErrorSchema,
        # Unauthorised
        403: ErrorSchema,
        404: ErrorSchema,
    },
    operation_id="excuseMandate",
)
@auth_check.require_login
def excuse_mandate(request, mandate_id: str, data: Form[ReasonSchema]):
    with transaction.atomic():
        mandate = _locked_mandate(mandate_id)
        if not auth_check.has_admin_rights_for_category(request, mandate.category):
            return response.not_allowed()
        if "excuse" not in allowed_actions(request, mandate):
            return response.not_possible(f"Mandate is already {mandate.checked_state}")
        reason = data.reason.strip()
        if not reason:
            return response.not_possible("Excusing requires a reason")

        mandate.excuse_reason = reason
        _set_checked(mandate, Mandate.CheckedState.EXCUSED)
        mandate.save()
        notification_util.mandate_excused(request.user, mandate)
    return mandate_to_schema_resp(request, mandate)


@router.post(
    "/{mandate_id}/extend/",
    response={
        200: MandateSchema,
        400: ErrorSchema,
        # Unauthenticated
        401: ErrorSchema,
        # Unauthorised
        403: ErrorSchema,
        404: ErrorSchema,
    },
    operation_id="extendMandate",
)
@auth_check.require_login
def extend_mandate(request, mandate_id: str, data: Form[ReasonSchema]):
    with transaction.atomic():
        mandate = _locked_mandate(mandate_id)
        if not auth_check.has_admin_rights_for_category(request, mandate.category):
            return response.not_allowed()
        # granting again restarts the period
        if "extend" not in allowed_actions(request, mandate):
            return response.not_possible("Mandate is not overdue")
        reason = data.reason.strip()
        if not reason:
            return response.not_possible("Extending requires a reason")

        now = timezone.now()
        mandate.extension_reason = reason
        mandate.extended_time = now
        mandate.edited_time = now
        mandate.save()
        notification_util.mandate_extended(request.user, mandate)
    return mandate_to_schema_resp(request, mandate)
