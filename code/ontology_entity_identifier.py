
from pydantic import BaseModel
from typing import Any, Dict, List, Optional

from base_logger import logger, wrap_try_catch, config
from ollama_handler import ollama_chat

from ollama import Client
from prompt_reader import read_prompt_from_xlsx, PROMPT_CATALOG

# -------------------------
# Data Models
# -------------------------

class KnownEntitiesList(BaseModel):
    entities: List[str]


# -------------------------
# Helper Functions
# -------------------------


def process_input_string(input_string:str=None) -> str:
    """
    Takes a string as input, and validates it.
    
    Args:
        input_string: The input to process
        
    Returns:
        str or None: Clean string
    """
    if not isinstance(input_string, str):
            return None
            
    if input_string is None or not input_string.strip():
        return None
        
    return input_string.strip()


@wrap_try_catch()
def ollama_ontology_indentify(input_query: Dict[str, Any] = None, client: Client = None, connection=None) -> Optional[Dict[str, Any]]:
    """
    Analyze a task string using Ollama API and return structured data.
    
    This function processes an input string through a structured analysis pipeline,
    validates inputs, creates an Ollama client, and fetches structured response
    using the configured model and system prompt.
    
    Args:
        input_query (Dict[str, Any]: The input string to analyze, containing:
            - text: Text to be analyzed
            - ontology: Definition of what the ontology studies
        client (ollama.Client): Client with a valid ollama connection
            
    Returns:
        Dict[str, Any] or None: Structured analysis result if successful, None otherwise
        
    Raises:
        RuntimeError: When input validation fails or configuration is missing
        Exception: When Ollama API calls fail
        
    Example:
        >>> input = {
        ...     "text": "Ceiling humidity Apt 123",
        ...     "ontology": "The Damage Topology Ontology (DOT) allows the definition of damage representations and their relations with other damages and affected construction components"
        ... }
        >>> client = ollama.Client(
        ...       host='http://ollama:11434',
        ...       headers={'x-some-header': 'some-value'}
        ... )
        >>> result = ollama_task_analyzer("Elévation plancher haut RDC", client)
    """
    
    # Validate input
    if not isinstance(input_query, dict):
        raise RuntimeError(f"Invalid input. Expected dict, got {type(input_query).__name__}") from None
    
    if not input_query:
        raise RuntimeError("Input dictionary cannot be empty") from None
    
    # Check required configuration keys
    required_keys = ["text", "ontology"]
    missing_keys = [key for key in required_keys if key not in input_query]
    if missing_keys:
        raise RuntimeError(f"Missing required configuration keys: {missing_keys}") from None
    for k in required_keys:
        st = process_input_string(input_query[k])
        if st is None or not st:
            raise RuntimeError(f"Empty input key: {k}") from None

    system_prompt = read_prompt_from_xlsx(PROMPT_CATALOG['ONTOLOGY_IDENTIFIER'])
    if system_prompt is None:
        raise RuntimeError(f"Failure while retreaving system prompt")

    user_prompt = f"""
    Text: "{input_query["text"]}"
    Ontology: "{input_query["ontology"]}"
    """
    # Prepare messages
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]
    
    return ollama_chat(
        client,      
        KnownEntitiesList,
        messages,
        config.ollama_model,
        connection,
        think=True
        )

