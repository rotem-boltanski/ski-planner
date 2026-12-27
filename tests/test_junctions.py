"""Runs are cut where another run or a lift meets them half-way."""

from ski_planner.junctions import cut_line, cut_runs

# about 77 m per 0.001 degrees of longitude here
LINE = [[6.700, 46.2, 2000], [6.704, 46.2, 1900], [6.708, 46.2, 1800]]


def run(points, **properties):
    return {"properties": {"uses": ["downhill"], **properties}, "geometry": {"type": "LineString", "coordinates": points}}


def test_cut_at_a_shared_point_and_inside_a_segment():
    assert cut_line(LINE, [[6.704, 46.2, 1900]]) == [LINE[:2], LINE[1:]]
    middle = [6.702, 46.2, 1950]
    assert cut_line(LINE, [middle]) == [[LINE[0], middle], [middle, *LINE[1:]]]


def test_several_cuts_stay_in_order_and_close_ones_become_one():
    a, b = [6.702, 46.2, 1950], [6.706, 46.2, 1850]
    assert cut_line(LINE, [b, a, [6.7021, 46.2, 1948]]) == [[LINE[0], a], [a, LINE[1], b], [b, LINE[2]]]


def test_no_cut_far_away_near_an_end_or_at_another_height():
    for point in ([6.704, 46.201, 1900], [6.7001, 46.2, 1998], [6.704, 46.2, 1950]):
        assert cut_line(LINE, [point]) == [LINE]


def test_a_run_that_ends_on_another_one_is_no_dead_end_any_more():
    side = run([[6.704, 46.203, 2050], [6.704, 46.2, 1900]], name="Side")
    pieces = cut_runs([run(LINE, name="Main"), side], [])
    ends = [(f["properties"]["name"], f["geometry"]["coordinates"][0][0], f["geometry"]["coordinates"][-1][0]) for f in pieces]
    assert ends == [("Main", 6.7, 6.704), ("Main", 6.704, 6.708), ("Side", 6.704, 6.704)]


def test_lifts_cut_runs_but_areas_and_snow_parks_stay_whole():
    lift = {"properties": {}, "geometry": {"type": "LineString", "coordinates": [[6.704, 46.2, 1900], [6.704, 46.21, 2300]]}}
    park, area = run(LINE), {"properties": {}, "geometry": {"type": "Polygon", "coordinates": [LINE]}}
    park["properties"]["uses"] = ["snow_park"]
    assert len(cut_runs([run(LINE), park, area], [lift])) == 4
