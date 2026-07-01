import pandas as pd
import os
from typing import Optional, Union
from base_logger import logger, wrap_try_catch, config

PROMPT_CATALOG={
    'ONTOLOGY_IDENTIFIER':'ontology_indentify',
    'ONTOLOGY_CLASS_ASSIGN':'ontology_class_assign'
    }

@wrap_try_catch(logger.critical)
def read_xlsx_to_dataframe(file_path: str) -> Optional[pd.DataFrame]:
    """
    Read an Excel (.xlsx) file and return its content as a pandas DataFrame.
    
    Args:
        file_path (str): Path to the .xlsx file
        
    Returns:
        pd.DataFrame: DataFrame containing the Excel file content, or None if invalid
        
    """
    if validate_xlsx_input(file_path) is  None:
        raise RuntimeError("File failed validation")
    
    df = pd.read_excel(file_path)
    # Log successful read
    logger.debug(f"Successfully read Excel file: {file_path}")        
    return df



@wrap_try_catch()
def validate_xlsx_input(file_path: str) -> Optional[bool]:

    # Input validation
    if not isinstance(file_path, str):
        raise TypeError(f"Expected file_path to be a string, got {type(file_path).__name__}")
    
    # Check if file exists
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")
    
    # Check file extension
    if not file_path.lower().endswith('.xlsx'):
        raise ValueError(f"File must be an .xlsx file, got: {file_path}")

    # Check if file is actually a file (not directory)
    if not os.path.isfile(file_path):
        raise ValueError(f"Path is not a file: {file_path}")

    return True

@wrap_try_catch()
def validate_prompt_df(df: pd.DataFrame) -> Optional[bool]:
    """
    Validate that a DataFrame contains the required columns and structure for prompt operations.
    
    This function performs comprehensive validation on a pandas DataFrame to ensure it
    has the necessary structure for prompt-related operations. It checks for proper
    DataFrame existence, non-emptiness, and required column presence for the .
    
    Args:
        df (pd.DataFrame): The DataFrame to validate
        
    Returns:
        str: Empty string if validation passes, otherwise returns a descriptive error message
        
    Example:
        >>> import pandas as pd
        >>> df = pd.DataFrame({'Id': ['1', '2'], 'Prompt': ['prompt1', 'prompt2']})
        >>> validate_prompt_df(df)
        ''
        
        >>> validate_prompt_df(None)
        "DataFrame with 'None' value"
        
        >>> validate_prompt_df(pd.DataFrame())
        "Empty DataFrame"
    """

    # Check if DataFrame is None
    if df is None:
        raise TypeError("DataFrame with 'None' value")

    # Check if DataFrame is empty
    if len(df) == 0:
        raise ValueError("Empty DataFrame")

    # Check if required columns exist
    for k in ["Id", "Prompt"]:
        if k not in df.columns:
            raise ValueError(f"Column '{k}' not found in DataFrame")

    return True

@wrap_try_catch(logger.critical)
def search_prompt_in_df(df:pd.DataFrame, id_key:str) -> str:
    """
    Search for a specific prompt in a DataFrame by its ID key.
    
    This function searches through a DataFrame to find a prompt associated with a given
    ID key. It performs validation on the DataFrame and input parameters before
    conducting the search operation.
    
    Args:
        df (pd.DataFrame): The DataFrame containing prompt data with 'Id' and 'Prompt' columns
        id_key (str): The ID key to search for in the DataFrame
        
    Returns:
        str: The prompt string if found, otherwise returns an empty string with error messages printed
        
    Example:
        >>> import pandas as pd
        >>> df = pd.DataFrame({'Id': ['1', '2'], 'Prompt': ['prompt1', 'prompt2']})
        >>> search_prompt_in_df(df, '1')
        'prompt1'
        
        >>> search_prompt_in_df(df, '3')
        "Key '3' doesn't exist. Returning empty string..."
        ''
        
        >>> search_prompt_in_df(df, '1')
        "Mutliple prompts associated to key '1'. Returning first match..."
        'prompt1'
        
    Notes:
        - If multiple entries exist for the same ID, only the first match is returned
        - Returns empty string when no match is found or validation fails
    """

    # Validate the DataFrame first
    if validate_prompt_df(df) is None:
        raise RuntimeError("DataFrame failed validation")

    # Validate that id_key is a string
    if not isinstance(id_key, str):
        raise TypeError("'id_key' must be a string")

    # Validate that id_key is not None or empty
    if id_key is None or not id_key:
        raise ValueError("Empty Key")

    # Search for the specific ID in the DataFrame
    dfx=df.loc[df['Id'] == id_key]

    # Handle case where no matching records are found
    if len(dfx) == 0:
        logger.warning(f"Key '{id_key}' doesn't exist. Returning empty string...")
        return ""

    # Handle case where multiple records match the same ID
    if len(dfx) > 1:
        logger.warning(f"Mutliple prompts associated to key '{id_key}'. Returning first match...")

    # Return the first matching prompt
    return dfx.iloc[0]['Prompt']

wrap_try_catch(logger.critical)
def read_prompt_from_xlsx(id_key:str) -> Optional[str]:
    file_path=config.prompt_xlsx
    df=read_xlsx_to_dataframe(file_path)
    if df is None:
        raise RuntimeError("Couldn't create DataFrame from provided xlsx")
    prompt = search_prompt_in_df(df, id_key)
    if prompt is None:
        raise RuntimeError("Failure when reading from file")
    return prompt




