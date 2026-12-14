import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.prompts import build_system_prompt


def test_prompt_for_tool_backends_allows_web_search():
    for task in ("destinations", "flights", "hotels", "carrental", "attractions"):
        prompt = build_system_prompt(task, allow_web_search=True)
        assert "web search" in prompt.lower()


def test_prompt_for_openjiuwen_native_does_not_ask_for_web_search():
    for task in ("destinations", "flights", "hotels", "carrental", "attractions", "itinerary"):
        prompt = build_system_prompt(task, allow_web_search=False)
        lowered = prompt.lower()
        assert "use web search" not in lowered
        assert "current real details" not in lowered
        assert "return only" in lowered
        assert "json" in lowered
