import pytest

from verba_loop.graph import Topic
from verba_loop.profile import AuthorProfile


@pytest.fixture
def profile() -> AuthorProfile:
    return AuthorProfile(
        tone_of_voice="bezpośredni, techniczny",
        style_rules=["Pisz krótkimi zdaniami.", "Unikaj strony biernej."],
        banned_phrases=["game changer", "w dzisiejszych czasach"],
        sample_excerpts=["Próbka pierwsza.", "Próbka druga."],
    )


@pytest.fixture
def topic() -> Topic:
    return Topic(
        title="Checkpointy w LangGraph",
        angle="Checkpointer to dziennik stanu, a nie cache.",
        outline=["Problem", "Rozwiązanie"],
    )
