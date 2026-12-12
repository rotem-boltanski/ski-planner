import json

import pytest

from ski_planner.graph import GraphFormatError, load_graph


def make_valid_data():
    return {
        "nodes": [
            {"id": "a", "name": "Base", "elevation": 1000},
            {"id": "b", "name": "Top", "elevation": 2000},
        ],
        "edges": [
            {
                "from": "a",
                "to": "b",
                "type": "lift",
                "lift_type": "gondola",
                "difficulty": None,
                "minutes": 8,
                "status": "open",
            }
        ],
    }


def write_json(tmp_path, data):
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(data))
    return path


def test_loads_valid_graph(tmp_path):
    graph = load_graph(write_json(tmp_path, make_valid_data()))

    assert len(graph.nodes) == 2
    assert graph.nodes["a"].name == "Base"
    assert len(graph.edges) == 1
    assert graph.edges[0].source == "a"
    assert graph.edges[0].target == "b"
    assert graph.edges[0].minutes == 8
    assert graph.edges[0].status == "open"


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_graph(tmp_path / "does_not_exist.json")


def test_invalid_json_raises(tmp_path):
    path = tmp_path / "graph.json"
    path.write_text("{this is not json")

    with pytest.raises(GraphFormatError):
        load_graph(path)


def test_node_missing_required_field_raises(tmp_path):
    data = make_valid_data()
    del data["nodes"][0]["id"]

    with pytest.raises(GraphFormatError):
        load_graph(write_json(tmp_path, data))


def test_duplicate_node_id_raises(tmp_path):
    data = make_valid_data()
    data["nodes"][1]["id"] = "a"

    with pytest.raises(GraphFormatError):
        load_graph(write_json(tmp_path, data))


def test_edge_to_unknown_node_raises(tmp_path):
    data = make_valid_data()
    data["edges"][0]["to"] = "nowhere"

    with pytest.raises(GraphFormatError):
        load_graph(write_json(tmp_path, data))


def test_invalid_status_raises(tmp_path):
    data = make_valid_data()
    data["edges"][0]["status"] = "maybe"

    with pytest.raises(GraphFormatError):
        load_graph(write_json(tmp_path, data))


def test_non_positive_minutes_raises(tmp_path):
    data = make_valid_data()
    data["edges"][0]["minutes"] = 0

    with pytest.raises(GraphFormatError):
        load_graph(write_json(tmp_path, data))
