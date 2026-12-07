import json

import pytest

from inventory.collector.rules import load_rules
from inventory.web.migration import node_role_group, site_overview


@pytest.mark.parametrize(
    ("roles", "group"),
    [
        (["control-plane", "etcd", "master"], "control_plane"),
        (["controlplane"], "control_plane"),  # RKE1 label
        (["etcd"], "control_plane"),
        (["worker"], "worker"),
        ([], "worker"),  # unlabelled, as on EKS/AKS/GKE
        (None, "worker"),
        (["gpu"], "worker"),
        (["control-plane", "etcd", "master", "worker"], "mixed"),
        (["etcd", "worker"], "mixed"),
    ],
)
def test_node_role_group(roles, group):
    assert node_role_group(roles) == group


def _node(conn, site, name, roles):
    data = {} if roles is None else {"roles": roles}
    conn.execute(
        "INSERT INTO resources (site, cluster_id, kind, name, data, hash, last_seen_run) VALUES (?, 'c1', 'nodes', ?, ?, '', 1)",
        (site, name, json.dumps(data)),
    )


def test_site_overview_node_role_totals(db, settings):
    for i, roles in enumerate([["control-plane", "etcd", "master"], ["etcd"], ["worker"], [], None,
                               ["control-plane", "etcd", "master", "worker"]]):  # fmt: skip
        _node(db, "a", f"n{i}", roles)
    _node(db, "b", "other", ["worker"])
    db.commit()
    rules = load_rules(settings)
    t = site_overview(db, rules)["totals"]
    assert (t["nodes"], t["control_plane_nodes"], t["worker_nodes"], t["mixed_nodes"]) == (7, 2, 4, 1)
    t = site_overview(db, rules, site="a")["totals"]
    assert (t["nodes"], t["control_plane_nodes"], t["worker_nodes"], t["mixed_nodes"]) == (6, 2, 3, 1)
    assert t["control_plane_nodes"] + t["worker_nodes"] + t["mixed_nodes"] == t["nodes"]
