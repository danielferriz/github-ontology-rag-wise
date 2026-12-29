from base_logger import logger, wrap_try_catch, config
from neo4j_interface import run_generic_query
from tools import xlsx_to_dict, list_all_pdf_files
import os
from PyPDF2 import PdfReader
import unicodedata
from postgresql_interface import cosine_vector_search, create_connection, vector_types
from ollama_handler import ollama_chat
from prompt_reader import read_prompt_from_xlsx, PROMPT_CATALOG
from ollama import Client
from pydantic import BaseModel

# -------------------------
# Data Models
# -------------------------

class Question(BaseModel):
	response: str


def normalize_text(text):
	"""
	Normalize text by:
	- removing accents
	- converting to lowercase
	- removing spaces and hyphens
	"""
	if not text:
		return ""

	# Remove accents
	text = unicodedata.normalize("NFD", text)
	text = "".join(c for c in text if unicodedata.category(c) != "Mn")

	# Lowercase and remove spaces and hyphens
	text = text.lower().replace(" ", "").replace("-", "")

	return text

@wrap_try_catch()
def get_lots_with_retards_param(df, target_column, chantiers_with_lots_with_retard={}):
	filter_df = df[target_column].str.contains('RETARD', case=False, na=False)
	df = df[filter_df]
	chantiers_with_lots_with_retard={}
	for i in range(len(df)):
		chantier=df.iloc[i]['Project Name']
		lot=df.iloc[i]['LOT']
		if chantier not in chantiers_with_lots_with_retard.keys():
			chantiers_with_lots_with_retard[chantier]=[]
		if lot not in chantiers_with_lots_with_retard[chantier]:
			chantiers_with_lots_with_retard[chantier].append(lot)
	return chantiers_with_lots_with_retard


@wrap_try_catch()
def get_lots_with_retards():
	dfs = xlsx_to_dict(config.unstructured_xlsx_file)
	if dfs is None or not dfs:
		raise ValueError("Couldn't retrieve data from local XLSX file")
	chantiers_with_lots_with_retard=get_lots_with_retards_param(dfs['Taches'],'Intemp.',{})
	chantiers_with_lots_with_retard=get_lots_with_retards_param(dfs['Remarques'],'REMARQUES',chantiers_with_lots_with_retard)
	chantiers_with_lots_with_retard=get_lots_with_retards_param(dfs['Remarques'],'Pour le',chantiers_with_lots_with_retard)
	chantiers_with_lots_with_retard=get_lots_with_retards_param(dfs['Remarques'],'Fait le',chantiers_with_lots_with_retard)
	return chantiers_with_lots_with_retard

@wrap_try_catch()
def search_cct_by_1st_page(chantier, lot):
	matching_files = []
	if False: # Modified condition, where originally only certain data was used # if chantier.strip().upper() not in ['']:
		logger.warning("Can only read CCTP files from ['']")
		return None
	normalized_search=normalize_text(lot)
	pdf_files = list_all_pdf_files(config.unstructured_pdf_path)
	for filename in pdf_files:
		if filename.lower().endswith(".pdf") and chantier in filename:
			file_path = os.path.join(config.unstructured_pdf_path, filename)
			reader = PdfReader(file_path)
			if reader.pages:
				first_page_text = reader.pages[0].extract_text()
				normalized_page = normalize_text(first_page_text)
				if normalized_search in normalized_page and filename not in matching_files:
					matching_files.append(filename)

	return matching_files

@wrap_try_catch() 
def find_likely_phases_with_retards(connection):
	chantiers_with_lots_with_retard=get_lots_with_retards()
	identified_chantiers ={}
	for chantier in  chantiers_with_lots_with_retard.keys():
		matching_files=[]
		identified_lots={}
		for lot in chantiers_with_lots_with_retard[chantier]:
			matching_files=search_cct_by_1st_page(chantier, lot)
			if matching_files:
				if chantier not in identified_chantiers.keys():
					identified_chantiers[chantier]={} 
				identified_chantiers[chantier][lot]=matching_files
	string2vectorize="phases d’exécution"
	likely_phases = {}
	for chantier, lots in identified_chantiers.items():
		for lot, matching_files in lots.items():
			for file in matching_files:
				df=cosine_vector_search(connection, string2vectorize=string2vectorize, vector_type=vector_types["unstructured"], chantier=chantier, lot=file)
				for i in range(len(df)):
					if chantier not in likely_phases.keys():
						likely_phases[chantier]={}
					if lot not in likely_phases[chantier].keys():
						likely_phases[chantier][lot]=[]
					likely_phases[chantier][lot].append( df['vector_text'].iloc[i] )
	return likely_phases

@wrap_try_catch() 
def find_phases_with_retards(client, connection):
	likely_phases=find_likely_phases_with_retards(connection)
	system_prompt="""
	You are an expert assistant in construction project analysis.

	Your task is to identify the execution phase of a construction lot based ONLY on the information contained in the provided document pages.

	You must:
	- Search for explicit or implicit indications of construction phases.
	- Base your conclusion strictly on textual evidence.
	- Prefer “Not identifiable” if the phase cannot be reliably inferred.
	- Never invent phases or information not supported by the text.
	- Always justify your answer with extracted clues from the text.

	You are not answering as a chatbot, but as an information extraction system.
 
	"""
	user_prompt = """
	You are given:

	1) The name of a construction lot.
	2) The content of several pages extracted from construction documents.

	Your objective is to determine during which execution phase this lot was worked on.

	Construction lot:
	<<<LOT_NAME>>>

	Possible execution phases (choose ONLY from this list):
	- Site preparation
	- Earthworks
	- Structural works (gros œuvre)
	- Enclosure / waterproofing (clos et couvert)
	- Technical installations (second œuvre)
	- Finishing works
	- Commissioning / delivery
	- Not identifiable from the text

	Instructions:
	- Analyze all pages.
	- Look for actions, tasks, or context related to the given lot.
	- Identify temporal or process indicators (before/after, sequence, dependencies).
	- Map them to the most appropriate execution phase from the list.
	- If no reliable evidence exists, return "Not identifiable from the text".

	Document pages:
	<<<PAGES_CONTENT>>>

	Return your answer strictly in the following format:

	PHASE: <one phase from the list>

	"""
	for chantier, lots in likely_phases.items():
		for lot, texts in lots.items():
			user_prompt_for_msg = user_prompt.replace('<<<LOT_NAME>>>', lot).replace('<<<PAGES_CONTENT>>>', '. '.join(texts) )
			# Prepare messages
			messages = [
				{"role": "system", "content": system_prompt},
				{"role": "user", "content": user_prompt_for_msg}
			]

			print(f"LOT: {lot}")
	
			output = ollama_chat(
				client,      
				Question,
				messages,
				config.ollama_model,
				connection,
				think=True
				)

			if output is None:
				raise RuntimeError("Failure when attempting to find execution phase")

			if not hasattr(output['response'],'response'):
				raise RuntimeError("Couldn't retrieve 'response' field")

			if not isinstance(output['response'].response, str):
				raise RuntimeError("'response' field is not a string")

			if not output['response'].response.strip():
				raise RuntimeError("'response' is empty string")

			response = output["response"].response.strip().lower()

			print(response)

connection = create_connection()
client = Client(
		  host=config.ollama_host,
		  headers={'x-some-header': 'some-value'}
		)
find_phases_with_retards(client, connection)

