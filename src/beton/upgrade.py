"""Bring along what an older Beton saved.

Mood and energy were the only ratings, and the evening review had steps to switch off.
"""

from sqlalchemy import Connection, inspect, text

OLD_RATINGS = {"mood": "Mood", "energy": "Energy"}


def upgrade_database(connection: Connection) -> None:
    if not inspect(connection).has_table("dayrating"):
        return
    for column, rating in OLD_RATINGS.items():
        connection.execute(
            text(
                f"INSERT OR REPLACE INTO score (day, rating, score) SELECT day, '{rating}', "
                f"{column} FROM dayrating WHERE {column} IS NOT NULL"
            )
        )
    connection.execute(
        text(
            "INSERT OR REPLACE INTO sleep (day, hours) "
            "SELECT day, sleep FROM dayrating WHERE sleep IS NOT NULL"
        )
    )
    connection.execute(text("DROP TABLE dayrating"))


def upgrade_export(tables: dict[str, list[dict]]) -> None:
    for row in tables.pop("dayrating", []):
        for column, rating in OLD_RATINGS.items():
            if row.get(column) is not None:
                score = {"day": row["day"], "rating": rating, "score": row[column]}
                tables.setdefault("score", []).append(score)
        if row.get("sleep") is not None:
            tables.setdefault("sleep", []).append({"day": row["day"], "hours": row["sleep"]})


def upgrade_settings(values: dict) -> dict:
    used = [rating for switch, rating in OLD_RATINGS.items() if values.get(switch, True)]
    review = values.get("review_questions", True) or values.get("review_tomorrow", True)
    return {"ratings": used, "review": review} | values
