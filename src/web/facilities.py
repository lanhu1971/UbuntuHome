"""Prepare single-stage facility alternatives for the dashboard."""

from ..FacLoca.facility_location import solve_facility_location


def example():
    sites = [
        ("West", 2, 4, 15, 130), ("North", 6, 2, 14, 120),
        ("Central", 7, 5, 24, 175), ("East", 12, 3, 16, 130),
        ("South", 10, 8, 16, 145),
    ]
    points = [(1, 2), (3, 1), (1, 6), (4, 7), (5, 4), (8, 1),
              (11, 1), (13, 5), (12, 7), (8, 7), (6, 9), (10, 4)]
    facilities = [dict(id=name, lon=135.46+x*.006, lat=34.73-y*.005,
                       capacity=cap, fixed_cost=fixed) for name, x, y, cap, fixed in sites]
    customers = [dict(id=f"C{i+1:02}", lon=135.46+x*.006, lat=34.73-y*.005,
                      demand=2+i % 4) for i, (x, y) in enumerate(points)]
    costs = {c["id"]: {name: 3*(abs(x-a)+abs(y-b)) for name, a, b, _, _ in sites}
             for c, (x, y) in zip(customers, points, strict=True)}
    return dict(facilities=facilities, customers=customers, unit_transport_cost=costs, p=2)


def alternatives(data=None):
    sample = data is None
    if sample:
        data = example()
    for point in data["facilities"] + data["customers"]:
        for key, limit in (("lon", 180), ("lat", 90)):
            v = point.get(key)
            if type(v) not in (int, float) or not -limit <= v <= limit:
                raise ValueError(f"Invalid facility scenario coordinate: {key}")
    # Bound startup work for large user-supplied models.
    counts = range(1, len(data["facilities"]) + 1) if sample else [data["p"]]
    return {
        "sample": sample, "sites": data["facilities"], "customers": data["customers"],
        "p": data["p"], "capacitated": solve_facility_location(data, "capacitated"),
        "median": [solve_facility_location(data | {"p": p}, "p-median") | {"p": p}
                   for p in counts],
    }
