from base_logger import logger, wrap_try_catch, config
from tools import list_all_pdf_files, bulk2hash, get_parent_directory, is_valid_file_path, xlsx_to_dict, is_valid_directory_path, unify_chantier_name
from bert_manager import extract_text_from_pdfs, prepare_sentence_pairs, fine_tune_sentence_transformer, generate_embeddings
from postgresql_interface import initialize_vector_table, vector_types, insert_date_of_occurance, insert_chunks_with_vectors
from neo4j_interface import delete_all_nodes_and_relationships

from ontology_entity_identifier import ollama_ontology_indentify
from ontology_entity_assigner import assign_class
from ollama import Client
from ttl_reader import extract_ontology_info, find_ttl_files
from neo4j_interface import merge_node, merge_relationship, get_ontclasses_by_name

from tqdm import tqdm
import PyPDF2

import pandas as pd
import numpy as np

@wrap_try_catch(logger.critical)
def create_bert_model():
	texts = extract_text_from_pdfs()
	examples = prepare_sentence_pairs(texts)
	model = fine_tune_sentence_transformer(examples)
	logger.info(f"Model fine-tuned and saved to {output_dir}")
	return True

@wrap_try_catch(logger.critical)
def init(	should_init_bert_model:bool=False, should_init_vector_db:bool=False, connection=None,
			should_drop_neo4j_db:bool=False):
	if should_init_bert_model:
		was_succesful=create_bert_model()
		if was_succesful is None or not was_succesful:
			raise RuntimeError("Failure when creating BERT model")
		logger.info("BERT model initialization complete")

	if should_init_vector_db:
		if connection is None:
			raise RuntimeError("Couldn't get a valid postgresql connection")
		was_succesful=initialize_vector_table(connection)
		if was_succesful is None or not was_succesful:
			raise RuntimeError("Failure when creating initiating Vector DB")
		logger.info("Vector DB initialization complete")

	if should_drop_neo4j_db:
		was_succesful=delete_all_nodes_and_relationships()
		if was_succesful is None or not was_succesful:
			raise RuntimeError("Failure when deleting nodes in Neo4j KG")
		logger.info("Neo4j KG initialization complete")

	logger.info("System initialized correctly...")
	return True

@wrap_try_catch()
def create_chunk_4_unstructured_pdf(text:str="", pdf_directory:str="", pdf_file:str="", num_page:int=0):
	if not text or not pdf_directory or not pdf_file:
		raise ValueError("Vector from text cannot be generated because it is an empty string was received")
	
	lot=f"{pdf_file}_{str(num_page).zfill(2)}"
	chantier = pdf_directory
	type_ = vector_types['unstructured']
	embedding = generate_embeddings(text)
	chunkId = bulk2hash(chantier+lot+text)

	
	return {
		"chunkId": chunkId,
		"chantier": chantier,
		"lot": lot,
		"type": type_,
		"text": text,
		"embedding": embedding
	}



def initialize_vector_with_pdf(connection):
	pdf_files = list_all_pdf_files(config.unstructured_pdf_path)
	if pdf_files is None or not pdf_files:
		raise ValueError("No valid PDFs found")

	for pdf_file in tqdm(pdf_files, desc="Vectorizing PDF files"):
		try:
			pdf_reader = PyPDF2.PdfReader(pdf_file)
			pdf_directory = 'Default'
			pdf_directory=get_parent_directory(pdf_file)
			if pdf_directory is None or not pdf_directory:
				logger.warning("There was an error while retrieving parent directoy. Defaulting to static value")
			for num_page in range(len(pdf_reader.pages)):
				text = pdf_reader.pages[num_page].extract_text()
				if text.strip():
					chunk=create_chunk_4_unstructured_pdf(text, pdf_directory, pdf_file, num_page)
					insert_chunks_with_vectors(connection, chunk)

		except Exception as e:
			logger.warning(f"Skipping {pdf_file}: {e}")


@wrap_try_catch()
def create_chunk_4_unstructured_xlsx_sinistres(iloc_dict=None):
	if iloc_dict is None or not iloc_dict:
		raise ValueError("Vector from text cannot be generated because iloc returned empty dataframe")
	
	requried_keys = ['Chantier', 'Sinistre', 'Date','Sheet Name']
	for k in requried_keys:
		if k not in iloc_dict.keys():
			raise ValueError(f"Required key '{k}' not found in iloc keys '{iloc_dict.keys()}'")


	chantier = str(iloc_dict['Chantier'])
	lot=str(iloc_dict['Sheet Name'])
	type_ = vector_types["sinistre"]
	text=str(iloc_dict['Sinistre'])
	embedding = generate_embeddings(text)
	chunkId = bulk2hash(chantier+lot+text)
	date_=iloc_dict['Date']
	
	return {
		"chunkId": chunkId,
		"chantier": chantier,
		"lot": lot,
		"type": type_,
		"text": text,
		"embedding": embedding,
		"date": date_
	}

@wrap_try_catch()
def create_chunk_4_unstructured_xlsx(iloc_dict=None):
	if iloc_dict is None or not iloc_dict:
		raise ValueError("Vector from text cannot be generated because iloc returned empty dataframe")
	
	requried_keys = ['Compte rendu', 'Project Name', 'LOT']
	for k in requried_keys:
		if k not in iloc_dict.keys():
			raise ValueError(f"Required key '{k}' not found in iloc keys '{iloc_dict.keys()}'")

	text_key="Tâches"
	if text_key not in iloc_dict.keys():
		text_key="REMARQUES"
		if text_key not in iloc_dict.keys():
			raise ValueError(f"Couldn't find neither column 'Tâches' nor 'REMARQUES' in iloc keys '{iloc_dict.keys()}'")



	chantier = str(iloc_dict['Project Name'])
	lot=str(iloc_dict['LOT'])
	type_ = text_key.lower()[0]
	text=str(iloc_dict[text_key])

	embedding = generate_embeddings(text)
	chunkId = bulk2hash(chantier+lot+text)
	date_=iloc_dict['Compte rendu']
	
	return {
		"chunkId": chunkId,
		"chantier": chantier,
		"lot": lot,
		"type": type_,
		"text": text,
		"embedding": embedding,
		"date": date_
	}

@wrap_try_catch()
def validate_dfs_xlsx_reports():
	important_sheets = ['Taches', 'Remarques', 'Responsable']
	dfs = xlsx_to_dict(config.unstructured_xlsx_file)
	if dfs is None or not dfs:
		raise ValueError("Couldn't retrieve data from local XLSX file")
	
	for k in important_sheets:
		if k not in dfs.keys():
			raise ValueError(f"Missing Sheet '{k}' in file '{config.unstructured_xlsx_file}'")

	return dfs

@wrap_try_catch()
def initialize_vector_with_xlsx_reports(connection):
	dfs=validate_dfs_xlsx_reports()
	if dfs is None:
		raise RuntimeError("Something went wrong when initializing vector")
	important_sheets = ['Taches', 'Remarques']
	for sheet in important_sheets:
		df = dfs[sheet] 
		for i in tqdm(range(len(df)), desc="Vectorizing XLSX data"):
			chunk=create_chunk_4_unstructured_xlsx(df.iloc[i].to_dict())
			if chunk is None:
				logger.warning("Failure when creating chunk")
			if chunk is not None:
				insert_date_of_occurance(connection, chunk)

@wrap_try_catch()
def initialize_vector_with_xlsx_sinistres(connection):
	file_path = config.unstructured_xlsx_file_sinistres
	err_msg=is_valid_file_path(file_path)
	if err_msg:
		raise ValueError(err_msg)
	df=pd.read_excel(file_path)
	for i in tqdm(range(len(df)), desc="Vectorizing XLSX data"):
		chunk=create_chunk_4_unstructured_xlsx_sinistres(df.iloc[i].to_dict())
		if chunk is None:
			logger.warning("Failure when creating chunk")
		if chunk is not None:
			insert_date_of_occurance(connection, chunk)

@wrap_try_catch()
def initialize_vector_with_xlsx(connection):
	initialize_vector_with_xlsx_reports(connection)
	initialize_vector_with_xlsx_sinistres(connection)


@wrap_try_catch()
def fill_vector_db(connection, include_pdf:bool=False, include_xlsx:bool=False):
	if include_pdf:
		initialize_vector_with_pdf(connection)

	if include_xlsx:
		initialize_vector_with_xlsx(connection)


@wrap_try_catch()
def create_dfs_from_specific_xls_files(filepath:str=None):
	err_msg=is_valid_file_path(filepath)
	if err_msg:
		raise ValueError(err_msg)
	return pd.read_excel(filepath)

@wrap_try_catch()
def prepare_dataframes_4_neo4j_input():
	dfs=validate_dfs_xlsx_reports()
	if dfs is None:
		raise RuntimeError("Something went wrong when initializing vector")
	dfs['tasks_with_heuristics']=task_time_heuristics(dfs['Taches'])
	extra_xlsx = [ (config.ontologies_summary_xlsx, 'summary'),(config.unstructured_xlsx_file_sinistres, 'sinistres') ]
	for xls_tuple in extra_xlsx:
		df=create_dfs_from_specific_xls_files(xls_tuple[0])
		if df is None:
			raise RuntimeError(f"Error when creating df for '{xls_tuple}'")
		dfs[xls_tuple[1]]=df.copy()
	set_lot_node(dfs['Responsable'])
	return dfs
	

@wrap_try_catch()
def task_time_heuristics(df):
    """
    Detect continuous activity streaks per (Project Name, LOT, Taches) combination
    and return their start and finish dates.
    """

    df = df.copy()

    # ------------------------------------------------------------------
    # Ensure 'Compte rendu' is a proper datetime column
    # Any unparseable values are dropped
    # ------------------------------------------------------------------
    df['Compte rendu'] = pd.to_datetime(df['Compte rendu'], errors='coerce')
    df = df.dropna(subset=['Compte rendu'])

    # ------------------------------------------------------------------
    # Create a unique identifier per activity
    # (used only internally for streak tracking)
    # ------------------------------------------------------------------
    df['identifier'] = (
        df['Project Name'].astype(str) + '@' + df['LOT'].astype(str) + '@' + df['Tâches'].astype(str)
    )

    # ------------------------------------------------------------------
    # Build a mapping:
    # date -> set of active identifiers on that date
    # ------------------------------------------------------------------
    date_to_activities = (
        df.groupby('Compte rendu')['identifier']
        .apply(set)
        .to_dict()
    )

    # Sort all dates chronologically
    all_dates = sorted(date_to_activities.keys())

    # ------------------------------------------------------------------
    # Track currently active streaks
    # identifier -> start_date
    # ------------------------------------------------------------------
    active_streaks = {}
    results = []

    prev_date = None

    # ------------------------------------------------------------------
    # Iterate over each date and detect streak starts / ends
    # ------------------------------------------------------------------
    for current_date in all_dates:
        activities_today = date_to_activities[current_date]

        # End streaks that were active yesterday but not today
        ended_activities = []
        for identifier in list(active_streaks):
            if identifier not in activities_today:
                results.append({
                    'identifier': identifier,
                    'start date': active_streaks[identifier],
                    'finish date': prev_date
                })
                ended_activities.append(identifier)

        # Remove ended activities from active streaks
        for identifier in ended_activities:
            del active_streaks[identifier]

        # Start new streaks for activities appearing today
        for identifier in activities_today:
            if identifier not in active_streaks:
                active_streaks[identifier] = current_date

        prev_date = current_date

    # ------------------------------------------------------------------
    # Finalize any streaks still active on the last date
    # ------------------------------------------------------------------
    for identifier, start_date in active_streaks.items():
        results.append({
            'identifier': identifier,
            'start date': start_date,
            'finish date': all_dates[-1]
        })

    # ------------------------------------------------------------------
    # Convert results to DataFrame
    # ------------------------------------------------------------------
    result_df = pd.DataFrame(results)

    # ------------------------------------------------------------------
    # Split identifier back into original columns
    # ------------------------------------------------------------------
    result_df[['Project Name', 'LOT', 'Tâches']] = (
        result_df['identifier'].str.split('@', expand=True)
    )

    # Drop the temporary identifier column
    result_df = result_df.drop(columns='identifier')
    result_df['duration'] = (result_df['finish date']-result_df['start date']).dt.days

    return result_df

"""
def merge_relationship(
    left_type,
    left_key_name,
    left_key_value,
    right_type,
    right_key_name,
    right_key_value,
    rel_type,
    rel_props={}
):

    Merge a relationship between two nodes, creating the nodes if necessary.

    :param left_type: Label of left node (e.g. 'Person')
    :param left_key_name: Key property name for left node (e.g. 'email')
    :param left_key_value: Key property value for left node
    :param right_type: Label of right node (e.g. 'Movie')
    :param right_key_name: Key property name for right node (e.g. 'title')
    :param right_key_value: Key property value for right node
    :param rel_type: Relationship type (e.g. 'ACTED_IN')
    :param rel_props: Dict of relationship properties
 

    MERGE (a:{left_type} {{{left_key_name}: $left_value}})
    MERGE (b:{right_type} {{{right_key_name}: $right_value}})
    MERGE (a)-[r:{rel_type}]->(b)
    SET r += $rel_props
    
"""
@wrap_try_catch()
def set_lot_node(df_resp):

	left_type = "Chantier"
	left_key_name = "name"
	
	rel_type = "HAS_LOT"

	right_type = "Lot"
	right_key_name = "name"

	for i in range(len(df_resp)):
		left_key_value = unify_chantier_name(df_resp.iloc[i]['Project Name'])
		right_key_value = df_resp.iloc[i]['LOT']
		merge_relationship(	left_type, 	left_key_name, 		left_key_value,
							right_type,	right_key_name, 	right_key_value,
							rel_type, {})

	left_type = "Responsable"
	left_key_name = "entreprise"

	rel_type = "HAS_RESPONSABLE"

	df1 = df_resp.replace(np.nan, '', regex=True)
	for i in range(len(df_resp)):
		left_key_value = df_resp.iloc[i]['ENTREPRISE']
		right_key_value = df_resp.iloc[i]['LOT']
		merge_relationship(	right_type,	right_key_name, 	right_key_value,
							left_type, 	left_key_name, 		left_key_value,
							rel_type, {})

		props = {
			"contactName":df1.iloc[i]['RESPONSABLE'],
			"contactTel":df1.iloc[i]['TEL'],
			"contactEmail":df1.iloc[i]['MAIL']
		}
		
		merge_node(left_type, left_key_name, left_key_value, props=props)


@wrap_try_catch()
def get_ttl_files():
	ttl_dir=config.ttl_ontologies_dir
	err_msg=is_valid_directory_path(ttl_dir)
	if err_msg:
		raise ValueError(err_msg)
	ttl_files=find_ttl_files(ttl_dir)
	if ttl_files is None or not ttl_files:
		raise RuntimeError("No TTL files found")
	return ttl_files


@wrap_try_catch()
def find_ontology_def(df, ttl_file):
	chosen_row=-1
	for i in range(len(df)):
		if df.iloc[i]['Ontology'].lower() in ttl_file.lower():
			chosen_row=i
	if chosen_row<0:
		raise ValueError(f"Couldn't find an ontology summary that matches with ttl filename {ttl_file}")

	return df.iloc[chosen_row].to_dict()

@wrap_try_catch()
def start_assignment( 	client, ttl_file, connection,
						text:str=None, ontology:str=None, ontology_note:str=None, 
						node_type:str=None, chantier:str=None, lot:str=None, 
						props=None,
						ttl_counter:int=-1, ttl_len:int=-1,
						df_counter:int=-1, df_len:int=-1):
	input_query = {
		"text": text,
		"ontology": ontology,
		"ontology_note": ontology_note,
		"node_type": node_type,
		"props": props
	}

	if chantier is not None and chantier:
		input_query['chantier']=chantier

	if lot is not None and lot:
		input_query['lot']=lot

	logger.info(node_type.upper())
	logger.info(f"TTL COUNTER: {ttl_counter} / {ttl_len}")
	logger.info(f"DF COUNTER: {df_counter} / {df_len}")
	logger.info(input_query)

	assign_values(client, input_query, ttl_file, connection)

@wrap_try_catch()
def fill_neo4j(client:Client=None, connection=None):
	dfs = prepare_dataframes_4_neo4j_input()
	ttl_files=get_ttl_files()
	if ttl_files is None or dfs is None:
		raise RuntimeError("Error while preparing Neo4J operations")
	ttl_counter=0
	for ttl_file in ttl_files:
		ttl_counter+=1
		df = dfs['summary']
		ont_def=find_ontology_def(df, ttl_file)

		df=dfs['tasks_with_heuristics']

		for i in range(len(df)):
			start_assignment( 	client, ttl_file, connection,
						text=df.iloc[i]['Tâches'], ontology=ont_def['Description'], ontology_note=ont_def['Note'], 
						node_type="Task", chantier=None, lot=df.iloc[i]['LOT'], 
						props={'duration':df.iloc[i]['duration'],  'start_date':df.iloc[i]['start date'], 'last_date':df.iloc[i]['finish date']},
						ttl_counter=ttl_counter, ttl_len=len(ttl_files),
						df_counter=i+1, df_len=len(df))

		df=dfs['sinistres']
		for i in range(len(df)):
			start_assignment( 	client, ttl_file, connection,
						text=df.iloc[i]['Sinistre'], ontology=ont_def['Description'], ontology_note=ont_def['Note'], 
						node_type="Sinistre", chantier=unify_chantier_name(df.iloc[i]['Chantier']), lot=None, 
						props={'date':df.iloc[i]['Date']},
						ttl_counter=ttl_counter, ttl_len=len(ttl_files),
						df_counter=i+1, df_len=len(df))

@wrap_try_catch(logger.critical)
def assign_values(client:Client=None, input_query=None, ttl_file:str=None, connection=None):
	
	logger.info('Calling ontology identifier...')
	logger.debug(input_query)
	output=ollama_ontology_indentify(input_query,client, connection)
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

	logger.debug(st)

	if not output['response'].entities:
		logger.warning(f"Empty response when trying to get items for string '{input_query['text']}'")

	merge_node(input_query["node_type"], "desc", input_query['text'], props=input_query['props'])

	rel = "HAS_TASK"
	left_type = "Lot"
	left_key_name = "name"
	if 'lot' in input_query.keys():
		left_key_value= input_query['lot']
	if 'sinistre' in input_query["node_type"].lower():
		rel = "HAS_SINISTRE"
		left_type = "Chantier"
		left_key_name = "name"
		left_key_value= input_query['chantier']



	merge_relationship( left_type, left_key_name, left_key_value,
						input_query["node_type"], "desc", input_query['text'],
						rel, {})

	if output['response']:
		try_assign_multiple_classes(client,output['response'].entities,ttl_file,input_query['text'],input_query["node_type"],output['thinking'], input_query['ontology_note'], connection)



@wrap_try_catch()
def try_assign_multiple_classes(client:Client=None, nouns:list[str]=None, ttl_file:str=None, text:str=None, original_node_type:str=None, extra_thought:str=None, ontology_note:str="", connection=None):
	logger.debug('Reading TTL information.')
	classes, properties = extract_ontology_info(ttl_file, preferred_lang="fr")

	if classes is None:
		raise RuntimeError(f"Failure when reading classes and properties from file '{ttl_file}'")

	
	context_preamble = ""
	if 'sinistre' in original_node_type.lower():
		context_preamble = "The analyzed text comes from a description of building's damage (sinistre du batiment) from a French report. It's content describes a particular damage found in a building. When reading the text, consider that everything in the text is describing a damage, so even materials coul be interpreted as damaged elements, and locations as damaged areas"

	elif 'task' in original_node_type.lower():
		context_preamble = "The analyzed text comes from a brief description of a task performed on a construction site. It only described a work that was performed"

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

			output=assign_class(input_query,client,connection)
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

			#logger.info(st)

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
