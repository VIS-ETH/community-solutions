from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import models
from django.db.models import CheckConstraint, F, Q, UniqueConstraint
from django.utils import timezone
from django_prometheus.models import ExportModelOperationsMixin

MANDATE_REJECTION_GRACE_PERIOD = timedelta(days=10)
MANDATE_EXTENSION_PERIOD = timedelta(days=1)
TZ_ZURICH = ZoneInfo("Europe/Zurich")


class MandateStatus(models.TextChoices):
    OPEN = "open"
    OVERDUE = "overdue"
    AWAITING_CHECK = "awaiting_check"
    REJECTED = "rejected"
    REJECTED_OVERDUE = "rejected_overdue"
    ACCEPTED = "accepted"
    EXCUSED = "excused"


class Mandate(ExportModelOperationsMixin("mandate"), models.Model):
    class CheckedState(models.TextChoices):
        ACCEPTED = "accepted"
        REJECTED = "rejected"
        EXCUSED = "excused"

    user = models.ForeignKey("auth.User", on_delete=models.CASCADE)
    category = models.ForeignKey("categories.Category", on_delete=models.CASCADE)

    created_time = models.DateTimeField(default=timezone.now)
    edited_time = models.DateTimeField(default=timezone.now)
    # exclusive: access and upload until then
    due_at = models.DateTimeField()
    fulfilled_time = models.DateTimeField(null=True, blank=True)
    checked_time = models.DateTimeField(null=True, blank=True)
    extended_time = models.DateTimeField(null=True, blank=True)
    checked_state = models.TextField(
        null=True,
        max_length=16,
        choices=CheckedState.choices,
    )
    excuse_reason = models.TextField(blank=True, default="")
    extension_reason = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")

    uploaded_transcript = models.ForeignKey(
        "answers.Exam", null=True, on_delete=models.SET_NULL
    )

    class Meta:
        constraints = [
            # Technically, we could prevent overlaps over [created_time, due_time] by (user, category).
            # However, this requires the BTreeGist, doable in VIS environments, not positive if we want
            # to require this + VSETH environments
            CheckConstraint(
                name="mandate_created_before_edited",
                condition=Q(created_time__lte=F("edited_time")),
            ),
            CheckConstraint(
                name="mandate_created_before_due",
                condition=Q(created_time__lte=F("due_at")),
            ),
            CheckConstraint(
                name="mandate_created_before_fulfilled",
                condition=(
                    Q(fulfilled_time__isnull=True)
                    | Q(created_time__lte=F("fulfilled_time"))
                ),
            ),
            CheckConstraint(
                name="mandate_fulfilled_before_checked",
                condition=Q(checked_time__isnull=True)
                # excusing needs no upload
                | Q(checked_state="excused", fulfilled_time__isnull=True)
                | (
                    Q(fulfilled_time__isnull=False)
                    & Q(fulfilled_time__lte=F("checked_time"))
                ),
            ),
            CheckConstraint(
                name="mandate_check_state_only_if_checked",
                condition=Q(checked_time__isnull=True, checked_state__isnull=True)
                | Q(checked_time__isnull=False, checked_state__isnull=False),
            ),
            CheckConstraint(
                name="mandate_excuse_reason_if_excused",
                condition=Q(excuse_reason__regex=r"\S")
                | Q(checked_state__isnull=True)
                | ~Q(checked_state="excused"),
            ),
            CheckConstraint(
                name="mandate_extension_reason_if_extended",
                condition=Q(extension_reason__regex=r"\S")
                | Q(extended_time__isnull=True),
            ),
            CheckConstraint(
                name="mandate_rejection_reason_if_rejected",
                condition=Q(rejection_reason__regex=r"\S")
                | Q(checked_state__isnull=True)
                | ~Q(checked_state="rejected"),
            ),
            UniqueConstraint(
                name="unique_category_mandate",
                fields=("user", "category"),
            ),
        ]

    def grace_until(self):
        if self.checked_state != Mandate.CheckedState.REJECTED or not self.checked_time:
            return None
        # never extend grace beyond 10d past due date
        return min(
            max(self.checked_time + MANDATE_REJECTION_GRACE_PERIOD, self.due_at),
            self.due_at + MANDATE_REJECTION_GRACE_PERIOD,
        )

    def extended_until(self):
        if not self.extended_time:
            return None
        return self.extended_time + MANDATE_EXTENSION_PERIOD

    def status(self):
        now = timezone.now()
        match self.checked_state:
            case Mandate.CheckedState.ACCEPTED:
                return MandateStatus.ACCEPTED
            case Mandate.CheckedState.EXCUSED:
                return MandateStatus.EXCUSED
            case Mandate.CheckedState.REJECTED:
                grace_until = self.grace_until()
                assert grace_until
                if now < grace_until:
                    return MandateStatus.REJECTED
                return MandateStatus.REJECTED_OVERDUE
        if self.fulfilled_time:
            return MandateStatus.AWAITING_CHECK
        return MandateStatus.OPEN if now < self.due_at else MandateStatus.OVERDUE

    def is_overdue(self):
        # ignoring extensions, see overdue_q
        return self.status() in (
            MandateStatus.OVERDUE,
            MandateStatus.REJECTED_OVERDUE,
        )

    def is_blocking(self):
        extended_until = self.extended_until()
        return self.is_overdue() and not (
            extended_until and timezone.now() < extended_until
        )

    def grants_access(self):
        return (
            self.status()
            in (
                MandateStatus.AWAITING_CHECK,
                MandateStatus.ACCEPTED,
                MandateStatus.EXCUSED,
            )
            or timezone.now() < self.due_at
        )

    def submit_transcript(self, exam):
        now = timezone.now()
        self.fulfilled_time = now
        self.edited_time = now
        self.uploaded_transcript = exam
        # resubmission clears a rejection
        self.checked_state = None
        self.checked_time = None
        self.save()

    @staticmethod
    def categories_with_access(user):
        # until due_at, while awaiting check, permanently once accepted or excused
        return Mandate.objects.filter(
            Q(user=user)
            & (
                Q(due_at__gt=timezone.now())
                | Q(fulfilled_time__isnull=False, checked_state__isnull=True)
                | Q(
                    checked_state__in=[
                        Mandate.CheckedState.ACCEPTED,
                        Mandate.CheckedState.EXCUSED,
                    ]
                )
            )
        ).values("category")

    @staticmethod
    def manages_transcript(exam):
        return Mandate.objects.filter(
            user_id=exam.oral_transcript_uploader_id, category_id=exam.category_id
        ).exists()

    @staticmethod
    def next_due_at():
        # end of the next March 1st or October 1st, at least a day away
        now = timezone.now()
        return min(
            due
            for due in (
                datetime(year, month, 2, tzinfo=TZ_ZURICH)
                for year in [now.year, now.year + 1]
                for month in [3, 10]
            )
            if due - timedelta(days=1) > now
        )

    @staticmethod
    def overdue_q():
        # unchecked mandates are fine. That means our moderators are slow, users should not be punished for that.
        now = timezone.now()
        return Q(due_at__lte=now) & (
            # not fulfilled nor excused
            Q(fulfilled_time__isnull=True, checked_state__isnull=True)
            | (
                Q(checked_state=Mandate.CheckedState.REJECTED)
                & (
                    Q(checked_time__lte=now - MANDATE_REJECTION_GRACE_PERIOD)
                    | Q(due_at__lte=now - MANDATE_REJECTION_GRACE_PERIOD)
                )
            )
        )

    @staticmethod
    def active_extension_q():
        return Q(extended_time__gt=timezone.now() - MANDATE_EXTENSION_PERIOD)

    @staticmethod
    def user_has_any_nongrace_overdue_mandates(username: str):
        return (
            Mandate.objects.filter(Q(user__username=username) & Mandate.overdue_q())
            .exclude(Mandate.active_extension_q())
            .exists()
        )
