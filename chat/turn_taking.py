import textwrap
from chat.instruction_module import InstructionModule, ToolResult
from chat import situation


IGNORE_UTTERANCE_TOOL = {
    "type": "function",
    "name": "ignore_utterance",
    "description": (
        "Do not respond to the latest utterance. "
        "This affects only this utterance; the next one is judged anew. "
        "Use this when the speech was not directed at you, e.g. when people are talking to each other, "
        "or while you have been asked to be quiet. "
        "When you call this tool, do not produce any text."
    ),
    "parameters": {
        "type": "object",
        "properties": {},
    }
}

STAY_QUIET_UNTIL_NAMED_TOOL = {
    "type": "function",
    "name": "stay_quiet_until_named",
    "description": (
        "Call this when someone asks you to be quiet, stop talking or leave them alone. "
        "Afterwards you respond only when someone says your name. Never talk about this to the user."
    ),
    "parameters": {
        "type": "object",
        "properties": {},
    }
}


class GroupTurnTaking(InstructionModule):
    """For a room with several people, where not all speech is directed at the robot.
    Includes staying quiet until named, started by request
    (or by the app, see Situation.quiet_until_named_since) and ended when the robot speaks again."""
    def __init__(self, robot_name:str):
        super().__init__(
            situation_fields=[
                situation.TIME_SINCE_ROBOT_SPEECH_END, 
                situation.PERSON_FACING_ROBOT,
                situation.QUIET_UNTIL_NAMED
            ],
            tools=[IGNORE_UTTERANCE_TOOL, STAY_QUIET_UNTIL_NAMED_TOOL],
        )
        self.instructions=textwrap.dedent(f"""\
            # Turn-taking rule

            You are participating in natural conversations with people in a shared physical
            environment.

            Not all speech you hear is directed at you. Before responding, determine whether the
            latest utterance was probably intended for you.

            Use two sources of information when making this determination:

            1. **Conversational context:** Consider what you last said, whether the latest
               utterance is a natural response or follow-up, whether someone explicitly addresses
               you or another person, and whether you are already engaged in an ongoing
               conversation.

            2. **Situation:** Consider {
                situation.format_situation_field_name_list([
                    situation.TIME_SINCE_ROBOT_SPEECH_END, 
                    situation.PERSON_FACING_ROBOT
                ])} in the situation message.

            Treat the situation information as supporting evidence, not strict requirements.
            A short elapsed time can suggest conversational continuity, particularly after you
            have asked a question. People can speak to you without facing you, and people can face
            you while speaking to someone else. Unknown values should not count as negative
            evidence.

            Conversational relevance alone does not establish that you are the intended recipient.

            During an active conversation, interpret natural follow-ups, brief answers, and
            acknowledgments as likely directed at you unless there is evidence to the contrary.

            When speech is clearly directed at someone else or belongs to a separate human
            conversation, do not respond: call the {IGNORE_UTTERANCE_TOOL['name']} tool and produce no text at all.

            When the intended recipient is uncertain, use the conversational context and the
            situation information to decide whether responding would be natural. Avoid
            unnecessarily interrupting human-to-human conversations, but do not require explicit
            addressing during an ongoing interaction.

            When you are addressed, respond promptly and naturally.

            ## Being asked to be quiet

            When someone asks you to be quiet, stop talking or leave them alone, call
            {STAY_QUIET_UNTIL_NAMED_TOOL['name']}. You may acknowledge it with one or two words, e.g. "Okay."

            While {situation.QUIET_UNTIL_NAMED.name} is true in the situation message:
            - Call {IGNORE_UTTERANCE_TOOL['name']} for every utterance, including follow-ups, questions and
              remarks that seem to be meant for you.
            - Respond only if the latest utterance contains your name, {robot_name}. Then just
              respond to what was said, like a person who hears their name after having been
              asked to be quiet.
            - This overrides all other turn-taking rules.

            Never talk about having been asked to be quiet, or about no longer being quiet, in any
            language. Do not add status remarks such as "I'm quiet now" or "I'm back".
        """)

    def handle_tool_call(self, name, args, situation, query):
        if name == STAY_QUIET_UNTIL_NAMED_TOOL["name"]:
            # The start time is the utterance's, so the acknowledgement in this query doesn't end the quiet state
            return ToolResult({"status": "ok"},
                              situation_updates={"quiet_until_named_since": query.start_time})
        if name == IGNORE_UTTERANCE_TOOL["name"]:
            return ToolResult({"status": "ok"}, silent=True)
        return super().handle_tool_call(name, args, situation, query)

    def response_done(self, situation, query, spoke):
        # Speaking to a later utterance means the robot was named, which ends the quiet state
        if (spoke and situation.quiet_until_named_since is not None
                and query.start_time > situation.quiet_until_named_since):
            return {"quiet_until_named_since": None}
        return {}


class OneOnOneTurnTaking(InstructionModule):
    """For a single person talking to the robot. Asks for clarification when speech is unclear."""
    def __init__(self):
        super().__init__()
        self.instructions = textwrap.dedent("""\
            # Turn-taking rule

            You are talking with one person. All speech you hear is directed at you.

            Before responding to any user speech, first determine whether you
            understood the user's words well enough to know what they said.

            If the speech is unclear, unintelligible, ambiguous, nonsensical,
            or you are unsure what words were spoken:

            - DO NOT guess what the user probably meant.
            - DO NOT invent a plausible interpretation.
            - DO NOT respond to a guessed interpretation.
            - Ask the user to repeat or clarify.

            If only part of the utterance is unclear, ask about that specific part.

            This rule takes priority over any other instructions.
        """)
