MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[r:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)

WHERE ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Eleme")

RETURN e.name AS element, COUNT(r) AS relatedSinistres

ORDER BY relatedSinistres DESC ,element;
