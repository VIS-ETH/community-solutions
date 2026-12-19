from myauth.models import MyUser
from testing.tests import ComsolTestExamData


class TestScoreboard(ComsolTestExamData):
    def test_userinfo(self):
        for user in self.users:
            res = self.get("/api/scoreboard/userinfo/{}/".format(user["username"]))
            self.assertEqual(res["username"], user["username"])

    def test_top(self):
        for ty in [
            "score",
            "score_answers",
            "score_comments",
            "score_cuts",
            "score_legacy",
        ]:
            res = self.get(f"/api/scoreboard/top/{ty}/")
            self.assertEqual(len(res), min(10, len(self.users)))

    def test_display_name(self):
        for i, (first, last, expected) in enumerate(
            [("A", "B", "A B"), ("A", "", "A"), ("", "B", "B"), ("", "", "user3")]
        ):
            user = MyUser.objects.create(
                username=f"user{i}", first_name=first, last_name=last
            )
            self.assertEqual(user.displayname(), expected)
            top = self.get("/api/scoreboard/top/score/")
            names = {entry["username"]: entry["displayName"] for entry in top}
            self.assertEqual(names[user.username], expected)


# TODO check whether the returned values make sense (i.e. the scores are calculated correctly
