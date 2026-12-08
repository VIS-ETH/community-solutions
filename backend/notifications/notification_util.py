from django.contrib.auth.models import User
from django.utils import timezone

from answers.models import Answer
from documents.models import Comment as DocumentComment
from documents.models import Document
from mandates.models import TZ_ZURICH, Mandate
from myauth.models import get_my_user
from notifications.models import Notification, NotificationSetting, NotificationType


def is_notification_enabled(receiver, notification_type):
    return not NotificationSetting.objects.filter(
        user=receiver, type=notification_type.value, enabled=False
    ).exists()


def send_notification(sender, receiver, type_, title, message, answer):
    if sender == receiver:
        return
    if not is_notification_enabled(receiver, type_):
        return
    # In the case a user has a comment on their own answer, this prevents them from getting
    # 2 notifications if they have both notification options on.
    # "new comment to answer" will be shown instead of "new comment to comment"
    # the only time we want to prevent this is when the receiver is the answer author AND
    # the receiver has both settings turned on
    if (
        answer.author == receiver
        and type_ == NotificationType.NEW_COMMENT_TO_COMMENT
        and is_notification_enabled(receiver, NotificationType.NEW_COMMENT_TO_ANSWER)
    ):
        return
    notification = Notification(
        sender=sender,
        receiver=receiver,
        type=type_.value,
        title=title,
        text=message,
        answer=answer,
    )
    notification.save()


def send_doc_notification(sender, receiver, type_, title, message, document):
    if sender == receiver:
        return
    if not is_notification_enabled(receiver, type_):
        return
    notification = Notification(
        sender=sender,
        receiver=receiver,
        type=type_.value,
        title=title,
        text=message,
        document=document,
        answer=None,
    )
    notification.save()


def send_feedback_notification(sender, receiver, type_, title, message, feedback):
    if sender == receiver:
        return
    if not is_notification_enabled(receiver, type_):
        return
    notification = Notification(
        sender=sender,
        receiver=receiver,
        type=type_.value,
        title=title,
        text=message,
        feedback=feedback,
        answer=None,
    )
    notification.save()


def _format_time(time):
    return f"{timezone.localtime(time, TZ_ZURICH):%d.%m.%Y %H:%M}"


def _send_mandate_notification(sender, mandate: Mandate, title, message):
    if sender == mandate.user:
        return
    if not is_notification_enabled(mandate.user, NotificationType.MANDATE_UPDATE):
        return
    Notification.objects.create(
        sender=sender,
        receiver=mandate.user,
        type=NotificationType.MANDATE_UPDATE.value,
        title=title,
        text=message,
    )


def mandate_accepted(sender, mandate: Mandate):
    _send_mandate_notification(
        sender,
        mandate,
        "Mandate accepted",
        f"Your transcript for {mandate.category.displayname} was accepted. "
        "Your mandate is fulfilled.",
    )


def mandate_rejected(sender, mandate: Mandate):
    if mandate.is_blocking():
        # the user is blocked and won't see this, send it anyway
        consequence = "Your account is now blocked. Contact an admin to resolve this."
    else:
        # an active extension may outlast the capped grace period
        deadline = max(
            d for d in (mandate.grace_until(), mandate.extended_until()) if d
        )
        consequence = (
            f"Upload a new one before {_format_time(deadline)} to avoid being blocked."
        )
    _send_mandate_notification(
        sender,
        mandate,
        "Mandate rejected",
        f"Your transcript for {mandate.category.displayname} was rejected. "
        f"{consequence}\n\nReason: {mandate.rejection_reason}",
    )


def mandate_excused(sender, mandate: Mandate):
    _send_mandate_notification(
        sender,
        mandate,
        "Mandate excused",
        f"Your mandate for {mandate.category.displayname} was excused. "
        f"You no longer need to upload a transcript.\n\nReason: {mandate.excuse_reason}",
    )


def mandate_extended(sender, mandate: Mandate):
    _send_mandate_notification(
        sender,
        mandate,
        "Mandate extended",
        f"Your mandate for {mandate.category.displayname} was extended until "
        f"{_format_time(mandate.extended_until())}. "
        "Upload your transcript "
        f"before then.\n\nReason: {mandate.extension_reason}",
    )


def new_comment_to_answer(answer, new_comment):
    if answer.kind != Answer.AnswerKind.PERSONAL:
        return
    send_notification(
        new_comment.author,
        answer.author,
        NotificationType.NEW_COMMENT_TO_ANSWER,
        "New comment",
        f"A new comment to your answer was added.\n\n{new_comment.text}",
        answer,
    )


def _new_comment_to_comment(old_comment, new_comment):
    send_notification(
        new_comment.author,
        old_comment.author,
        NotificationType.NEW_COMMENT_TO_COMMENT,
        "New comment",
        f"A new comment was added to an answer you commented on.\n\n{new_comment.text}",
        old_comment.answer,
    )


def new_comment_to_comment(answer, new_comment):
    done = set()
    for comment in answer.comments.all():
        if comment != new_comment and comment.author not in done:
            done.add(comment.author)
            _new_comment_to_comment(comment, new_comment)


def _new_answer_to_answer(old_answer, new_answer):
    if old_answer.kind != Answer.AnswerKind.PERSONAL:
        return
    send_notification(
        new_answer.author,
        old_answer.author,
        NotificationType.NEW_ANSWER_TO_ANSWER,
        "New answer",
        "A new answer was posted to a question you answered.",
        new_answer,
    )


def new_answer_to_answer(new_answer):
    for other_answer in Answer.objects.filter(
        answer_section=new_answer.answer_section, kind=Answer.AnswerKind.PERSONAL
    ):
        if other_answer != new_answer:
            _new_answer_to_answer(other_answer, new_answer)


def new_comment_to_document(document: Document, new_comment: DocumentComment):
    send_doc_notification(
        new_comment.author,
        document.author,
        NotificationType.NEW_COMMENT_TO_DOCUMENT,
        "New comment",
        f"A new comment was added to your document.\n\n{new_comment.text}",
        document=document,
    )


def new_feedback_reply(admin_user, feedback):
    send_feedback_notification(
        admin_user,
        feedback.author,
        NotificationType.NEW_COMMENT_TO_FEEDBACK,
        "Reply to your feedback",
        f"An admin has replied to your feedback.\n\n{feedback.reply}",
        feedback=feedback,
    )


def new_document_transfer_request(document: Document):
    sender_displayname = get_my_user(document.author).displayname()
    target_user = document.pending_transfer_user
    if not target_user:
        raise ValueError("Received document with pending_transfer_user=None.")

    send_doc_notification(
        sender=document.author,
        receiver=target_user,
        type_=NotificationType.DOCUMENT_TRANSFER,
        title="New document transfer request",
        message=f"{sender_displayname} wants to transfer a document to you.",
        document=document,
    )


# Invariant: Document has already been transferred
def accepted_document_transfer_request(document: Document, old_owner: User):
    target_user_displayname = get_my_user(document.author).displayname()

    send_doc_notification(
        sender=document.author,
        receiver=old_owner,
        type_=NotificationType.DOCUMENT_TRANSFER,
        title="Document transfer request accepted",
        message=f"{target_user_displayname} has accepted your document transfer.",
        document=document,
    )


def rejected_document_transfer_request(document: Document, target: User):
    target_user_displayname = get_my_user(target).displayname()

    send_doc_notification(
        sender=target,
        receiver=document.author,
        type_=NotificationType.DOCUMENT_TRANSFER,
        title="Document transfer request rejected",
        message=f"{target_user_displayname} has rejected your document transfer.",
        document=document,
    )
