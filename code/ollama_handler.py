import json
from math import ceil


from ollama import Client

from typing import Any, Dict, List, Optional
from typing import Type, TypeVar, Dict
from pydantic import BaseModel, ValidationError

from base_logger import logger, wrap_try_catch
from postgresql_interface import insert_ollama_historic

@wrap_try_catch()
def digest_message_input(messages: List[Dict]):
	system_prompt = None
	user_prompt = None

	for msg in messages:
		if msg["role"] in "system":
			system_prompt=msg["content"]
		if msg["role"] in "user":
			user_prompt=msg["content"]

	
	return system_prompt, user_prompt



@wrap_try_catch()
def ollama_chat(
	client:Client,      
	model_class: Type[BaseModel],
	messages: List[Dict],
	model: str,
	connection,
	think: bool = False,
	**kwargs
):
	"""
	Sends messages to an Ollama model and parses the structured output
	into a Pydantic model instance.

	Args:
		client: An Ollama Client instance.
		model_class: A Pydantic BaseModel subclass.
		messages: Conversation messages.
		model: The Ollama model to query.
		think: Whether to enable think mode.
		**kwargs: Additional arguments passed to client.chat().

	Returns:
		An instance of model_class.

	Raises:
		RuntimeError: If validation fails.
	"""

	# Create TypeVar locally (not global)
	T = TypeVar("T", bound=BaseModel)

	response = client.chat(
		messages=messages,
		model=model,
		think=think,
		format=model_class.model_json_schema(),
		**kwargs
	)

	thinking=getattr(response.message, "thinking", None)
	if thinking is None or not thinking:
		thinking=getattr(response.message, "reasoning", None)
	if thinking is None:
		thinking=""

	ouptut={"thinking":thinking, "response":None}

	try:
		ouptut["response"]=model_class.model_validate_json(response.message.content)
		system_prompt, user_prompt = digest_message_input(messages)
		raw_text_dict = {
			"system_prompt":system_prompt,
			"user_prompt":user_prompt,
			"model":model,
			"response":str(ouptut["response"]).strip(),
			"reasoning":thinking
		}
		insert_ollama_historic(connection, raw_text_dict)
		return ouptut
	except ValidationError as e:
		raise RuntimeError(
			f"Failed to parse output into {model_class.__name__}:\n{e}\n\n"
			f"Raw content:\n{response.message.content}"
		)