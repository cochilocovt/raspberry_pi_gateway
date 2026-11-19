"""Quality summaries from completed, immutable simulator records."""
from math import isfinite
from statistics import mean, stdev

from eto_gateway.wire import CALIBRATION, RECIPES


def analyze(events):
    groups = {}
    for row in events:
        revision = row["revision"]
        calibration = row["calibration"]
        key = (row["recipe"], revision, calibration)
        group = groups.setdefault(key, dict(recipe=row["recipe"], revision=revision, calibration=calibration,
                                             attempted=0, priming=0, invalid=0, in_limit=0, out_of_limit=0,
                                             force_in_limit=0, dose_in_limit=0, paired=[],
                                             force=[], dose=[], by_run={}))
        if row["priming"]:
            group["priming"] += 1
            continue
        group["attempted"] += 1
        force, dose = row["force_n"], row["dose_g"]
        fixture = RECIPES.get(row["recipe"])
        limits = fixture if fixture and revision == fixture["revision"] and calibration == CALIBRATION else {}
        force_pass = force is not None and limits and limits["force"][0] <= force <= limits["force"][1]
        dose_pass = dose is not None and limits and limits["dose"][0] <= dose <= limits["dose"][1]
        group["force_in_limit"] += int(bool(force_pass))
        group["dose_in_limit"] += int(bool(dose_pass))
        if force is None or dose is None:
            group["invalid"] += 1
        elif limits:
            group["in_limit" if force_pass and dose_pass else "out_of_limit"] += 1

        run = group["by_run"].setdefault(row["run_id"], {})
        for metric, value in (("force", force), ("dose", dose)):
            previous = run.pop(metric, None)
            if value is None or not isfinite(value):
                continue
            moving = abs(value - previous[1]) if previous and previous[0] == row["stroke"] - 1 else None
            group[metric].append(dict(stroke=row["stroke"], run_id=row["run_id"], value=value, moving=moving))
            run[metric] = (row["stroke"], value)
        if force is not None and dose is not None:
            group["paired"].append([force, dose])
    for group in groups.values():
        del group["by_run"]
        for metric, unit in (("force", "N"), ("dose", "g")):
            points = group[metric]
            values = [point["value"] for point in points]
            ranges = [point["moving"] for point in points if point["moving"] is not None]
            average = mean(values) if values else None
            moving_mean = mean(ranges) if ranges else None
            spread = 3 * moving_mean / 1.128 if moving_mean is not None else None
            group[metric] = dict(points=points, unit=unit, n=len(values), mean=average,
                                 sd=stdev(values) if len(values) >= 2 else None,
                                 limits=[average - spread, average + spread] if spread is not None else None,
                                 moving_mean=moving_mean,
                                 moving_upper=3.267 * moving_mean if moving_mean is not None else None)
    return list(groups.values())
