"""Garmin Connect MCP server.

Exposes Garmin health data (steps, sleep, heart rate, activities) as MCP tools
for Claude Desktop. Authentication uses saved OAuth tokens in ~/.garminconnect —
run `python garmin_login.py` once to create them.
"""

import json
import os

from garminconnect import Garmin
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Garmin Connect Server")

TOKEN_STORE = os.environ.get("GARMINTOKENS", "~/.garminconnect")

# Cache the client across tool calls so we don't re-authenticate every time.
_client: Garmin | None = None


def get_garmin_client() -> Garmin:
    global _client
    if _client is None:
        client = Garmin()
        client.login(TOKEN_STORE)
        _client = client
    return _client


def _run(fetch) -> str:
    """Call a fetch function against the Garmin client and format the result."""
    global _client
    try:
        result = fetch(get_garmin_client())
        return json.dumps(result, indent=2, default=str)
    except FileNotFoundError:
        return (
            "Not logged in to Garmin. Run `python garmin_login.py` in the "
            "garmin-mcp folder once to save your login tokens, then try again."
        )
    except Exception as e:
        # Token may have expired mid-session; drop the cached client so the
        # next call re-reads the token store.
        _client = None
        return f"Error fetching Garmin data: {e}"


@mcp.tool()
def get_daily_steps(date_string: str) -> str:
    """Get total step count for a specific date. Date format: YYYY-MM-DD."""

    def fetch(client: Garmin):
        stats = client.get_stats(date_string)
        return {
            "date": date_string,
            "totalSteps": stats.get("totalSteps", 0),
            "dailyStepGoal": stats.get("dailyStepGoal"),
        }

    return _run(fetch)


@mcp.tool()
def get_daily_summary(date_string: str) -> str:
    """Get the full daily summary for a date: steps, calories, distance,
    floors climbed, intensity minutes, resting heart rate, stress, and
    body battery. Date format: YYYY-MM-DD."""

    def fetch(client: Garmin):
        stats = client.get_stats(date_string)
        keys = [
            "totalSteps",
            "dailyStepGoal",
            "totalKilocalories",
            "activeKilocalories",
            "totalDistanceMeters",
            "floorsAscended",
            "moderateIntensityMinutes",
            "vigorousIntensityMinutes",
            "restingHeartRate",
            "minHeartRate",
            "maxHeartRate",
            "averageStressLevel",
            "bodyBatteryHighestValue",
            "bodyBatteryLowestValue",
            "sleepingSeconds",
        ]
        return {"date": date_string, **{k: stats.get(k) for k in keys}}

    return _run(fetch)


@mcp.tool()
def get_sleep(date_string: str) -> str:
    """Get sleep data for a date: total sleep time, deep/light/REM/awake
    breakdown, and sleep score. Date format: YYYY-MM-DD."""

    def fetch(client: Garmin):
        data = client.get_sleep_data(date_string)
        daily = data.get("dailySleepDTO", {}) or {}
        scores = daily.get("sleepScores", {}) or {}
        return {
            "date": date_string,
            "sleepTimeHours": round((daily.get("sleepTimeSeconds") or 0) / 3600, 2),
            "deepSleepHours": round((daily.get("deepSleepSeconds") or 0) / 3600, 2),
            "lightSleepHours": round((daily.get("lightSleepSeconds") or 0) / 3600, 2),
            "remSleepHours": round((daily.get("remSleepSeconds") or 0) / 3600, 2),
            "awakeHours": round((daily.get("awakeSleepSeconds") or 0) / 3600, 2),
            "sleepScore": (scores.get("overall") or {}).get("value"),
            "sleepStart": daily.get("sleepStartTimestampLocal"),
            "sleepEnd": daily.get("sleepEndTimestampLocal"),
        }

    return _run(fetch)


@mcp.tool()
def get_heart_rate(date_string: str) -> str:
    """Get heart rate summary for a date: resting, min, max, and last
    seven days average resting HR. Date format: YYYY-MM-DD."""

    def fetch(client: Garmin):
        data = client.get_heart_rates(date_string)
        return {
            "date": date_string,
            "restingHeartRate": data.get("restingHeartRate"),
            "minHeartRate": data.get("minHeartRate"),
            "maxHeartRate": data.get("maxHeartRate"),
            "lastSevenDaysAvgRestingHeartRate": data.get(
                "lastSevenDaysAvgRestingHeartRate"
            ),
        }

    return _run(fetch)


@mcp.tool()
def get_recent_activities(limit: int = 5) -> str:
    """Get the user's most recent recorded activities (runs, rides, walks,
    workouts, etc.) with distance, duration, pace, and heart rate."""

    def fetch(client: Garmin):
        activities = client.get_activities(0, limit)
        results = []
        for a in activities:
            distance_m = a.get("distance") or 0
            duration_s = a.get("duration") or 0
            entry = {
                "name": a.get("activityName"),
                "type": (a.get("activityType") or {}).get("typeKey"),
                "startTime": a.get("startTimeLocal"),
                "distanceKm": round(distance_m / 1000, 2),
                "durationMinutes": round(duration_s / 60, 1),
                "calories": a.get("calories"),
                "averageHR": a.get("averageHR"),
                "maxHR": a.get("maxHR"),
            }
            if distance_m and duration_s:
                pace_s_per_km = duration_s / (distance_m / 1000)
                entry["pacePerKm"] = f"{int(pace_s_per_km // 60)}:{int(pace_s_per_km % 60):02d}"
            results.append(entry)
        return results

    return _run(fetch)


@mcp.tool()
def get_stress(date_string: str) -> str:
    """Get stress and body battery data for a date. Date format: YYYY-MM-DD."""

    def fetch(client: Garmin):
        data = client.get_stress_data(date_string)
        return {
            "date": date_string,
            "avgStressLevel": data.get("avgStressLevel"),
            "maxStressLevel": data.get("maxStressLevel"),
        }

    return _run(fetch)


if __name__ == "__main__":
    mcp.run()
