from pydantic import BaseModel
from typing import Any, Dict, List, Optional

from base_logger import logger, wrap_try_catch, config
from ollama_handler import ollama_chat

from ollama import Client
from prompt_reader import read_prompt_from_xlsx, PROMPT_CATALOG

# -------------------------
# Data Models
# -------------------------

class Question(BaseModel):
	response: str
	reason:str


# -------------------------
# Helper Functions
# -------------------------

def validate_input_dict(input_dict:Dict[str, Any]) -> str:
	"""
	Validates that input_dict meets all specified requirements.
	
	Args:
		input_dict (dict): The dictionary to validate
		
	Returns:
		str: Empty string if validation passes, otherwise returns the reason for failure
	"""
	
	if not isinstance(input_dict, dict) or input_dict is None:
		return "input_dict is not a dictionary"
	
	for k in ["text", "question"]:
		if k not in input_dict.keys():
			return f"Key '{k}' not in input_dict keys"

		if not isinstance(input_dict[k], str):
			return f"input_dict['{k}'] is not a string"

		if not input_dict[k].strip():
			return f"input_dict['{k}'] is an empty or whitespace-only string"
	
	# If all validations pass, return empty string
	return ""

@wrap_try_catch()
def assign_class(input_dict:Dict[str, Any] = None, client: Client = None, connection=None) -> Optional[Dict[str, Any]]:
	"""
	Process noun classification using Ollama with token-aware batching.
	
	Args:
		input_dict: Dictionary containing 'text' and 'questions'. Optional key 'extra_info_for_system'
		client (ollama.Client): Client with a valid ollama connection
	
	Returns:
		Dictionary containing parsed results, raw JSON, and thinking process
	"""
	error_msg = validate_input_dict(input_dict)
	if error_msg:
		raise RuntimeError(f"Invalid input type. {error_msg}") from None

	system_prompt = read_prompt_from_xlsx(PROMPT_CATALOG['ONTOLOGY_CLASS_ASSIGN'])
	if system_prompt is None:
		raise RuntimeError(f"Failure while retrieving system prompt")

	extra_info_for_system=""
	if "extra_info_for_system" in input_dict.keys():
		extra_info_for_system=input_dict["extra_info_for_system"]
		if not isinstance(extra_info_for_system, str) or extra_info_for_system is None:
			extra_info_for_system=""

	user_prompt = f""" {{
	text: "{input_dict["text"]},"
	question: "{input_dict["question"]}
	}}"
	"""

	# Prepare messages
	messages = [
		{"role": "system", "content": system_prompt+extra_info_for_system},
		{"role": "user", "content": user_prompt}
	]

	return ollama_chat(
		client,      
		Question,
		messages,
		config.ollama_model,
		connection,
		think=True
		)
