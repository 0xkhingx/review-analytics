from app.services.parsers import content_hash, to_canonical


def test_dedup_hash_stable():
    assert content_hash("  Great  Product! ") == content_hash("great product!")


def test_canonical_rejects_empty():
    try:
        to_canonical({"text": "  "}, 0)
        assert False, "should raise"
    except ValueError:
        pass


def test_canonical_maps_aliases():
    c = to_canonical({"body": "nice", "stars": "5", "user": "amy"}, 0)
    assert c["text"] == "nice" and c["rating"] == 5.0 and c["author"] == "amy"
