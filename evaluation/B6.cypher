MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)-[:HAS_ELEMENT]-(e:Element)

WHERE c.name='Proj 1' 
AND  ( 
        ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Space")
        OR  ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Zone")
    )

RETURN s.desc AS sinistre, e.name AS location

ORDER BY sinistre;
