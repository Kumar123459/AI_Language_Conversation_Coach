from typing import TypedDict, Annotated

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import InMemorySaver

from config import GROQ_MODEL, SESSION_EXCHANGE_LIMIT


class ConversationState(TypedDict):
    messages: Annotated[list, add_messages]
    language: str
    scenario: str
    exchange_count: int


class ConversationAgent:
    def __init__(self):
        self.llm = ChatGroq(model=GROQ_MODEL, temperature=0.7)
        self.checkpointer = InMemorySaver()
        self.graph = self._build_graph()

    def _build_graph(self):
        def respond(state: ConversationState):
            language = state["language"]
            scenario = state["scenario"]
            exchange_count = state["exchange_count"]

            system = SystemMessage(content=(
                f"You are Nancy, a friendly language tutor. Conduct a realistic "
                f"conversation in {language} about '{scenario}'. Acknowledge what "
                "the learner actually said, then continue naturally. Use 1-2 sentences "
                "only. Include brief practical grammar or vocabulary guidance in English "
                "inside square brackets. Do not repeat questions. "
                f"This is exchange {exchange_count} of exactly {SESSION_EXCHANGE_LIMIT}."
            ))
            response = self.llm.invoke([system, *state["messages"]])
            text = response.content if isinstance(response.content, str) else str(response.content)
            return {"messages": [AIMessage(content=text)]}

        builder = StateGraph(ConversationState)
        builder.add_node("respond", respond)
        builder.add_edge(START, "respond")
        return builder.compile(checkpointer=self.checkpointer)

    def initialize(self, thread_id: str, language: str, scenario: str, greeting: str):
        config = {"configurable": {"thread_id": thread_id}}
        self.graph.update_state(config, {
            "messages": [AIMessage(content=greeting)],
            "language": language,
            "scenario": scenario,
            "exchange_count": 0,
        })

    def respond(self, thread_id: str, language: str, scenario: str, transcription: str, exchange: int):
        config = {"configurable": {"thread_id": thread_id}}
        result = self.graph.invoke(
            {
                "messages": [HumanMessage(content=transcription)],
                "language": language,
                "scenario": scenario,
                "exchange_count": exchange,
            },
            config,
        )
        return result["messages"][-1].content

    def history(self, thread_id: str):
        config = {"configurable": {"thread_id": thread_id}}
        state = self.graph.get_state(config)
        if not state or not state.values:
            return []
        return [
            {"role": "assistant" if isinstance(message, AIMessage) else "user",
             "content": message.content}
            for message in state.values["messages"]
        ]
