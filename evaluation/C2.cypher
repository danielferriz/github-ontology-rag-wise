MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (l)-[:HAS_RESPONSABLE]->(r:Responsable)

RETURN r.entreprise AS responsable, l.name AS lot, COUNT(DISTINCT e) AS linkingElement

ORDER BY  linkingElement DESC
