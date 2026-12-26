"""NLP resource loading: must work offline from pre-installed (zipped) corpora."""

import nltk
import pytest

from app.services import text_processing as tp
from tests.conftest import override_settings


@pytest.fixture
def fresh_nlp_state(monkeypatch):
    saved = dict(tp._state)
    tp._state.update(stopwords=None, lemmatizer=None, backend=None)
    tp.lemmatize.cache_clear()
    yield
    tp._state.update(saved)
    tp.lemmatize.cache_clear()


def _wordnet_installed() -> bool:
    for name in ("corpora/wordnet", "corpora/wordnet.zip"):
        try:
            nltk.data.find(name)
            return True
        except LookupError:
            pass
    return False


@pytest.mark.skipif(not _wordnet_installed(), reason="NLTK WordNet not installed")
def test_installed_zipped_wordnet_is_used_offline_without_downloading(fresh_nlp_state, monkeypatch):
    """Regression: zipped corpora were reported missing, so offline containers fell back silently."""

    def no_network(*args, **kwargs):
        raise AssertionError("nltk.download must not be called when the corpus is installed")

    monkeypatch.setattr(nltk, "download", no_network)
    with override_settings(nltk_auto_download=False):
        assert tp.init_nlp() == "nltk-wordnet"
    assert tp.lemmatize("pipelines") == "pipeline"


def test_missing_corpora_fall_back_to_rule_based(fresh_nlp_state, monkeypatch):
    def not_found(resource, *args, **kwargs):
        raise LookupError(resource)

    monkeypatch.setattr(nltk.data, "find", not_found)
    with override_settings(nltk_auto_download=False):
        assert tp.init_nlp() == "rule-based"
    assert tp.lemmatize("libraries") == "library"
    assert "the" in tp._stopwords()
