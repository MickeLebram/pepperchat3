import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import dataclasses
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Deque, List, Optional, Tuple
from chat.query import Query

class SituationField:
    """What is going on around and with the robot when a query starts.
    Kept up to date by the app. None means unknown."""
    _name = ""
    _description = ""
    _value = None
    @classmethod
    def _setup(cls, name, description, value = None):
        cls._name=name
        cls._description=description
        cls._value = value
    @classmethod
    def _on_query_start(cls, query:Query):
        pass
    @classmethod
    def get_name(cls):
        return cls._name
    @classmethod
    def get_description(cls):
        return cls._description
    @classmethod
    def get_value(cls):
        return cls._value


class TimeSinceRobotSpeechEnd(SituationField):
    _speech_end_time: float = None
    @classmethod
    def _on_query_start(cls, query:Query):
        cls._value = None if cls._speech_end_time is None else max(0.0, query.start_time - cls._speech_end_time)
    @classmethod
    def speech_ended(cls):
        cls._speech_end_time = time.time()
TimeSinceRobotSpeechEnd._setup(
    "time_since_robot_speech_end_seconds",
    "The elapsed time in seconds between the end of your last spoken turn and the beginning of the latest human utterance."
)


class PersonFacingRobot(SituationField):
    _get_facing_fraction = None
    _lead_in_seconds = 1.0
    @classmethod
    def set_provider(cls, cbk):
        cls._get_facing_fraction = cbk
    @classmethod
    def _on_query_start(cls, query):
        cls._value = None if cls._get_facing_fraction else cls._get_facing_fraction(query.start_time - cls._lead_in_seconds, time.time())
PersonFacingRobot._setup(
    "person_facing_robot_fraction",
    ("The fraction of time, from 0.0 to 1.0, that a person was facing you during the latest human utterance and the moment just before it. "
    "Detection can miss faces, so low values are weaker evidence than high ones.")

)

class QuietUntilNamed(SituationField):
    @classmethod
    def set_enabled(cls, enable:bool):
        cls._value = enable
QuietUntilNamed._setup(
    "quiet_until_named",
    "Whether you have been asked to be quiet, in words or in some other way, and have not been addressed by name since.",
)


def format_situation_instructions(fields:List[SituationField]) -> str:
    lines = [
        "# Situation",
        "",
        "After each human utterance, a system message describes the current situation. It contains:",
    ]
    lines += [f"- {f.get_name()}: {f.get_description()}" for f in fields]
    lines += [
        "A value of unknown means the information is not available.",
        "",
        "The situation information is background awareness. Values come from sensors and may be inaccurate.",
        "",
        "Use each value only for the purpose described in the sections that refer to it.",
        "",
        "Do not mention the situation message, its field names or its values unless the user asks about what you perceive.",
        "",
        "Use only the situation information provided. Do not attempt to obtain missing information through tools or other actions.",
    ]
    return "\n".join(lines)


def _format_value(value) -> str:
    if value is None:
        return "unknown"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float):
        return f"{value:.1f}"
    return str(value)


def format_situation_message(fields:List[SituationField], query:Query) -> str:
    values = []
    for f in fields:
        try:
            f._on_query_start(query)
            value = f.get_value()
        except Exception:
            value = None
        values.append(f"{f.get_name()}={_format_value(value)}")
    return "Situation at the latest human utterance: " + "; ".join(values) + "."

def format_situation_field_name_list(fields:List[SituationField]):
    names = [sf.get_name() for sf in fields]
    if not names:
        return ""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]