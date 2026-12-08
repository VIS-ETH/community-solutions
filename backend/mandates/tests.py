from datetime import datetime, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from answers.models import Exam, ExamType
from categories.models import Category
from mandates.models import Mandate
from myauth.models import MyUser
from notifications.models import Notification, NotificationType
from testing.tests import ComsolTest, ComsolTestExamData


class TestMandate(ComsolTest):
    def mySetUp(self):
        self.testuser = MyUser(username="test")
        self.testuser.save()

        self.category = Category(
            displayname="Test Category",
            has_payments=True,
            slug="TestCategory",
        )
        self.category.save()

        self.post(
            "/api/mandates/",
            {"username": "test", "category": "TestCategory"},
        )
        self.mandate = Mandate.objects.get(user__username="test")

    def test_query(self):
        MyUser(username="test2").save()

        self.post(
            "/api/mandates/",
            {"username": "test2", "category": "TestCategory"},
        )
        res = self.get("/api/mandates/?username=test2")
        self.assertEqual(len(res), 1)

    def test_me(self):
        res = self.get(f"/api/mandates/?username={self.user['username']}")
        self.assertEqual(len(res), 0)
        self.post(
            "/api/mandates/",
            {"username": self.user["username"], "category": "TestCategory"},
        )
        res = self.get(f"/api/mandates/?username={self.user['username']}")
        self.assertEqual(len(res), 1)

    def test_category_endpoints_show_due_at(self):
        expected = Mandate.next_due_at()
        res = self.get("/api/category/metadata/TestCategory/")
        self.assertEqual(datetime.fromisoformat(res["mandate_due_at"]), expected)
        res = self.get("/api/category/listonlypayment/")
        self.assertEqual(
            [datetime.fromisoformat(c["mandate_due_at"]) for c in res], [expected]
        )

    def test_next_due_at(self):
        due_at = Mandate.next_due_at()
        self.assertEqual((due_at.day, due_at.hour), (2, 0))
        self.assertIn(due_at.month, (3, 10))
        self.assertGreater(due_at - timezone.now(), timedelta(days=1))

    def test_second_mandate_rejected(self):
        self.post(
            "/api/mandates/",
            {"username": "test", "category": "TestCategory"},
            status_code=400,
        )

    def test_due_at_not_settable(self):
        res = self.post(
            "/api/mandates/",
            {"category": "TestCategory", "due_at": "2099-01-01T00:00:00Z"},
        )
        self.assertEqual(datetime.fromisoformat(res["due_at"]), Mandate.next_due_at())

    def set_mandate(self, due_in, checked_ago=None):
        now = timezone.now()
        fields = {
            "created_time": now - timedelta(days=60),
            "due_at": now + due_in,
            "fulfilled_time": None,
            "checked_time": None,
            "checked_state": None,
        }
        if checked_ago is not None:
            checked = now - checked_ago
            fields |= {
                "fulfilled_time": checked - timedelta(days=1),
                "checked_time": checked,
                "checked_state": Mandate.CheckedState.REJECTED,
                "rejection_reason": "Test reason",
            }
        Mandate.objects.filter(pk=self.mandate.pk).update(**fields)

    def assert_status(self, status, blocked):
        # the API's status agrees with the query used by the auth middleware
        self.assertEqual(
            Mandate.user_has_any_nongrace_overdue_mandates("test"), blocked
        )
        res = self.get("/api/mandates/?username=test")[0]
        self.assertEqual(res["status"], status)
        self.assertEqual(res["blocking"], blocked)
        return res

    def test_blocked_after_due_at(self):
        self.set_mandate(due_in=timedelta(minutes=1))
        self.assert_status("open", blocked=False)
        self.set_mandate(due_in=-timedelta(minutes=1))
        self.assert_status("overdue", blocked=True)

    def test_rejected_blocked_after_grace_until(self):
        minute = timedelta(minutes=1)
        self.set_mandate(
            due_in=-timedelta(days=5), checked_ago=timedelta(days=10) - minute
        )
        res = self.assert_status("rejected", blocked=False)
        self.assertGreater(datetime.fromisoformat(res["grace_until"]), timezone.now())

        self.set_mandate(
            due_in=-timedelta(days=5), checked_ago=timedelta(days=10) + minute
        )
        self.assert_status("rejected_overdue", blocked=True)

    def test_rejected_grace_capped_after_due_at(self):
        minute = timedelta(minutes=1)
        self.set_mandate(due_in=-timedelta(days=10) + minute, checked_ago=minute)
        res = self.assert_status("rejected", blocked=False)
        self.assertAlmostEqual(
            datetime.fromisoformat(res["grace_until"]),
            timezone.now() + minute,
            delta=timedelta(seconds=10),
        )
        self.set_mandate(due_in=-timedelta(days=10) - minute, checked_ago=minute)
        self.assert_status("rejected_overdue", blocked=True)

    def test_rejected_not_blocked_until_due_at(self):
        self.set_mandate(due_in=timedelta(minutes=1), checked_ago=timedelta(days=20))
        self.assert_status("rejected", blocked=False)


class TestMandateTranscript(ComsolTest):
    def mySetUp(self):
        for name in ["Test", "Other"]:
            Category(
                displayname=f"{name} Category",
                has_payments=True,
                slug=f"{name}Category",
            ).save()

        self.post("/api/mandates/", {"category": "TestCategory"})
        self.mandate = Mandate.objects.get(user__username=self.user["username"])
        self.uploaded = []

    def myTearDown(self):
        # remove uploads from s3
        for filename in self.uploaded:
            if Exam.objects.filter(filename=filename).exists():
                self.post(f"/api/exam/remove/exam/{filename}/", {}, as_json=False)

    def delete_transcript(self, filename):
        self.post(f"/api/exam/remove/exam/{filename}/", {}, as_json=False)

    def assert_unchanged_after_delete(self, filename):
        before = self.my_mandate()
        self.delete_transcript(filename)
        after = self.my_mandate()
        self.assertIsNone(after["uploaded_transcript"])
        for field in ["fulfilled_at", "checked_at", "checked_state"]:
            self.assertEqual(after[field], before[field])
        return after

    def test_delete_transcript_accepted(self):
        filename = self.upload("TestCategory")
        self.accept()
        after = self.assert_unchanged_after_delete(filename)
        self.assertEqual(after["checked_state"], "accepted")

    def test_delete_transcript_excused(self):
        filename = self.upload("TestCategory")
        self.excuse()
        after = self.assert_unchanged_after_delete(filename)
        self.assertEqual(after["checked_state"], "excused")

    def test_delete_transcript_awaiting_check(self):
        filename = self.upload("TestCategory")
        after = self.assert_unchanged_after_delete(filename)
        self.assertTrue(after["fulfilled_at"])
        self.assertIsNone(after["checked_state"])
        # the upload still counts
        self.assertEqual(self.reject()["checked_state"], "rejected")

    def upload(self, category):
        filename = self.post(
            "/api/exam/upload/transcript/",
            {
                "category": category,
                "file": SimpleUploadedFile(
                    "file.pdf", b"file_content", content_type="application/pdf"
                ),
            },
        )
        self.uploaded.append(filename)
        return filename

    def my_mandate(self):
        return self.get(f"/api/mandates/?username={self.user['username']}")[0]

    def excuse(self, status_code=200, reason="Test reason"):
        return self.post(
            f"/api/mandates/{self.mandate.pk}/excuse/",
            {"reason": reason},
            status_code=status_code,
        )

    def accept(self, status_code=200, mandate=None):
        mandate = mandate or self.mandate
        return self.post(
            f"/api/mandates/{mandate.pk}/accept/", {}, status_code=status_code
        )

    def reject(self, status_code=200, mandate=None, reason="Test reason"):
        mandate = mandate or self.mandate
        return self.post(
            f"/api/mandates/{mandate.pk}/reject/",
            {"reason": reason},
            status_code=status_code,
        )

    def test_upload_fulfills(self):
        filename = self.upload("TestCategory")
        res = self.my_mandate()
        self.assertTrue(res["fulfilled_at"])
        self.assertIsNone(res["checked_state"])
        self.assertEqual(res["uploaded_transcript"], filename)

    def test_upload_other_category(self):
        self.upload("OtherCategory")
        res = self.my_mandate()
        self.assertIsNone(res["fulfilled_at"])
        self.assertIsNone(res["uploaded_transcript"])

    def test_upload_again_while_unchecked(self):
        first = self.upload("TestCategory")
        self.upload("TestCategory")
        self.assertEqual(self.my_mandate()["uploaded_transcript"], first)

    def test_upload_after_rejection(self):
        self.upload("TestCategory")
        self.reject()
        self.assertEqual(self.my_mandate()["checked_state"], "rejected")

        filename = self.upload("TestCategory")
        res = self.my_mandate()
        self.assertIsNone(res["checked_state"])
        self.assertIsNone(res["checked_at"])
        self.assertEqual(res["uploaded_transcript"], filename)

    def test_accept(self):
        filename = self.upload("TestCategory")
        self.assertEqual(self.my_mandate()["status"], "awaiting_check")
        self.accept()
        res = self.my_mandate()
        self.assertEqual(res["checked_state"], "accepted")
        self.assertEqual(res["status"], "accepted")
        self.assertTrue(res["checked_at"])
        self.assertEqual(res["uploaded_transcript"], filename)
        exam = Exam.objects.get(filename=filename)
        self.assertTrue(exam.oral_transcript_checked)
        self.assertTrue(exam.public)

    def test_mark_checked_refuses_mandate_transcripts(self):
        rejected = self.upload("TestCategory")
        self.reject()
        current = self.upload("TestCategory")
        for filename in [rejected, current]:
            self.post(f"/api/payment/markexamchecked/{filename}/", {}, status_code=400)
            res = self.get(f"/api/exam/metadata/{filename}/")
            self.assertTrue(res["uploaderHasMandate"])
            self.assertFalse(res["oralTranscriptChecked"])
        self.assertEqual(self.my_mandate()["status"], "awaiting_check")

    def test_accept_requires_upload(self):
        self.accept(status_code=400)
        self.reject(status_code=400)
        self.assertEqual(self.my_mandate()["allowed_actions"], ["excuse", "delete"])

    def test_check_transitions(self):
        self.upload("TestCategory")
        self.assertEqual(
            self.my_mandate()["allowed_actions"],
            ["accept", "reject", "excuse", "delete"],
        )
        self.reject()
        self.reject(status_code=400)
        self.assertEqual(
            self.my_mandate()["allowed_actions"], ["accept", "excuse", "delete"]
        )
        self.accept()
        self.accept(status_code=400)
        self.reject(status_code=400)
        self.excuse(status_code=400)
        self.assertEqual(self.my_mandate()["checked_state"], "accepted")
        self.assertEqual(self.my_mandate()["allowed_actions"], ["delete"])

    def test_excused_is_final(self):
        self.excuse()
        self.upload("TestCategory")
        self.excuse(status_code=400)
        self.reject(status_code=400)
        self.accept(status_code=400)
        self.assertEqual(self.my_mandate()["checked_state"], "excused")

    def test_exam_metadata_mandate(self):
        filename = self.upload("TestCategory")
        res = self.get(f"/api/exam/metadata/{filename}/")
        self.assertEqual(res["mandate"]["id"], str(self.mandate.pk))
        self.assertIn("accept", res["mandate"]["allowed_actions"])

        other = self.upload("OtherCategory")
        res = self.get(f"/api/exam/metadata/{other}/")
        self.assertIsNone(res["mandate"])
        self.assertFalse(res["uploaderHasMandate"])

        admin = self.user
        self.login_as(self.nonAdminUsers[0])
        self.assertIsNone(self.get(f"/api/exam/metadata/{filename}/")["mandate"])
        self.login_as(admin)

    def test_excuse_without_upload(self):
        res = self.excuse()
        self.assertEqual(res["checked_state"], "excused")
        self.assertIsNone(res["fulfilled_at"])

        # excused never blocks, even when overdue
        past = timezone.now() - timedelta(days=30)
        Mandate.objects.filter(pk=self.mandate.pk).update(
            created_time=past, due_at=past + timedelta(days=1)
        )
        self.assertFalse(
            Mandate.user_has_any_nongrace_overdue_mandates(self.user["username"])
        )

        # a later upload leaves it excused
        self.upload("TestCategory")
        res = self.my_mandate()
        self.assertEqual(res["checked_state"], "excused")
        self.assertIsNone(res["uploaded_transcript"])

    def test_excuse_requires_reason(self):
        for reason in ["", "  \n\t"]:
            self.excuse(status_code=400, reason=reason)
        self.assertIsNone(self.my_mandate()["checked_state"])
        res = self.excuse(reason=" Moved abroad ")
        self.assertEqual(res["excuse_reason"], "Moved abroad")

    def test_reject_requires_reason(self):
        self.upload("TestCategory")
        for reason in ["", "  \n\t"]:
            self.reject(status_code=400, reason=reason)
        res = self.reject(reason=" Illegible ")
        self.assertEqual(res["rejection_reason"], "Illegible")
        self.assertEqual(res["excuse_reason"], "")

    def test_reason_constraint(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Mandate.objects.filter(pk=self.mandate.pk).update(
                checked_time=timezone.now(),
                checked_state=Mandate.CheckedState.EXCUSED,
                excuse_reason=" ",
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Mandate.objects.filter(pk=self.mandate.pk).update(
                extended_time=timezone.now()
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Mandate.objects.filter(pk=self.mandate.pk).update(
                fulfilled_time=timezone.now(),
                checked_time=timezone.now(),
                checked_state=Mandate.CheckedState.REJECTED,
            )

    def test_notifications_reject_accept(self):
        student = self.nonAdminUsers[0]
        self.login_as(student)
        self.post("/api/mandates/", {"category": "TestCategory"})
        mandate = Mandate.objects.get(user__username=student["username"])
        self.upload("TestCategory")
        self.login_as(self.adminUsers[0])
        self.reject(mandate=mandate)

        self.login_as(student)
        self.upload("TestCategory")
        self.login_as(self.adminUsers[0])
        self.accept(mandate=mandate)

        titles = Notification.objects.filter(
            receiver__username=student["username"],
            type=NotificationType.MANDATE_UPDATE,
        ).order_by("time")
        self.assertEqual(
            list(titles.values_list("title", flat=True)),
            ["Mandate rejected", "Mandate accepted"],
        )

    def test_filter_checked_state(self):
        url = f"/api/mandates/?username={self.user['username']}&checked_state="
        self.upload("TestCategory")
        self.assertEqual(len(self.get(url + "rejected")), 0)
        self.reject()
        self.assertEqual(len(self.get(url + "rejected")), 1)
        self.assertEqual(len(self.get(url + "accepted")), 0)


class TestMandateExamAccess(ComsolTestExamData):
    def mySetUp(self):
        self.category.has_payments = True
        self.category.save()
        self.exam.needs_payment = True
        self.exam.has_solution = True
        self.exam.save()
        self.login_as(self.nonAdminUsers[0])

    def add_mandate(self, due_in, **fields):
        Mandate.objects.create(
            user=self.get_my_user(),
            category=self.category,
            created_time=timezone.now() - timedelta(days=30),
            due_at=timezone.now() + due_in,
            **fields,
        )

    def search_types(self, term):
        res = self.post("/api/exam/search/", {"term": term})
        return {r["type"] for r in res}

    def assert_access(self, expected):
        metadata = self.get(f"/api/exam/metadata/{self.exam.filename}/")
        self.assertEqual(metadata["hasAccess"], expected)
        self.assertEqual(metadata["canView"], expected)
        self.assertEqual(metadata["examFile"] is not None, expected)
        self.assertEqual(metadata["solutionFile"] is not None, expected)
        status = 200 if expected else 403
        for kind in ["exam", "solution"]:
            self.get(f"/api/exam/pdf/{kind}/{self.exam.filename}/", status_code=status)
        self.assertEqual("exam" in self.search_types("Displayname"), expected)
        self.assertEqual("answer" in self.search_types("Answer"), expected)
        self.assertEqual("comment" in self.search_types("Comment"), expected)

        for path in [
            f"cuts/{self.exam.filename}",
            f"cutversions/{self.exam.filename}",
            f"answersection/{self.sections[0].id}",
            f"answer/{self.answers[0].long_id}",
        ]:
            self.get(f"/api/exam/{path}/", status_code=status)
        author = self.users[0]["username"]
        for path in ["listbyuser", "listcommentsbyuser"]:
            self.assertEqual(bool(self.get(f"/api/exam/{path}/{author}/")), expected)
        self.post(
            f"/api/exam/addcomment/{self.answers[0].id}/",
            {"text": "new comment"},
            status_code=status,
        )

    def test_without_mandate(self):
        self.assert_access(False)

    def test_with_mandate(self):
        self.add_mandate(due_in=timedelta(minutes=5))
        self.assert_access(True)

    def count_list_queries(self):
        with CaptureQueriesContext(connection) as ctx:
            res = self.get(f"/api/category/listexams/{self.category.slug}/")
        self.assertTrue(all(not ex["canView"] for ex in res))
        return len(ctx.captured_queries)

    def test_list_exams_queries_independent_of_paid_exams(self):
        single = self.count_list_queries()
        for i in range(3):
            Exam.objects.create(
                filename=f"paid{i}.pdf",
                displayname=f"Paid {i}",
                category=self.category,
                exam_type=self.exam.exam_type,
                resolve_alias=f"paid{i}.pdf",
                public=True,
                needs_payment=True,
            )
        self.assertEqual(self.count_list_queries(), single)

    def test_awaiting_check_after_due_date(self):
        self.add_mandate(due_in=-timedelta(minutes=1), fulfilled_time=timezone.now())
        self.assert_access(True)

    def test_rejected_after_due_date(self):
        # in grace period, so the mandate does not block login
        now = timezone.now()
        self.add_mandate(
            due_in=-timedelta(minutes=1),
            fulfilled_time=now,
            checked_time=now,
            checked_state=Mandate.CheckedState.REJECTED,
            rejection_reason="Test reason",
        )
        self.assert_access(False)

    def test_permanent_once_accepted_or_excused(self):
        now = timezone.now()
        self.add_mandate(
            due_in=-timedelta(days=1),
            fulfilled_time=now - timedelta(days=1),
            checked_time=now,
            checked_state=Mandate.CheckedState.ACCEPTED,
        )
        self.assert_access(True)
        Mandate.objects.update(
            fulfilled_time=None,
            checked_state=Mandate.CheckedState.EXCUSED,
            excuse_reason="Test reason",
        )
        self.assert_access(True)


class TestMandateCategoryAdmin(ComsolTest):
    def mySetUp(self):
        self.categories = {}
        for name in ["Own", "Other"]:
            category = Category(
                displayname=f"{name} Category", has_payments=True, slug=name
            )
            category.save()
            self.categories[name] = category
        self.student = self.nonAdminUsers[1]["username"]
        self.login_as(self.nonAdminUsers[1])
        self.login_as(self.nonAdminUsers[0])
        self.categories["Own"].admins.add(self.get_my_user())

    def create(self, category, status_code=200):
        return self.post(
            "/api/mandates/",
            {"username": self.student, "category": category},
            status_code=status_code,
        )

    def test_create_for_other_user(self):
        self.create("Own")
        self.create("Other", status_code=403)

    def test_list_categories_can_manage(self):
        res = self.get("/api/category/listonlypayment/")
        self.assertEqual(
            {c["slug"]: c["can_manage"] for c in res}, {"Own": True, "Other": False}
        )

    def test_list_only_own_categories(self):
        self.create("Own")
        self.login_as(self.adminUsers[0])
        self.create("Other")
        self.login_as(self.nonAdminUsers[0])

        res = self.get(f"/api/mandates/?username={self.student}")
        self.assertEqual([m["category"] for m in res], ["Own"])
        res = self.get("/api/mandates/")
        self.assertEqual([m["category"] for m in res], ["Own"])

    def test_list_requires_category_admin(self):
        self.categories["Own"].admins.clear()
        self.get(f"/api/mandates/?username={self.student}", status_code=403)

    def test_mark_checked(self):
        for slug in ["Own", "Other"]:
            Exam(
                filename=f"{slug}.pdf",
                displayname="Transcript",
                category=self.categories[slug],
                exam_type=ExamType.objects.get(displayname="Transcripts"),
                resolve_alias=f"{slug}.pdf",
                is_oral_transcript=True,
            ).save()
        self.post("/api/payment/markexamchecked/Own.pdf/", {})
        self.post("/api/payment/markexamchecked/Other.pdf/", {}, status_code=403)
        self.assertTrue(Exam.objects.get(filename="Own.pdf").oral_transcript_checked)
        self.assertFalse(Exam.objects.get(filename="Other.pdf").oral_transcript_checked)


class TestMandateManage(ComsolTest):
    def mySetUp(self):
        self.category = Category(
            displayname="Test Category", has_payments=True, slug="TestCategory"
        )
        self.category.save()
        self.student = self.nonAdminUsers[1]
        self.login_as(self.student)
        self.login_as(self.adminUsers[0])
        now = timezone.now()
        self.mandate = Mandate.objects.create(
            user=MyUser.objects.get(username=self.student["username"]),
            category=self.category,
            created_time=now - timedelta(days=60),
            due_at=now - timedelta(days=1),
        )

    def is_blocked(self):
        return Mandate.user_has_any_nongrace_overdue_mandates(self.student["username"])

    def extend(self, status_code=200, reason="Test reason"):
        return self.post(
            f"/api/mandates/{self.mandate.pk}/extend/",
            {"reason": reason},
            status_code=status_code,
        )

    def test_extend_unblocks_for_one_day(self):
        self.assertTrue(self.is_blocked())
        res = self.extend()
        self.assertFalse(self.is_blocked())
        self.assertTrue(res["extended_until"])

        Mandate.objects.filter(pk=self.mandate.pk).update(
            extended_time=timezone.now() - timedelta(days=1, seconds=1)
        )
        self.assertTrue(self.is_blocked())
        # granting again restarts the day
        self.extend()
        self.assertFalse(self.is_blocked())

    def test_extend_requires_reason(self):
        for reason in ["", "   "]:
            self.extend(status_code=400, reason=reason)
        self.assertTrue(self.is_blocked())
        res = self.extend(reason=" Exam postponed ")
        self.assertEqual(res["extension_reason"], "Exam postponed")

    def test_extend_rejected_overdue(self):
        checked = timezone.now() - timedelta(days=20)
        Mandate.objects.filter(pk=self.mandate.pk).update(
            fulfilled_time=checked - timedelta(days=1),
            checked_time=checked,
            checked_state=Mandate.CheckedState.REJECTED,
            rejection_reason="Test reason",
        )
        self.assertTrue(self.is_blocked())
        self.extend()
        self.assertFalse(self.is_blocked())

    def test_accept_rejected_overdue(self):
        checked = timezone.now() - timedelta(days=20)
        Mandate.objects.filter(pk=self.mandate.pk).update(
            fulfilled_time=checked - timedelta(days=1),
            checked_time=checked,
            checked_state=Mandate.CheckedState.REJECTED,
            rejection_reason="Test reason",
        )
        self.assertTrue(self.is_blocked())
        res = self.post(f"/api/mandates/{self.mandate.pk}/accept/", {})
        self.assertEqual(res["status"], "accepted")
        self.assertFalse(self.is_blocked())

    def test_extend_requires_blocking_mandate(self):
        Mandate.objects.filter(pk=self.mandate.pk).update(
            due_at=timezone.now() + timedelta(minutes=5)
        )
        self.extend(status_code=400)
        Mandate.objects.filter(pk=self.mandate.pk).update(
            due_at=timezone.now() - timedelta(days=1),
            checked_time=timezone.now(),
            checked_state=Mandate.CheckedState.EXCUSED,
            excuse_reason="Test reason",
        )
        self.extend(status_code=400)

    def student_notifications(self):
        return Notification.objects.filter(
            receiver__username=self.student["username"],
            type=NotificationType.MANDATE_UPDATE,
        ).order_by("time")

    def test_notifications_extend_excuse(self):
        self.extend(reason="Exam postponed")
        self.post(
            f"/api/mandates/{self.mandate.pk}/excuse/", {"reason": "Moved abroad"}
        )
        notifications = list(self.student_notifications())
        self.assertEqual(
            [n.title for n in notifications], ["Mandate extended", "Mandate excused"]
        )
        self.assertIn("Exam postponed", notifications[0].text)
        self.assertIn("Moved abroad", notifications[1].text)

    def test_notification_reject_past_grace_cap(self):
        now = timezone.now()
        for due_ago, expected in [(5, "Upload a new one before"), (20, "blocked")]:
            Mandate.objects.filter(pk=self.mandate.pk).update(
                due_at=now - timedelta(days=due_ago),
                fulfilled_time=now,
                checked_time=None,
                checked_state=None,
            )
            self.post(
                f"/api/mandates/{self.mandate.pk}/reject/", {"reason": "Blank PDF"}
            )
            self.assertIn(expected, self.student_notifications().last().text)

    def test_category_admin_can_manage(self):
        self.login_as(self.nonAdminUsers[0])
        self.extend(status_code=403)
        res = self.get(f"/api/mandates/?username={self.student['username']}", 403)

        self.category.admins.add(self.get_my_user())
        res = self.get(f"/api/mandates/?username={self.student['username']}")
        self.assertEqual(res[0]["allowed_actions"], ["excuse", "extend", "delete"])
        res = self.extend()
        self.assertEqual(res["status"], "overdue")
        self.assertFalse(res["blocking"])
        self.post(
            f"/api/mandates/{self.mandate.pk}/excuse/",
            {"reason": "Test reason"},
        )
        self.assertFalse(self.is_blocked())
        self.delete(f"/api/mandates/{self.mandate.pk}/", status_code=204, as_json=False)
        self.assertFalse(Mandate.objects.exists())

    def test_owner_cannot_manage(self):
        # not overdue, so the owner can log in
        Mandate.objects.filter(pk=self.mandate.pk).update(
            due_at=timezone.now() + timedelta(days=1)
        )
        self.login_as(self.student)
        res = self.get(f"/api/mandates/?username={self.student['username']}")
        self.assertEqual(res[0]["allowed_actions"], [])
