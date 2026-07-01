from base_logger import logger, wrap_try_catch, config
import psycopg2
from psycopg2 import OperationalError
from psycopg2.extensions import adapt
import pandas as pd
from datetime import date, datetime
from re import sub
from tools import string_cleaner
from bert_manager import generate_embeddings

vector_types={
	"taches":"t",
	"remarques":"r",
	"unstructured":"u",
	"sinistre":"s"
}

wrap_try_catch(logger.critical)
def create_connection():
	"""Create a database connection to PostgreSQL"""
	connection = psycopg2.connect(
		database=config.db_name,
		user=config.db_user,
		password=config.db_password,
		host=config.db_host,
		port=config.db_port,
	)
	logger.info("Connection to PostgreSQL DB successful")
	return connection

def escape_string_for_sql(string_original:str, add_single_quotes:bool = False) -> str:
	string_original = sub(r'[^\x00-\xFF]', '', string_original)
	cleaned_string = str(adapt(string_original)).replace("\n", " ")
	cleaned_string = sub(r'\s+', ' ', cleaned_string.strip())
	if not add_single_quotes:
		cleaned_string=cleaned_string[1:-1]
	return cleaned_string

def execute_query(connection, query, df_columns):
	"""Execute a query and return results as a pandas DataFrame"""
	cursor = connection.cursor()
	df = None
	try:
		cursor.execute(query)
		df = pd.DataFrame(cursor.fetchall(), columns=df_columns)
	except Exception as e:
		logger.error(f"The error '{e}' occurred. Rolling back...")
	finally:
		cursor.close()
	return df

def execute_non_query(connection, query, params=None):
	"""Execute a non-SELECT query (INSERT, UPDATE, DELETE, etc.)"""
	row_count = -1

	try:
		with connection.cursor() as cursor:
			cursor.execute(query, params)
			row_count = cursor.rowcount

		connection.commit()
		logger.debug(f"Query executed successfully. Affected rows: {row_count}")

	except Exception as e:
		connection.rollback()
		logger.error(f"The error '{e}' occurred. Rolling back...")
		row_count = -2

	return row_count



def execute_sql_file(connection, sql_file):
	"""Execute a non-SELECT query (INSERT, UPDATE, DELETE, etc.)"""
	cursor = connection.cursor()
	sql_successful=True
	try:
		cursor.execute(open(sql_file, "r").read())
		connection.commit()
		logger.debug("Query executed successfully. Committing changes...")
	except Exception as e:
		logger.error(f"The error '{e}' occurred. Rolling back...")
		connection.rollback()
		sql_successful=False
	finally:
		cursor.close()
	return sql_successful


def reboot_vectors_table(connection)->str:

	query="DROP TABLE IF EXISTS Vectors CASCADE;"
	if execute_non_query(connection, query)<-1:
		return "Error while dropping vector table"

	query=f"""
		CREATE TABLE Vectors (
			vector_id    	VARCHAR(64) PRIMARY KEY,
			chantier    	VARCHAR(200),
			lot 			VARCHAR(500),
			vector_type 	VARCHAR(1),
			vector_text     TEXT,
			embedding   	vector({config.llm_embedding_vector_len})
		);
	"""
	if execute_non_query(connection, query)<-1:
		return "Error while creating vector table"

	return ""

def reboot_occurances_table(connection)->str:

	query="DROP TABLE IF EXISTS Occurances CASCADE;"
	if execute_non_query(connection, query)<-1:
		return "Error while dropping occurances table"

	query=f"""
		CREATE TABLE Occurances (
			occurance_id 	BIGINT GENERATED ALWAYS AS IDENTITY,
			vector_id    	VARCHAR(64) REFERENCES Vectors(vector_id),
			occurance_date 			DATE NOT NULL,
			PRIMARY KEY (occurance_id)
		);
	"""

	if execute_non_query(connection, query)<-1:
		return "Error while creating occurances table"

	return ""

def reboot_ollama_history_table(connection)->str:

	query="DROP TABLE IF EXISTS Calls CASCADE;"
	if execute_non_query(connection, query)<-1:
		return "Error while dropping occurances table"

	query=f"""
		CREATE TABLE Calls (
			call_id 				BIGINT GENERATED ALWAYS AS IDENTITY,
			system_prompt    		TEXT,
			user_prompt    			TEXT,
			model 					VARCHAR(100),
			response 				TEXT,
			reasoning 				TEXT,
			PRIMARY KEY (call_id)
		);
	"""

	if execute_non_query(connection, query)<-1:
		return "Error while creating occurances table"

	return ""

@wrap_try_catch()
def insert_ollama_historic(connection, raw_text_dict):
	INSERT_VECTOR_QUERY = """
		INSERT INTO Calls (
			system_prompt,
			user_prompt,
			model,
			response,
			reasoning
		) VALUES (%s, %s, %s, %s, %s)
		"""

	params = (
		raw_text_dict["system_prompt"],
		raw_text_dict["user_prompt"],
		raw_text_dict["model"],  
		raw_text_dict["response"],
		raw_text_dict["reasoning"],
	)

	result = execute_non_query(connection, INSERT_VECTOR_QUERY, params)

	if result < 0:
		raise RuntimeError("Error while inserting in vector table")

@wrap_try_catch(logger.critical)
def initialize_vector_table(connection):
	logger.debug("Initializing vector table. This should not be running every search!")

	
	query="CREATE EXTENSION IF NOT EXISTS vector;"
	if execute_non_query(connection, query)<-1:
		raise RuntimeError("Failure at creating vector extension")

	err_msg = reboot_vectors_table(connection)
	if err_msg:
		raise RuntimeError(err_msg)

	err_msg=reboot_occurances_table(connection)
	if err_msg:
		raise RuntimeError(err_msg) 

	err_msg=reboot_ollama_history_table(connection)
	if err_msg:
		raise RuntimeError(err_msg)
	

	return True


@wrap_try_catch()
def insert_date_of_occurance(connection, chunk):
	total=check_if_vector_exists(connection, chunk)
	if total==0:
		insert_chunks_with_vectors(connection, chunk)
	INSERT_VECTOR_QUERY = """
		INSERT INTO Occurances (
			vector_id,
			occurance_date
		) VALUES (%s, %s)
		"""
		
	params = (
		chunk["chunkId"],
		chunk["date"],
	)

	result = execute_non_query(connection, INSERT_VECTOR_QUERY, params)

	if result < 0:
		raise RuntimeError("Error while inserting in occurance table")

@wrap_try_catch()
def insert_chunks_with_vectors(connection, chunk):
	INSERT_VECTOR_QUERY = """
		INSERT INTO Vectors (
			vector_id,
			chantier,
			lot,
			vector_type,
			vector_text,
			embedding
		) VALUES (%s, %s, %s, %s, %s, %s)
		"""

	params = (
		chunk["chunkId"],
		chunk["chantier"],
		chunk["lot"],  
		chunk["type"],
		chunk["text"],
		chunk["embedding"],
	)

	result = execute_non_query(connection, INSERT_VECTOR_QUERY, params)

	if result < 0:
		raise RuntimeError("Error while inserting in vector table")

@wrap_try_catch()
def check_if_vector_exists(connection, chunk):
	query = f"""
	SELECT COUNT(*) AS total FROM Vectors
	WHERE vector_id='{chunk['chunkId']}';
	"""
	df = execute_query(connection, query, ['total'])
	return df.iloc[0]['total']

@wrap_try_catch()
def cosine_vector_search(connection, string2vectorize:str=None, vector_type:str=None, chantier:str=None, lot:str=None):
	if string2vectorize is None:
		raise RuntimeError('Failed to find string to vectorize')
	vector=generate_embeddings(string2vectorize)
	where=""
	if string_cleaner(vector_type) or string_cleaner(chantier) or string_cleaner(lot):
		where=" WHERE "
		if string_cleaner(vector_type):
			where+=f"vector_type='{vector_type.strip()}' AND "
		if string_cleaner(chantier):
			where+=f"chantier='{chantier.strip()}' AND "
		if string_cleaner(lot):
			where+=f"lot LIKE '{lot.strip()}%' AND "
		where=where[:-5]
	query = f"""
	SELECT vector_id, chantier, lot, vector_type, vector_text FROM Vectors
	{where}
	ORDER BY embedding <=> '{vector}'
	FETCH FIRST {config.k_most_similar} ROW ONLY;
	"""
	df = execute_query(connection, query, ['vector_id', 'chantier', 'lot', 'vector_type', 'vector_text'])
	return df