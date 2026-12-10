from langchain_community.docstore.document import Document 
from langchain_text_splitters import RecursiveCharacterTextSplitter
from smolagents import Tool 
from langchain_community.retrievers import BM25Retriever 
from smolagents import CodeAgent, InferenceClientModel

search_tool = DuckDuckGoSearchTool()
model = InferenceClientModel(model_id="Qwen/Qwen2.5-Coder-32B-Instruct")

agent = CodeAgent(
    model=model,
    tools=[search_tool]
)

response = agent.run(
    "Search for luxury superhero-themed party ideas, including decorrations, entertainment, and catering."
)