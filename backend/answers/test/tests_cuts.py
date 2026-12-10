from django.db import connection
from django.test.utils import CaptureQueriesContext

from answers.models import Answer, AnswerSection, Comment
from testing.tests import ComsolTestExamData


class TestCuts(ComsolTestExamData):
    add_answers = False

    def test_get_cuts(self):
        res = self.get(f"/api/exam/cuts/{self.exam.filename}/")["1"]
        self.assertEqual(len(res), 4)
        for i in range(1, 5):
            self.assertEqual(res[i - 1]["relHeight"], i * 0.25)

    def test_adding_cut(self):
        self.assertEqual(AnswerSection.objects.count(), 4)
        self.post(
            f"/api/exam/addcut/{self.exam.filename}/",
            {"pageNum": 1, "relHeight": 0.4, "name": "Test"},
            as_json=False,
        )
        self.assertEqual(AnswerSection.objects.count(), 5)

    def test_removing_cut(self):
        self.assertEqual(AnswerSection.objects.count(), 4)
        cut = self.sections[0]
        self.post(f"/api/exam/removecut/{cut.id}/", {}, as_json=False)
        self.assertEqual(AnswerSection.objects.count(), 3)

    def test_edit_cut(self):
        cut = self.sections[0]
        pageNum = cut.page_num
        relHeight = cut.rel_height
        name = cut.name
        self.post(
            f"/api/exam/editcut/{cut.id}/",
            {
                "name": "Test Name > 42",
                "pageNum": 42,
                "relHeight": 0.42,
            },
            as_json=False,
        )
        cut.refresh_from_db()
        self.assertEqual(cut.name, "Test Name > 42")
        self.assertEqual(cut.page_num, 42)
        self.assertEqual(cut.rel_height, 0.42)
        self.post(
            f"/api/exam/editcut/{cut.id}/",
            {
                "name": name,
                "pageNum": pageNum,
                "relHeight": relHeight,
            },
            as_json=False,
        )
        cut.refresh_from_db()
        self.assertEqual(cut.name, name)
        self.assertEqual(cut.page_num, pageNum)
        self.assertEqual(cut.rel_height, relHeight)


class TestCutVersion(ComsolTestExamData):
    def check_versions(self):
        res = self.get(f"/api/exam/cutversions/{self.exam.filename}/")
        for section in self.sections:
            section.refresh_from_db()
            self.assertEqual(res[str(section.id)], section.cut_version)

    def test_get_versions(self):
        self.check_versions()

    def test_set_answer(self):
        section = self.sections[0]
        oldversion = section.cut_version
        self.post(
            f"/api/exam/setanswer/{section.id}/",
            {
                "text": "New Test Answer",
                "kind": "personal",
            },
        )
        section.refresh_from_db()
        self.assertGreater(section.cut_version, oldversion)
        self.check_versions()

    def test_remove_answer(self):
        answer = self.answers[0]
        section = answer.answer_section
        oldversion = section.cut_version
        self.post(f"/api/exam/removeanswer/{answer.id}/", {})
        section.refresh_from_db()
        self.assertGreater(section.cut_version, oldversion)
        self.check_versions()

    def test_add_comment(self):
        answer = self.answers[0]
        section = answer.answer_section
        oldversion = section.cut_version
        self.post(
            f"/api/exam/addcomment/{answer.id}/",
            {
                "text": "New Test Comment",
            },
        )
        section.refresh_from_db()
        self.assertGreater(section.cut_version, oldversion)
        self.check_versions()

    def test_remove_comment(self):
        comment = self.comments[0]
        section = comment.answer.answer_section
        oldversion = section.cut_version
        self.post(f"/api/exam/removecomment/{comment.id}/", {})
        section.refresh_from_db()
        self.assertGreater(section.cut_version, oldversion)
        self.check_versions()

    def test_upvote(self):
        answer = self.answers[1]
        section = answer.answer_section
        oldversion = section.cut_version
        self.post(
            f"/api/exam/setlike/{answer.id}/",
            {
                "like": 1,
            },
        )
        section.refresh_from_db()
        self.assertGreater(section.cut_version, oldversion)
        self.check_versions()


class TestAnswerSection(ComsolTestExamData):
    def test_get_section(self):
        for section in self.sections:
            res = self.get(f"/api/exam/answersection/{section.id}/")
            self.assertEqual(len(res["answers"]), 5)
            self.assertEqual(len(res["answers"][0]["comments"]), 4)

            # TODO test whether the content makes any sense
            # TODO test whether upvoting adjusts the score correctly

    def test_section_flags(self):
        # The logged-in admin wrote a personal and a legacy answer in every section
        section = self.sections[0]
        res = self.get(f"/api/exam/answersection/{section.id}/")
        self.assertFalse(res["allowNewAnswer"])
        self.assertFalse(res["allowNewLegacyAnswer"])
        self.assertTrue(res["allowNewOfficialAnswer"])

        Answer.objects.filter(
            answer_section=section, author=self.get_my_user()
        ).delete()
        Answer.objects.create(
            answer_section=section,
            author=self.get_my_user(),
            text="Official",
            kind=Answer.AnswerKind.OFFICIAL,
        )
        res = self.get(f"/api/exam/answersection/{section.id}/")
        self.assertTrue(res["allowNewAnswer"])
        self.assertTrue(res["allowNewLegacyAnswer"])
        self.assertFalse(res["allowNewOfficialAnswer"])

    def count_section_queries(self, section):
        with CaptureQueriesContext(connection) as ctx:
            self.get(f"/api/exam/answersection/{section.id}/")
        return len(ctx.captured_queries)

    def test_section_queries_independent_of_answer_count(self):
        section = self.sections[0]
        single = self.count_section_queries(section)
        for i in range(3):
            answer = Answer.objects.create(
                answer_section=section,
                author=self.get_my_user(),
                text=f"Extra Answer {i}",
                kind=Answer.AnswerKind.OFFICIAL,
            )
            for j in range(3):
                Comment.objects.create(
                    answer=answer, author=self.get_my_user(), text=f"Extra {j}"
                )
        self.assertEqual(self.count_section_queries(section), single)
