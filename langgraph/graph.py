import os
import requests
import google.generativeai as genai
from dotenv import load_dotenv
from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, END, START
from langchain_core.tools import tool
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_tavily import TavilySearch


# Load API key
load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
TavilySearchApiKey=os.getenv("TRAVILY_API_KEY")


@tool()
def wheatherbot(city: str):
    """Returns the weather in a city"""
    url = f"https://wttr.in/{city}?format=%C+%t"
    response = requests.get(url)
    return {"weather": response.text}

@tool()
def travily_search_tool(searchTopic:str) :
    """Returns web search result"""
    tavily_search = TavilySearch(api_key=TavilySearchApiKey)
    
    search_results = TavilySearch(max_results=5)
    result=search_results.invoke(searchTopic)
    
    return {"webInfo": result}


tools = [wheatherbot,travily_search_tool]

llm=ChatGoogleGenerativeAI(model="gemini-2.0-flash")
llmWithTools = llm.bind_tools(tools)

class State(TypedDict):
    messages: Annotated[list, add_messages]
    weather:str 
    webInfo:str


# Create graph builder
graph = StateGraph(State)

def chatbot(state: State):
    systemPrompt="""You are a helpful assistant that can answer questions asked by the user, You do this in 4 steps: 
    1. Get the user's question
    2. Analyze the user's question and decide whether to use a tool, if needed make a tool call
    3. Get the answer analyse the answer 
    4. Give the answer to the user 
    """
    message = llmWithTools.invoke( state["messages"])
    assert len(message.tool_calls) <= 1
    return {"messages": [message]}


tool_node = ToolNode(tools=tools)
graph_builder = StateGraph(State)


graph_builder.add_node("chatbot", chatbot)
graph_builder.add_node("tools", tool_node)

graph_builder.add_edge(START, "chatbot")

graph_builder.add_conditional_edges(
    "chatbot",
    tools_condition,
)
graph_builder.add_edge("tools", "chatbot") 

graph_builder.add_edge("chatbot", END)
# Compile graph
graph = graph_builder.compile()

def stream_graph_updates(user_input: str):
    for event in graph.stream({"messages": [{"role": "user", "content": user_input}]}):
        for value in event.values():
            print("Assistant:", value["messages"][-1].content)


while True:
    try:
        user_input = input("User: ")
        if user_input.lower() in ["quit", "exit", "q"]:
            print("Goodbye!")
            break
        stream_graph_updates(user_input)
    except:
        # fallback if input() is not available
        user_input = "What do you know about LangGraph?"
        print("User: " + user_input)
        stream_graph_updates(user_input)
        break