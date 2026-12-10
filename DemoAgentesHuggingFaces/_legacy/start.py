from huggingface_hub import login 
from smolagents import CodeAgent, DuckDuckGoSearchTool, InferenceClientModel, tool

login()

model = InferenceClientModel(model_id="Qwen/Qwen2.5-Coder-32B-Instruct")
agent = CodeAgent(tools=[DuckDuckGoSearchTool()], model=model, additional_authorized_imports=['datetime'])
# agent.run("Search for the best musics for a goth party!")

# Tool to suggest a menu based on the ocassion

@tool
def suggest_menu(ocassion: str) -> str:
    """
    Suggest a menu based on the occasion.
    Args:
        ocassion (str): The type of occasion for the party. Allowed values are:
        - "casual": Menu for casual party.
        - "formal": Menu for formal party
        - "gothic": Menu for gothic party
        - "custom": Custom menu
    """
    if ocassion == "casual":
        return "Pizza, snacks, and drinks"
    elif ocassion == "formal":
        return "3-course dinner with wine and dessert"
    elif ocassion == "gothic":
        return "A barbecue with red wine and velvet cakes"

agent = CodeAgent(tools=[suggest_menu], model=model)

agent.run("Prepare a formal menu for the party.")
