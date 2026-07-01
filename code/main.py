from base_logger import logger, load_config
from argparse import Namespace
from ollama import Client
from setup import init, fill_vector_db, fill_neo4j
from postgresql_interface import create_connection

def validate_if_parameter_exists(config, parameter_name:str='')->str:
	if not hasattr(config, parameter_name):
		return f"Parameter '{parameter_name}' not found"
	return ""

def validate_string_parameter(config, parameter_name:str='')->str:
	err_msg=validate_if_parameter_exists(config, parameter_name)
	if err_msg:
		return err_msg
	parameter=getattr(config,parameter_name)
	if not isinstance(parameter, str) or not parameter:
		return f"Parameter '{parameter_name}' MUST be a non-empty string. Current type: '{type(parameter)}'. Current value: {parameter}"
	return ''

def validate_integer_parameter(config, parameter_name:str='')->str:
	err_msg=validate_if_parameter_exists(config, parameter_name)
	if err_msg:
		return err_msg
	parameter=getattr(config,parameter_name)
	if not isinstance(parameter, int) or parameter<=0:
		return f"Parameter '{parameter_name}' can only be an INTEGER greater than zero. Current type: '{type(parameter)}'. Current value: {parameter}"
	return ''

def validate_config(config):

	if config is None:
		print('Configuration file wasn\'t initilized properly.')
		return False
	if not isinstance(config, Namespace):
		print('Configuration was initilized as type: '+str(type(config)))
		return False

	non_empty_string_required_variables = [	'ollama_model', 	'prompt_xlsx', 		'neo4j_uri', 		'neo4j_user',
											'neo4j_pass', 		'ollama_host',		'bert_output_dir', 	'db_name',
											'db_user', 			'db_password', 		'db_host', 			'db_port']

	for var in non_empty_string_required_variables:
		err_msg = validate_string_parameter(config, var)
		if err_msg:
			print(err_msg)
			return False

	positive_integer_required_variables = ['llm_embedding_vector_len', 'k_most_similar']
	for var in positive_integer_required_variables:
		err_msg = validate_integer_parameter(config, var)
		if err_msg:
			print(err_msg)
			return False

	# BERT Warnings
	bert_warning_suffix='This will disable the capability of generating new BERT models.'
	warning = ''
	for k in ['bert_input_corpus', 'bert_original_model_name']:
		warning = validate_string_parameter(config, k)
		if warning:
			warning+='. '
	warning += validate_if_parameter_exists(config, 'bert_training')
	if hasattr(config, 'bert_training') and not isinstance(config.bert_training,dict):
		warning += 'Wrong type of variable "bert_training". This might lead to future errors. '
	if hasattr(config, 'bert_training') and isinstance(config.bert_training,dict):
		bert_training_keys=['num_train_epochs', 'batch_size', 'save_steps', 'mlm_probability']
		for k in bert_training_keys:
			if k not in config.bert_training.keys():
				warning += f'Key for "bert_training" attribute "{k}" not found in config. This might lead to future errors. '
	if warning:
		print(f"WARNING: {warning}. {bert_warning_suffix}")

	# Postgresql warnings
	for k in ['unstructured_pdf_path','unstructured_xlsx_file', 'unstructured_xlsx_file_sinistres']:
		warning = validate_string_parameter(config, k)
		if warning:
			print(f"WARNING: {warning}. This might cause an issue when implementing Vector DBs")

	# Neo4j warnings
	for k in ['ttl_ontologies_dir','ontologies_summary_xlsx']:
		warning = validate_string_parameter(config, k)
		if warning:
			print(f"WARNING: {warning}. This might cause an issue when implementing GraphRAG")



	return True

def main():
	config=load_config()
	if not validate_config(config):
		return

	try:
		client = Client(
		  host=config.ollama_host,
		  headers={'x-some-header': 'some-value'}
		)

		#test(client) # <-- from dummy

	except Exception as ex:
		logger.critical(ex)
		return

	connection = create_connection()
	if connection is None:
		return

	valid_initiation=init(connection=connection, should_init_vector_db=False, should_drop_neo4j_db=True)
	if valid_initiation is None or not valid_initiation:
		return

	#fill_vector_db(connection, include_pdf=True, include_xlsx=True)

	fill_neo4j(client, connection)




if __name__ == '__main__':
	main()