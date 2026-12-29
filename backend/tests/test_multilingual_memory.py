from app.services.document_memory import keyword_embedding, semantic_score


def test_multilingual_search():
    assert semantic_score("தமிழ் invoice", "தமிழ்") == 0.5
    assert semantic_score("தமிழ்", "தமிழன்") == 0
    assert keyword_embedding("CAFE\u0301 １２３") == keyword_embedding("café 123")
