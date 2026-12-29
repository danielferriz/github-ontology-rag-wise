MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (ex:Element)<-[:HAS_ELEMENT]-(s:Sinistre)

WHERE ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Eleme")

RETURN DISTINCT ex.name AS element, l.name AS lot

ORDER BY lot, element;
