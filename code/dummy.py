from ontology_entity_identifier import ollama_ontology_indentify
from base_logger import logger, wrap_try_catch, config
from ontology_entity_assigner import assign_class
from ollama import Client
from ttl_reader import extract_ontology_info
from neo4j_interface import merge_node, merge_relationship, get_ontclasses_by_name
import pandas as pd
from tqdm import tqdm


wrap_try_catch()
def try_assign_multiple_classes(client:Client=None, nouns:list[str]=None, ttl_file:str=None, text:str=None, original_node_type:str=None, extra_thought:str=None):
	logger.debug('Reading TTL information.')
	classes, properties = extract_ontology_info(ttl_file, preferred_lang="fr")

	if classes is None:
		raise RuntimeError(f"Failure when reading classes and properties from file '{ttl_file}'")

	
	context_preamble = ""
	if 'sinistre' in original_node_type.lower():
		context_preamble = "The analyzed text comes from a description of building's damage (sinistre du batiment) from a French report. It's content describes a particular damage found in a building. When reading the text, consider that everything in the text is describing a damage, so even materials coul be interpreted as damaged elements, and locations as damaged areas"

	elif 'task' in original_node_type.lower():
		context_preamble = "The analyzed text comes from a brief description of a task performed on a construction site. It only described a work that was performed"

	ontology_note = ""
	if "/dot" in ttl_file:
		ontology_note = " NOTE: While working with the ontology, consider that descriptions might be wide. Consider as damage anything that showcase a problem with the building, such as water infiltration, humidity conditions. Furhtermore, Consider as DamageArea the general location where the damage occurs, including floors, rooftops, ceilings, rooms, etc."

	if "/bot" in ttl_file:
		ontology_note = " NOTE: While working with the ontology, consider that descriptions might be wide. Mainly focus on detecting the right type of zone."

	extra_opinion=""

	if extra_thought is not None and extra_thought:
		extra_opinion=f".\n\nConsider the following analysis: {extra_thought}"

	logger.info('Calling ontology assigner...')
	for noun in tqdm(nouns):
		for cl in classes.keys():
			question= f"We define '{cl}' as '{classes[cl]}'. In the context of the text, can the noun '{noun}' be defined as '{cl}'?" 

			input_query = {
				"text": text,
				"question": question,
				"extra_info_for_system": ". "+context_preamble+". "+ontology_note
			}

			output=assign_class(input_query,client)
			if output is None:
				raise RuntimeError("Failure when calling ontology assigner")

			if not hasattr(output['response'],'response'):
				raise RuntimeError("Couldn't retrieve 'response' field")

			if not isinstance(output['response'].response, str):
				raise RuntimeError("'response' field is not a string")

			if not output['response'].response.strip():
				raise RuntimeError("'response' is empty string")

			response = output["response"].response.strip().lower()

			if not response.startswith(("y", "n")):
				raise RuntimeError(f"'response' has invalid value: {output['response'].response}")

			st =f"""
				noun: {noun}
				cl: {cl}
				response: {response}
				thinking: {output['thinking']}
				"""

			logger.info(st)

			if response.startswith("y"):
				node_type="Element"
				#node_type="Eltask"
				#if 'sinistre' in original_node_type.lower():
				#	node_type="Elsin"

				ontclasses=get_ontclasses_by_name(node_type, noun)
				if ontclasses is None:
					ontclasses = []
				if cl not in ontclasses:
					ontclasses.append(cl)
				merge_node(node_type, "name", noun.lower(), props={'ontclasses':ontclasses})

				merge_relationship( original_node_type, "desc", text,
									node_type, "name", noun.lower(),
									"HAS_ELEMENT", {})

wrap_try_catch(logger.critical)
def test(client:Client=None):

	ontologies={"./ontologies/dot_fr.ttl": "The Damage Topology Ontology (DOT) allows the definition of damage representations and their relations with other damages and affected construction components. Damage representations can be modeled either as damaged areas (dot:DamageArea) or elementary damage elements (dot:DamageElement). dot:DamageElement instances should be aggregated in dot:DamageArea. A division between structural and non-structural damage is made using dot:StructuralDamage or dot:Defect.",
				"./ontologies/bot.ttl": """
				The Building Topology Ontology (BOT) is a minimal ontology for describing the core topological concepts of a building.

Zones are defined as a part of the physical world or a virtual world that is inherently both located in this world and has a 3D spatial extent. Four sub types of Zones are defined:

Site: An area containing one or more buildings;
Building: An independent unit of the built environment with a characteristic spatial structure;
Storey: A level part of a building;
Space: A limited three-dimensional extent defined physically or notionally.

Building elements are physical parts of building constructions. Examples of elements include walls, doors, pipes, heaters, lights, smart sensors, tables, chairs.

Elements can contain sub elements. Zones can contain elements, or be adjacent to elements.

This specification does not restrict what an instance of the bot:Element class can be. BOT may be used in conjunction with other ontologies to specify this. Examples include:


A category of elements (e.g., air conditioner with class A energy efficiency ratio)
A specification of elements (e.g., air conditioner with energy efficiency ratio above B)
A element in a specific catalogue (e.g., air conditioner with reference xyz manufactured by abc)
An actual element (e.g., the air conditioner Marc installed yesterday at his home)

Interfaces are used in situations where it is necessary to quantify a relationship between two elements or zones or an element and a zone.

				"""}

	for ttl_file, ont_def in ontologies.items():

		input_query = {
			"text": "Ap 511 : infiltration mur chambre par façade",
			"ontology": ont_def,
			"node_type": "Sinistre",
			"chantier":"Basoa",
			"props": {'date':pd.to_datetime('2019-06-25 00:00:00').date()}
		}

		test_individual(client, input_query, ttl_file)

		input_query = {
			"text": "Etanchéité Mur enterer",
			"ontology": ont_def,
			"node_type": "Task",
			"chantier":"Basoa",
			"props": {'duration':448, 'lot':'ETANCHEITE', 'entreprise':'SPE', 'start_date':pd.to_datetime('24-11-2010',dayfirst=True).date(), 'last_date':pd.to_datetime('15-02-2012',dayfirst=True).date()}
		}

		test_individual(client, input_query, ttl_file)

wrap_try_catch(logger.critical)
def test_individual(client:Client=None, input_query=None, ttl_file:str=None):
	
	logger.info('Calling ontology identifier...')
	logger.debug(input_query)
	output=ollama_ontology_indentify(input_query,client)
	if output is None:
		raise RuntimeError("Failure when calling ontology identifier")

	if not hasattr(output['response'],'entities'):
		raise RuntimeError("Couldn't retrieve 'entities' field")

	if not isinstance(output['response'].entities, list):
		raise RuntimeError("'entities' field is not a list")

	st=f"""
		text: {input_query['text']}
		ontology: {ttl_file}
		entities: {output['response'].entities}
	"""

	logger.info(st)

	if not output['response'].entities:
		logger.warning(f"Empty response when trying to get items for string '{input_query['text']}'")

	merge_node(input_query["node_type"], "desc", input_query['text'], props=input_query['props'])

	rel = "HAS_TASK"
	if 'sinistre' in input_query["node_type"].lower():
		rel = "HAS_SINISTRE"

	merge_relationship( "Chantier", "name", input_query['chantier'],
									input_query["node_type"], "desc", input_query['text'],
									rel, {})

	if output['response']:
		try_assign_multiple_classes(client,output['response'].entities,ttl_file,input_query['text'],input_query["node_type"],output['thinking'])
	
	


