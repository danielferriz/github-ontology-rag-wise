from base_logger import logger, wrap_try_catch, config

import os
from pathlib import Path
from hashlib import sha256
import pandas as pd

def bulk2hash(bulk:str=None)->str:
	if bulk is None or not bulk:
		return ""
	return sha256(bulk.encode('utf-8')).hexdigest()

def is_valid_file_path(input_value)->str:
	"""
	Validates if the input is a string and if that string represents an existing local file.
	
	Args:
		input_value: The input to validate (can be any type)
		
	Returns:
		string: Error message if any, empty string if valid input
	"""
	# Check if input is a string
	if not isinstance(input_value, str):
		return "Input is not a String"

	input_value=input_value.strip()
	if not input_value:
		return "Empty String"

	try:
		# Use pathlib for better path handling
		path = Path(input_value)
		if not path.exists():
			return "Directory does not exist"
		if not path.is_file():
			return "Input is not a directory"
		return ""
	except Exception as ex:
		# Handle cases where the path is invalid or cannot be accessed
		return str(ex)

def is_valid_directory_path(input_value)->str:
	"""
	Validates if the input is a string and if that string represents an existing local directory.
	
	Args:
		input_value: The input to validate (can be any type)
		
	Returns:
		str: Error message if any, empty string if valid input
		
	"""
	# Check if input is a string
	if not isinstance(input_value, str):
		return "Input is not a String"

	input_value=input_value.strip()
	if not input_value:
		return "Empty String"
	
	# Check if the string represents an existing directory
	try:
		# Use pathlib for better path handling
		path = Path(input_value)
		if not path.exists():
			return "Directory does not exist"
		if not path.is_dir():
			return "Input is not a directory"
		return ""
	except Exception as ex:
		# Handle cases where the path is invalid or cannot be accessed
		return str(ex)

@wrap_try_catch()
def get_parent_directory(file_path:str=None)->str:
	"""
	Receives a string representing a file path and returns its parent directory.
	
	Args:
		file_path (str): Path to a valid file in the local filesystem
		
	Returns:
		str: The parent directory path as a string
		
	"""
	err_msg=is_valid_file_path(file_path)
	if err_msg:
		raise ValueError(f"Invalid file path: {e}")
	
	# Use pathlib to handle the path manipulation
	try:
		path = Path(file_path)
		parent_dir = str(path.parent)
		if "/" in parent_dir:
			parent_dir=parent_dir[parent_dir.rfind('/')+1:]
		# Convert back to string and normalize
		return parent_dir
	except Exception as e:
		raise ValueError(f"Invalid file path: {e}")

@wrap_try_catch()
def list_all_pdf_files(corpus_path:str=None):
	err_msg = is_valid_directory_path(corpus_path)
	if err_msg:
		raise ValueError(err_msg)
	pdf_files = []
	for root, dirs, files in os.walk(corpus_path):
		for file in files:
			if file.lower().endswith('.pdf'):
				pdf_files.append(os.path.join(root, file))
	return pdf_files


@wrap_try_catch()
def xlsx_to_dict(file_path:str):
	"""
	Read an Excel file with multiple sheets and convert each sheet to a DataFrame.
	
	Args:
		file_path (str or Path): Path to the Excel file
		
	Returns:
		dict: Dictionary where keys are sheet names and values are DataFrames
		
	Example:
		>>> data_dict = xlsx_to_dict('data.xlsx')
		>>> print(list(data_dict.keys()))
		['Sheet1', 'Sheet2', 'Sheet3']
		>>> print(data_dict['Sheet1'].head())
		# Returns first few rows of Sheet1 DataFrame
	"""
	# Convert to Path object for better handling
	err_msg=is_valid_file_path(file_path)
	if err_msg:
		raise ValueError(err_msg)

	file_path = Path(file_path)
	
	# Check if file has .xlsx extension
	if file_path.suffix.lower() not in ['.xlsx', '.xls']:
		raise ValueError(f"File must be an Excel file (.xlsx or .xls): {file_path}")
	

	# Read all sheets into a dictionary of DataFrames
	data_dict = pd.read_excel(file_path, sheet_name=None)
	
	# Verify that we got a dictionary (read_excel with sheet_name=None returns dict)
	if not isinstance(data_dict, dict):
		raise ValueError("Failed to read Excel file sheets")
		
	return data_dict

def unify_chantier_name(chantier:str=None)->str:
	if chantier is None or not isinstance(chantier, str) or not chantier.strip():
		return 'Default'
	chantier=chantier.upper().strip()
	default_values=["RIVADOUR", "MARINADOUR", "BASOA"]
	for val in default_values:
		if val in chantier:
			return val
	return chantier

def string_cleaner(text:str=None)->str:
	if text is None or not isinstance(text, str):
		return ""
	return text.strip()
