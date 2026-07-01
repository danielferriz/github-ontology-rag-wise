from rdflib import Graph, RDF, RDFS, OWL, Literal

import os
from pathlib import Path
from typing import List, Union

from base_logger import logger, wrap_try_catch

@wrap_try_catch()
def get_preferred_label_comment(graph, entities, preferred_lang="fr"):
    """
    Given a graph and a list of entities (URIs), return a dictionary mapping
    each entity to its label and comment, preferring a given language.
    """
    info = {}
    for entity in entities:
        label = None
        comment = None

        # Get labels
        labels = list(graph.objects(entity, RDFS.label))
        for lbl in labels:
            if isinstance(lbl, Literal) and lbl.language == preferred_lang:
                label = str(lbl)
                break
        if not label and labels:
            label = str(labels[0])  # fallback to any available label

        # Get comments
        comments = list(graph.objects(entity, RDFS.comment))
        for cmt in comments:
            if isinstance(cmt, Literal) and cmt.language == preferred_lang:
                comment = str(cmt)
                break
        if not comment and comments:
            comment = str(comments[0])  # fallback to any available comment

        info[str(entity)] = {"label": label, "comment": comment}

    return info

@wrap_try_catch()
def extract_ontology_info(ttl_file, preferred_lang="fr"):
    """
    Extract ontology information from a TTL file and return a dictionary
    mapping each entity URI to its concatenated label and comment.
    
    Args:
        ttl_file (str): Path to the TTL file
        preferred_lang (str): Preferred language for labels and comments
    
    Returns:
        dict: Dictionary with entity URIs as keys and concatenated label+comment as values
    """
    
    # Load the TTL file into an RDF graph
    # print(f"ttl_file: {ttl_file}")
    g = Graph()
    g.parse(ttl_file, format="ttl")

    # Extract classes
    classes = set(g.subjects(RDF.type, OWL.Class)).union(set(g.subjects(RDF.type, RDFS.Class)))
    class_info = get_preferred_label_comment(g, classes, preferred_lang="fr")

    # Extract properties (relations)
    properties = set(g.subjects(RDF.type, RDF.Property))
    property_info = get_preferred_label_comment(g, properties, preferred_lang="fr")

    # Print classes
    classes={}
    for uri, info in class_info.items():
        classes[uri]=clean_str(info['label'])+" : "+clean_str(info['comment'])

    # Print properties
    properties={}
    for uri, info in property_info.items():
        properties[uri]=clean_str(info['label'])+" : "+clean_str(info['comment'])

    return classes, properties

@wrap_try_catch()
def clean_str(str1:str=None)->str:
    if not isinstance(str1, str):
        return ""
    if not str1:
        return ""
    return str1

@wrap_try_catch()
def find_ttl_files(directory_path: str) -> List[str]:
    """
    Find all .ttl files in a directory and its subdirectories.
    
    This function validates if the provided path is an actual directory,
    then searches recursively for all files with .ttl extension.
    
    Args:
        directory_path (str): Path to the directory to search for .ttl files
        
    Returns:
        List[str]: List of absolute paths to all found .ttl files, sorted alphabetically
        
    Raises:
        ValueError: If the provided path is not a valid directory
        OSError: If there are permission issues accessing the directory
        
    Example:
        >>> find_ttl_files("/path/to/ontology/directory")
        ['/path/to/ontology/directory/file1.ttl', 
         '/path/to/ontology/directory/subdir/file2.ttl']
    """
    
    # Validate input
    if not isinstance(directory_path, str):
        raise ValueError("Directory path must be a string")
    
    # Check if directory exists and is actually a directory
    if not os.path.exists(directory_path):
        raise ValueError(f"Directory does not exist: {directory_path}")
    
    if not os.path.isdir(directory_path):
        raise ValueError(f"Path is not a directory: {directory_path}")
    
    # Check if directory is readable
    try:
        os.listdir(directory_path)
    except PermissionError:
        raise OSError(f"Permission denied accessing directory: {directory_path}")
    
    # Find all .ttl files recursively
    ttl_files = []
    
    try:
        # Walk through directory tree
        for root, dirs, files in os.walk(directory_path):
            for file in files:
                if file.lower().endswith('.ttl'):
                    # Get absolute path
                    full_path = os.path.join(root, file)
                    ttl_files.append(os.path.abspath(full_path))
                    
    except Exception as e:
        raise OSError(f"Error while searching for .ttl files in {directory_path}: {e}")
    
    # Sort results alphabetically
    ttl_files.sort()
    
    return ttl_files
