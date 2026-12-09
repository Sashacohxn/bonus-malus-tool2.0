"""Scale configuration: loading, validation and transitions."""

from __future__ import annotations

import pytest

from bmtool.scales import ScaleError, load_scale_text

ALLIANZ_PCT = [30, 34, 38, 42, 46, 50, 55, 60, 65, 70, 80, 90, 100, 120, 140, 160, 200, 240]


def test_allianz_table_matches_general_conditions(allianz):
    assert list(allianz.percentages) == ALLIANZ_PCT
    assert allianz.n_levels == 18
    assert allianz.levels_up_per_claim == 4
    assert allianz.levels_down_per_claim_free_year == 1
    assert allianz.reimbursement_deadline_days == 30


def test_transitions_and_caps(allianz):
    assert allianz.up(5) == 9 and allianz.down(5) == 4
    assert allianz.up(16) == 18 and allianz.up(18) == 18  # cap at the top
    assert allianz.down(1) == 1  # floor at the bottom
    assert allianz.premium(5, 2000) == pytest.approx(920.0)  # level 5 pays CHF 920


def test_every_scale_file_loads(scales):
    assert "allianz_t" in scales and "system_z" in scales
    for sc in scales.values():
        if sc.usable:
            assert sc.n_levels == len(sc.percentages) >= 1


@pytest.mark.parametrize(
    "text, msg",
    [
        ("id: x\nname: x\ninsurer: x\nstatus: verified\npercentages: []\nlevels_up_per_claim: 1\nlevels_down_per_claim_free_year: 1", "non-empty"),
        ("id: x\nname: x\ninsurer: x\nstatus: verified\npercentages: [100, -5]\nlevels_up_per_claim: 1\nlevels_down_per_claim_free_year: 1", "> 0"),
        ("id: x\nname: x\ninsurer: x\nstatus: verified\npercentages: [100, abc]\nlevels_up_per_claim: 1\nlevels_down_per_claim_free_year: 1", "number"),
        ("id: x\nname: x\ninsurer: x\nstatus: verified\npercentages: [100]\nlevels_up_per_claim: -1\nlevels_down_per_claim_free_year: 1", "integer"),
        ("id: x\nname: x\nstatus: verified", "Missing"),
        ("just a string", "mapping"),
        ("a: [unclosed", "YAML"),
        ("id: x\nname: x\ninsurer: x\nstatus: maybe\npercentages: [100]\nlevels_up_per_claim: 1\nlevels_down_per_claim_free_year: 1", "status"),
        ("id: x\nname: x\ninsurer: x\nstatus: verified\nn_levels: 3\npercentages: [100, 90]\nlevels_up_per_claim: 1\nlevels_down_per_claim_free_year: 1", "n_levels"),
    ],
)
def test_invalid_scale_files_raise_clear_errors(text, msg):
    with pytest.raises(ScaleError, match=msg):
        load_scale_text(text)


@pytest.mark.parametrize("bad", [0, 19, -3, 2.5, "five", None])
def test_invalid_level_raises(allianz, bad):
    with pytest.raises(ScaleError):
        allianz.check_level(bad)
