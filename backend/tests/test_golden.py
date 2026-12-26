"""Regression guard: refactors must not move any published TF-IDF score.

tests/golden_tfidf_scores.json holds [overall, semantic, keyword] for every
sample candidate against every job template, captured before the v1.1
refactor. These are the numbers in the README and benchmark notes.
"""

import json
from pathlib import Path

import pytest

from app.data.sample_data import JOB_TEMPLATES
from app.services.text_processing import init_nlp

GOLDEN = json.loads((Path(__file__).parent / "golden_tfidf_scores.json").read_text())


@pytest.mark.parametrize("template", JOB_TEMPLATES, ids=lambda t: t["id"])
def test_scores_match_golden_file(screen, sample_pdfs, template):
    # Lemmatisation changes token counts, so the golden values are specific to WordNet.
    assert init_nlp() == "nltk-wordnet", (
        "Golden scores were captured with the NLTK WordNet lemmatiser. Install it with: "
        "python -m nltk.downloader stopwords wordnet omw-1.4"
    )
    events = screen(template["description"], sample_pdfs)
    got = {
        e["id"]: [e["candidate"]["scores"][k] for k in ("overall", "semantic", "keyword")]
        for e in events
        if e["event"] == "result"
    }
    assert got == GOLDEN[template["id"]]
