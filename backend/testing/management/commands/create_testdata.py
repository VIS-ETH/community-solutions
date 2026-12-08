import os
from datetime import timedelta
from itertools import cycle
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from answers import pdf_utils
from answers.models import Answer, AnswerSection, Comment, Exam, ExamType
from categories.models import Category, MetaCategory
from documents.models import Document, DocumentFile, DocumentType
from feedback.models import Feedback
from filestore.models import Attachment
from images.models import Image
from mandates.models import Mandate
from myauth.models import MyUser
from notifications.models import Notification, NotificationType
from payments.models import Payment
from util import s3_util

# Pool of words to choose category names from. Prefixes are chosen infrequently to
# prefix a guaranteed combination of Adjective + Noun.
category_prefixes = [
    "Introduction to",
    "Advanced",
    "Mathematical Foundations of",
    "Numerical Methods for",
    "Principles of",
]

category_adjectives = ["Formal", "Distributed", "Parallel", "Rigorous", "Applied"]

category_nouns = [
    "Analysis",
    "Computing",
    "Cryptography",
    "Computer Vision",
    "Databases",
    "Data Modeling",
    "Data Structures",
    "Machine Learning",
    "Machine Perception",
    "Methods",
    "Operating Systems",
    "Systems Theory",
    "Statistics",
    "Wireless Networks",
]

users = [
    ("Zoe", "Fletcher", "fletchz"),
    ("Ernst", "Meyer", "meyee"),
    ("Jonas", "Schneider", "schneij"),
    ("Julia", "Keller", "kellerju"),
    ("Sophie", "Baumann", "baumanso"),
    ("Hans", "Brunner", "brunh"),
    ("Carla", "Morin", "morica"),
    ("Paul", "Moser", "mosep"),
    ("Josef", "Widmer", "widmjo"),
    ("Werner", "Steiner", "steinewe"),
]


class Command(BaseCommand):
    help = "Creates some testdata"

    def add_arguments(self, parser):
        parser.add_argument(
            "--skip-if-exists",
            action="store_true",
            help="Skip creating testdata if all users already exist.",
        )

    def flush_db(self):
        self.stdout.write("Drop old tables")
        call_command("flush", "--no-input")

    def create_users(self):
        self.stdout.write("Create users")
        for first_name, last_name, username in users:
            MyUser(first_name=first_name, last_name=last_name, username=username).save()

    def create_images(self):
        self.stdout.write("Create images")
        test_image = Path(settings.COMSOL_ASSETS_FOLDER) / "static" / "test_image.svg"
        test_image = test_image.read_text()

        counter = 0
        for user in MyUser.objects.all():
            for _i in range(user.id % 10 + 5):
                filename = s3_util.generate_filename(
                    16, settings.COMSOL_IMAGE_DIR, ".svg"
                )
                s3_util.save_file_to_s3(
                    settings.COMSOL_IMAGE_DIR,
                    filename,
                    f"{settings.COMSOL_ASSETS_FOLDER}/static/test_image.svg",
                )
                test_image_n = test_image.replace("%counter", str(counter))
                counter += 1

                s3_util.save_to_s3(
                    settings.COMSOL_IMAGE_DIR,
                    filename,
                    test_image_n.encode(),
                    "image/svg+xml",
                )
                Image(filename=filename, owner=user).save()

    def create_meta_categories(self):
        self.stdout.write("Create meta categories")
        metas = [MetaCategory(displayname="Bachelor " + str(i + 1)) for i in range(6)]
        for meta in metas:
            meta.save()
            for i in range(5):
                MetaCategory(
                    displayname=f"Subcategory {i + 1} of {meta.displayname}",
                    parent=meta,
                ).save()

    def create_categories(self):
        self.stdout.write("Create categories")
        Category(displayname="default", slug="default").save()

        users = list(MyUser.objects.all())

        for i in range(len(category_adjectives) * len(category_nouns)):
            self.stdout.write("Creating category " + str(i + 1))
            category = Category(
                # Intelligent! Makes plausible category names
                displayname=(category_prefixes[i % 5] + " " if i % 3 == 0 else "")
                + category_adjectives[i // len(category_nouns)]
                + " "
                + category_nouns[i % len(category_nouns)],
                slug="category" + str(i + 1),
                form=(["written"] * 5 + ["oral"])[i % 6],
                remark=[
                    f"Test remark ({i})",
                    f"Slightly longer remark ({i})",
                    f"This is a very long remark ({i}).\nIt even has multiple lines.\nHowever, it is not useful at all.\n\nThank you for reading!",
                ][i % 3],
                semester=["HS", "FS"][i % 2],
                permission="public",
                has_payments=(i % 5 == 0),
            )
            category.save()

            admins = [user for j, user in enumerate(users) if (i + j) % 6 == 0]
            experts = [user for j, user in enumerate(users) if (i + j) % 9 == 0]
            meta_categories = [
                meta
                for j, meta in enumerate(MetaCategory.objects.all())
                if (i + j) % 4 == 0
            ]

            category.admins.add(*admins)
            category.experts.add(*experts)
            category.meta_categories.add(*meta_categories)

            category.save()

    def create_exam_types(self):
        self.stdout.write("Create exam types")
        ExamType(displayname="Exams", order=-100).save()
        ExamType(displayname="Transcripts", order=-99).save()
        ExamType(displayname="Midterms", order=-98).save()
        ExamType(displayname="Endterms", order=-97).save()
        ExamType(displayname="Finals", order=-96).save()

    def create_exams(self):
        self.stdout.write("Create exams")
        for category in Category.objects.all():
            for i in range(6):
                filename = s3_util.generate_filename(
                    8, settings.COMSOL_EXAM_DIR, ".pdf"
                )
                s3_util.save_file_to_s3(
                    settings.COMSOL_EXAM_DIR,
                    filename,
                    f"{settings.COMSOL_ASSETS_FOLDER}/exam10.pdf",
                )
                needs_payment = category.has_payments and ((i + category.id) % 3 == 0)
                if needs_payment:
                    exam_type = ExamType.objects.get(displayname="Transcripts")
                else:
                    exam_type = (
                        ExamType.objects.get(displayname="Exams")
                        if ((i + category.id) % 4 != 0)
                        else ExamType.objects.get(displayname="Midterms")
                    )
                exam = Exam(
                    filename=filename,
                    displayname="{}2{}".format("HS" if i % 2 else "FS", i + 1),
                    exam_type=exam_type,
                    category=category,
                    resolve_alias="resolve_" + filename,
                    public=((i + category.id) % 7 != 0),
                    finished_cuts=((i + category.id) % 5 != 0),
                    needs_payment=needs_payment,
                )
                exam.save()
                pdf_utils.analyze_pdf(
                    exam,
                    os.path.join(
                        settings.COMSOL_EXAM_DIR,
                        f"{settings.COMSOL_ASSETS_FOLDER}/exam10.pdf",
                    ),
                )

                if i + category.id % 3 == 0:
                    exam.has_solution = True
                    s3_util.save_file_to_s3(
                        settings.COMSOL_SOLUTION_DIR,
                        filename,
                        f"{settings.COMSOL_ASSETS_FOLDER}/exam10.pdf",
                    )
                    exam.save()

                if i + category.id % 5 == 0:
                    exam.is_printonly = True
                    s3_util.save_file_to_s3(
                        settings.COMSOL_PRINTONLY_DIR,
                        filename,
                        f"{settings.COMSOL_ASSETS_FOLDER}/exam10.pdf",
                    )
                    exam.save()

                if i + category.id % 10 == 0:
                    exam.import_claim = MyUser.objects.get(username="fletchz")
                    exam.import_claim_time = timezone.now() - timedelta(hours=1)
                    exam.save()

    def create_answer_sections(self):
        self.stdout.write("Create answer sections")
        users = MyUser.objects.all()
        objs = []
        for exam in Exam.objects.all():
            for page in range(1, 3):
                for i in range(4):
                    objs.append(
                        AnswerSection(
                            exam=exam,
                            author=users[(exam.id + page + i) % len(users)],
                            page_num=page,
                            rel_height=0.2 + 0.15 * i,
                            name="Aufgabe " + str(i),
                        )
                    )
        AnswerSection.objects.bulk_create(objs)

    def create_answers(self):
        self.stdout.write("Create answers")
        users = MyUser.objects.all()
        objs = []
        counter = 0

        for section in AnswerSection.objects.all():
            for i in range(section.id % 5):
                author = users[(section.id + i) % len(users)]

                # Warning: owned_image may be none if there was a user who
                # logged in during this command's execution
                owned_image = Image.objects.filter(owner=author).first()

                answer = Answer(
                    answer_section=section,
                    author=author,
                    text=[
                        f"This is a test answer.\n\nIt has multiple lines. ({counter})",
                        f"This is maths: $\\pi = 3$\n\nHowever, it is wrong. ({counter})",
                        (
                            f"This is an image ({counter}): ![Testimage]({owned_image.filename})"
                            if owned_image
                            else ""
                        ),
                    ][(section.id + i) % 3],
                )
                counter += 1

                if i == 6:
                    answer.kind = Answer.AnswerKind.LEGACY
                objs.append(answer)

        Answer.objects.bulk_create(objs)

        self.stdout.write("Create upvote/downvote/flags on answers")

        AnswerUpvote = answer.upvotes.through
        AnswerDownvote = answer.downvotes.through
        AnswerFlag = answer.flagged.through

        upvotes = []
        downvotes = []
        flags = []

        for answer in Answer.objects.all():
            i = answer.answer_section.id
            for user in users:
                if user == answer.author:
                    continue
                if (i + user.id) % 4 == 0:
                    upvotes.append(AnswerUpvote(answer_id=answer.id, user_id=user.id))
                elif (i + user.id) % 7 == 1:
                    downvotes.append(
                        AnswerDownvote(answer_id=answer.id, user_id=user.id)
                    )
                elif (i + user.id) % 9 == 0:
                    flags.append(AnswerFlag(answer_id=answer.id, user_id=user.id))

        AnswerUpvote.objects.bulk_create(upvotes)
        AnswerDownvote.objects.bulk_create(downvotes)
        AnswerFlag.objects.bulk_create(flags)

    def create_comments(self):
        self.stdout.write("Create comments")
        users = MyUser.objects.all()
        objs = []

        counter = 0
        for answer in Answer.objects.all():
            for i in range(answer.id % 10):
                author = users[(answer.id + i) % len(users)]

                # Warning: owned_image may be none if there was a user who
                # logged in during this command's execution
                owned_image = Image.objects.filter(owner=author).first()
                comment = Comment(
                    answer=answer,
                    author=author,
                    text=[
                        f"This is a comment ({counter}).",
                        (
                            f"This is a test image ({counter}): ![Testimage]({owned_image.filename})"
                            if owned_image
                            else ""
                        ),
                    ][(answer.id + i) % 2],
                )
                counter += 1
                objs.append(comment)

        Comment.objects.bulk_create(objs)

        # Need to first commit the comments before we can add reports
        # Because otherwise the comments don't have ids
        # which it needs to associate a report to a comment
        comments = Comment.objects.all()

        CommentFlag = Comment.flagged.through

        flags = []

        for comment in comments[::23]:
            # Create 1-4 (incl.) flags for this comment
            for i in range(comment.id % 5):
                reporter = users[(comment.id + i) % len(users)]
                flags.append(CommentFlag(comment_id=comment.id, user_id=reporter.id))

        CommentFlag.objects.bulk_create(flags)

    def create_marked_as_ai_testcases(self):
        self.stdout.write("Create marked as AI test cases (5, 6 marks)")
        all_users = list(MyUser.objects.all())
        answers = list(Answer.objects.all())
        comments = list(Comment.objects.all())

        for answer, count in zip(answers[::19], cycle([5, 6])):
            non_authors = [u for u in all_users if u != answer.author]
            for user in non_authors[:count]:
                answer.marked_as_ai.add(user)

        for comment, count in zip(comments[::19], cycle([5, 6])):
            non_authors = [u for u in all_users if u != comment.author]
            for user in non_authors[:count]:
                comment.marked_as_ai.add(user)

    def create_feedback(self):
        self.stdout.write("Create feedback")
        users = MyUser.objects.all()
        objs = [
            Feedback(
                text="Feedback " + str(i + 1),
                author=users[i % len(users)],
                read=i % 7 == 0,
                done=i % 17 == 0,
            )
            for i in range(122)
        ]
        Feedback.objects.bulk_create(objs)

    def create_attachments(self):
        self.stdout.write("Create attachments")
        for exam in Exam.objects.all():
            if exam.id % 7 == 0:
                filename = s3_util.generate_filename(
                    16, settings.COMSOL_FILESTORE_DIR, ".pdf"
                )
                s3_util.save_file_to_s3(
                    settings.COMSOL_FILESTORE_DIR,
                    filename,
                    f"{settings.COMSOL_ASSETS_FOLDER}/exam10.pdf",
                )
                Attachment(
                    displayname="Attachment " + str(exam.id),
                    filename=filename,
                    exam=exam,
                ).save()
        for category in Category.objects.all():
            if category.id % 7 == 0:
                filename = s3_util.generate_filename(
                    16, settings.COMSOL_FILESTORE_DIR, ".pdf"
                )
                s3_util.save_file_to_s3(
                    settings.COMSOL_FILESTORE_DIR,
                    filename,
                    f"{settings.COMSOL_ASSETS_FOLDER}/exam10.pdf",
                )
                Attachment(
                    displayname="Attachment " + str(category.id),
                    filename=filename,
                    category=category,
                ).save()

    def create_notifications(self):
        self.stdout.write("Create notifications")
        users = MyUser.objects.all()
        answers = Answer.objects.all()
        for user in MyUser.objects.all():
            for i in range(user.id % 22):
                Notification(
                    sender=users[i % len(users)],
                    receiver=user,
                    type=[
                        NotificationType.NEW_ANSWER_TO_ANSWER,
                        NotificationType.NEW_COMMENT_TO_ANSWER,
                        NotificationType.NEW_COMMENT_TO_COMMENT,
                    ][i % 3].value,
                    title="Test Notification",
                    text="Test Notification",
                    answer=answers[(user.id + i) % len(answers)],
                ).save()

    def create_mandates(self):
        self.stdout.write("Creating mandates")
        for user in MyUser.objects.all():
            user_id = user.id
            if user_id % 19 == 2:
                continue

            for category in Category.objects.filter(has_payments=True):
                category_id = category.id
                added_id = user_id + category_id
                if added_id % 17 > 15:
                    continue

                now = timezone.now().astimezone(timezone.get_current_timezone())
                created_time = now - timedelta(
                    days=(added_id % 11) * 6
                )  # around 2 months interval
                due_at = created_time + timedelta(
                    days=(added_id % 13) * 2 * 3
                )  # around 3 month interval

                fulfilled_time = (
                    None
                    if added_id % 19 <= 3
                    else created_time
                    + timedelta(
                        days=(added_id % 7) * 4
                    )  # immediately after up to 4 weeks after creation
                )
                if fulfilled_time:
                    fulfilled_time = min(fulfilled_time, now)

                checked_time = (
                    None
                    if added_id % 9 <= 3 or not fulfilled_time
                    else min(now, fulfilled_time + timedelta(days=(added_id % 5)))
                )

                state = None
                match added_id % 4:
                    case 0:
                        checked_time = None
                    case 1:
                        state = Mandate.CheckedState.ACCEPTED
                    case 2:
                        state = Mandate.CheckedState.REJECTED
                    case 3:
                        state = Mandate.CheckedState.EXCUSED

                e = None
                if fulfilled_time:
                    filename = s3_util.generate_filename(
                        8, settings.COMSOL_EXAM_DIR, ".pdf"
                    )
                    s3_util.save_file_to_s3(
                        settings.COMSOL_EXAM_DIR,
                        filename,
                        f"{settings.COMSOL_ASSETS_FOLDER}/exam10.pdf",
                    )
                    exam_type = ExamType.objects.get(displayname="Transcripts")
                    e = Exam(
                        filename=filename,
                        displayname=f"Transcript by {user.displayname()}",
                        exam_type=exam_type,
                        category=category,
                        resolve_alias="resolve_" + filename,
                        public=False,
                        finished_cuts=False,
                        needs_payment=True,
                        is_oral_transcript=True,
                        oral_transcript_uploader=user,
                    )
                    e.save()

                if checked_time and state == Mandate.CheckedState.ACCEPTED:
                    assert fulfilled_time
                    assert e
                    e.public = True
                    e.oral_transcript_checked = True
                    e.save()

                Mandate.objects.create(
                    user=user,
                    category=category,
                    due_at=due_at,
                    created_time=created_time,
                    fulfilled_time=fulfilled_time,
                    checked_time=checked_time,
                    checked_state=None if not checked_time else state,
                    excuse_reason="Test reason"
                    if checked_time and state == Mandate.CheckedState.EXCUSED
                    else "",
                    rejection_reason="Test rejection reason"
                    if checked_time and state == Mandate.CheckedState.REJECTED
                    else "",
                    uploaded_transcript=e,
                )

    def create_payments(self):
        self.stdout.write("Create payments")
        categories = Category.objects.all()
        for user in MyUser.objects.all():
            if user.id % 7 == 0:
                Payment(user=user).save()
                if user.id % 9 == 0:
                    filename = s3_util.generate_filename(
                        8, settings.COMSOL_EXAM_DIR, ".pdf"
                    )
                    s3_util.save_file_to_s3(
                        settings.COMSOL_EXAM_DIR,
                        filename,
                        f"{settings.COMSOL_ASSETS_FOLDER}/exam10.pdf",
                    )
                    exam_type = ExamType.objects.get(displayname="Transcripts")
                    exam = Exam(
                        filename=filename,
                        displayname=f"Transcript by {user.displayname()}",
                        exam_type=exam_type,
                        category=categories[user.id % len(categories)],
                        resolve_alias="resolve_" + filename,
                        public=False,
                        finished_cuts=False,
                        needs_payment=True,
                        is_oral_transcript=True,
                        oral_transcript_uploader=user,
                    )
                    exam.save()
                if user.id % 14 == 0:
                    Payment(
                        user=user,
                        payment_time=timezone.now() - timedelta(days=365),
                    ).save()

    def create_document_types(self):
        self.stdout.write("Create document types")
        DocumentType(display_name="Documents", order=-100).save()
        DocumentType(display_name="Summaries", order=-99).save()
        DocumentType(display_name="Cheat Sheets", order=-98).save()
        DocumentType(display_name="Flashcards", order=-97).save()

    def create_documents(self):
        self.stdout.write("Create documents")
        users = MyUser.objects.all()

        document_counter = 0

        for i, category in enumerate(Category.objects.all()):
            for document_type in DocumentType.objects.all():
                document = Document(
                    display_name=f"{document_type.display_name} in {category.displayname}",
                    description="This is a test document.",
                    category=category,
                    author=users[i % len(users)],
                    document_type=document_type,
                    pending_transfer_user=(
                        users[document_counter % len(users)]
                        if document_counter % 11 == 0
                        else None
                    ),
                )
                document.save()

                # Add some files
                for j in range(2):
                    filename = s3_util.generate_filename(
                        16, settings.COMSOL_DOCUMENT_DIR, ".pdf"
                    )
                    s3_util.save_file_to_s3(
                        settings.COMSOL_DOCUMENT_DIR,
                        filename,
                        f"{settings.COMSOL_ASSETS_FOLDER}/exam10.pdf",
                    )
                    DocumentFile(
                        display_name="File " + str(j + 1),
                        document=document,
                        filename=filename,
                        mime_type="application/pdf",
                        order=j,
                    ).save()

                # Make users like it
                for user in users:
                    if (i + user.id) % 4 == 0:
                        document.likes.add(user)

                document_counter += 1

    def handle(self, *args, **options):
        if options.get("skip_if_exists"):
            # Assume if users okay, all testdata is okay
            usernames = {u[2] for u in users}
            if MyUser.objects.filter(username__in=usernames).count() == len(users):
                self.stdout.write("All test users already exist. Skipping creation.")
                return

        self.flush_db()
        self.create_users()
        self.create_images()
        self.create_meta_categories()
        self.create_categories()
        self.create_exam_types()
        self.create_mandates()
        self.create_exams()
        self.create_answer_sections()
        self.create_answers()
        self.create_comments()
        self.create_marked_as_ai_testcases()
        self.create_feedback()
        self.create_attachments()
        self.create_notifications()
        self.create_payments()
        self.create_document_types()
        self.create_documents()
