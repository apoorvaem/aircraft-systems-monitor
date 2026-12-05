# Tests for the manual search and the assistant.
from app.assistant import NOT_FOUND_MESSAGE, answer_question
from app.retrieval import ManualSearch, get_words
from .conftest import ADMIN, VIEWER


# Common words should be removed and a final "s" or "ing" should be cut off.
def test_get_words_removes_common_words_and_endings():
    assert get_words("What is the engine overheating?") == ["engine", "overheat"]
    assert get_words("pumps") == ["pump"]


# The manual should load into several passages that each know their page number.
def test_manual_loads_passages():
    search = ManualSearch()
    assert len(search.passages) >= 6
    assert search.passages[0].page_number == 1


# A question about overheating should find the engine overheat page first.
def test_search_finds_the_engine_overheat_page():
    results = ManualSearch().search("What should I do if the engine is overheating?")
    assert results[0]["page"] == 1


# A question about fuel pressure should find the fuel pressure page first.
def test_search_finds_the_fuel_pressure_page():
    results = ManualSearch().search("Why is the fuel pressure low?")
    assert results[0]["page"] == 4


# A question that has nothing to do with the manual should find nothing.
def test_search_finds_nothing_for_an_unrelated_question():
    assert ManualSearch().search("how do I bake a pizza") == []


# Without an API key the answer is the best passage from the manual, with its page number.
def test_answer_uses_the_manual_and_cites_the_page(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    result = answer_question("What happens when there is a power failure?")
    assert result["used_language_model"] is False
    assert "[Page 3" in result["answer"]
    assert result["sources"][0]["page"] == 3


# If the manual does not have an answer, the assistant should say so instead of making something up.
def test_answer_says_when_the_manual_has_no_answer(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    result = answer_question("how do I bake a pizza")
    assert result["answer"] == NOT_FOUND_MESSAGE
    assert result["sources"] == []


# The endpoint needs an API key, and a viewer is allowed to ask questions.
def test_ask_endpoint_needs_a_key_and_works_for_a_viewer(client):
    body = {"question": "What should I do if the engine is overheating?"}
    assert client.post("/assistant/ask", json=body).status_code == 401

    response = client.post("/assistant/ask", json=body, headers=VIEWER)
    assert response.status_code == 200
    assert response.json()["sources"][0]["page"] == 1


# When a device id is given, the open events on that device should be used to help find the right page.
def test_ask_endpoint_uses_the_open_events_of_a_device(client):
    device_id = client.post("/devices", json={"name": "FSM-001"}, headers=ADMIN).json()["id"]
    client.post("/devices/" + str(device_id) + "/readings",
                json={"sensor": "fuel_pressure_psi", "value": 0}, headers=ADMIN)

    response = client.post("/assistant/ask", json={"question": "What should I do?", "device_id": device_id},
                           headers=VIEWER)
    assert response.status_code == 200
    assert response.json()["sources"][0]["page"] == 4


# A device that does not exist should give a 404, and a question that is too short should be rejected.
def test_ask_endpoint_rejects_bad_requests(client):
    response = client.post("/assistant/ask", json={"question": "What now?", "device_id": 999}, headers=VIEWER)
    assert response.status_code == 404
    assert client.post("/assistant/ask", json={"question": "x"}, headers=VIEWER).status_code == 422


# A fake response that is used to test the language model path without calling the real service.
class FakeResponse:

    def raise_for_status(self):
        pass

    def json(self):
        return {"content": [{"text": "Restore electrical power first. [Page 3]"}]}


# When an API key is set, the answer should come from the language model and still list the sources.
def test_answer_uses_the_language_model_when_a_key_is_set(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr("app.assistant.httpx.post", lambda *args, **kwargs: FakeResponse())
    result = answer_question("What happens when there is a power failure?")
    assert result["used_language_model"] is True
    assert result["answer"] == "Restore electrical power first. [Page 3]"
    assert result["sources"][0]["page"] == 3


# If the language model call fails, the assistant should fall back to the manual passage.
def test_answer_falls_back_to_the_manual_if_the_call_fails(monkeypatch):
    def broken_call(*args, **kwargs):
        raise RuntimeError("no connection")

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr("app.assistant.httpx.post", broken_call)
    result = answer_question("What happens when there is a power failure?")
    assert result["used_language_model"] is False
    assert "[Page 3" in result["answer"]
