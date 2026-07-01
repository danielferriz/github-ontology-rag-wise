from neo4j import GraphDatabase
from base_logger import logger, wrap_try_catch, config

URI = config.neo4j_uri
AUTH = (config.neo4j_user, config.neo4j_pass)

@wrap_try_catch()
def delete_all_nodes_and_relationships(
    batch_size=10_000
):
    """
    Delete all nodes and relationships in batches (recommended for large DBs).
    """

    driver = GraphDatabase.driver(URI, auth=AUTH)

    query = f"""
    MATCH (n)
    WITH n LIMIT {batch_size}
    DETACH DELETE n
    """

    with driver.session() as session:
        while True:
            result = session.execute_write(
                lambda tx: tx.run(query).consume()
            )
            if result.counters.nodes_deleted == 0:
                break

    driver.close()
    return True


@wrap_try_catch()
def merge_node(node_type, key_name, key_value, props={}):
    """
    Merge a node by a single identifying property and set/update other properties.
    :param node_type: label of the node (e.g. 'Person')
    :param key_name: identifying property name (e.g. 'email')
    :param key_value: identifying property value (e.g. 'a@b.com')
    :param props: dict of additional properties
    """

    if props is None:
        props = {}

    driver = GraphDatabase.driver(URI, auth=AUTH)
    query = f"""
    MERGE (n:{node_type} {{{key_name}: $key_value}})
    SET n += $props
    """

    logger.info(query.replace('$props',str(props)))

    with driver.session() as session:
        session.run(
            query,
            key_value=key_value,
            props=props
        )

    driver.close()


@wrap_try_catch()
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
    """
    Merge a relationship between two nodes, creating the nodes if necessary.

    :param left_type: Label of left node (e.g. 'Person')
    :param left_key_name: Key property name for left node (e.g. 'email')
    :param left_key_value: Key property value for left node
    :param right_type: Label of right node (e.g. 'Movie')
    :param right_key_name: Key property name for right node (e.g. 'title')
    :param right_key_value: Key property value for right node
    :param rel_type: Relationship type (e.g. 'ACTED_IN')
    :param rel_props: Dict of relationship properties
    """

    if rel_props is None:
        rel_props = {}

    driver = GraphDatabase.driver(URI, auth=AUTH)

    query = f"""
    MERGE (a:{left_type} {{{left_key_name}: $left_value}})
    MERGE (b:{right_type} {{{right_key_name}: $right_value}})
    MERGE (a)-[r:{rel_type}]->(b)
    SET r += $rel_props
    """

    logger.info(query.replace('$rel_props',str(rel_props)).replace('$left_value',str(left_key_value)).replace('$right_value',str(right_key_value)))

    with driver.session() as session:
        session.run(
            query,
            left_value=left_key_value,
            right_value=right_key_value,
            rel_props=rel_props
        )

    driver.close()


@wrap_try_catch()
def get_ontclasses_by_name(node_label, name_value):
    """
    Return the 'ontclasses' property of a node with a given 'name' property.
    
    :param node_label: Label of the node (e.g., "Person")
    :param name_value: Value of the 'name' property to search for
    :return: Value of 'ontclasses' property if node exists, else None
    """
    
    driver = GraphDatabase.driver(URI, auth=AUTH)
    result_value = None

    query = f"""
    MATCH (n:{node_label} {{name: $name}})
    RETURN n.ontclasses AS ontclasses
    LIMIT 1
    """

    with driver.session() as session:
        record = session.run(query, name=name_value).single()
        if record:
            result_value = record["ontclasses"]

    driver.close()
    return result_value


@wrap_try_catch()
def run_generic_query(query:str=""):

    if query is None or not query:
        return None

    driver = GraphDatabase.driver(URI, auth=AUTH)
    record = None

    with driver.session() as session:
        record = session.run(query, name=name_value).single()

    driver.close()
    return record
