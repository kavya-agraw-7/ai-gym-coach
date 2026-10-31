def test_get_or_create_user_is_idempotent(temp_db):
    first = temp_db.get_or_create_user("kavya")
    second = temp_db.get_or_create_user("kavya")
    assert first["id"] == second["id"]
    assert temp_db.get_or_create_user("other")["id"] != first["id"]


def test_add_exercise_merges_same_day(temp_db):
    user = temp_db.get_or_create_user("kavya")
    temp_db.add_exercise(user["id"], "Squats", 10, 1, 30)
    temp_db.add_exercise(user["id"], "Squats", 10, 1, 25)
    temp_db.add_exercise(user["id"], "Lunges", 8, 1, 20)

    rows = {r["exercise_name"]: r for r in temp_db.get_users_exercises(user["id"])}
    assert (rows["Squats"]["reps"], rows["Squats"]["sets"], rows["Squats"]["time"]) == (20, 2, 55)
    assert rows["Lunges"]["reps"] == 8


def test_history_is_per_user(temp_db):
    a = temp_db.get_or_create_user("a")
    b = temp_db.get_or_create_user("b")
    temp_db.add_exercise(a["id"], "Squats", 5, 1, 10)
    assert temp_db.get_users_exercises(b["id"]) == []
