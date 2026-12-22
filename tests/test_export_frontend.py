from fp.export_frontend import likely_scores, normalise_team, season_label


def test_likely_scores_agree_with_outcome():
    home, draw, away = likely_scores(1.8, 1.1)
    assert home[0] > home[1]
    assert draw[0] == draw[1]
    assert away[0] < away[1]


def test_names_and_labels():
    assert normalise_team("Hull City AFC") == "Hull City"
    assert normalise_team("AFC Bournemouth") == "AFC Bournemouth"
    assert season_label("2627") == "2026/27"
