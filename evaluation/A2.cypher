MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (l)-[:HAS_RESPONSABLE]->(r:Responsable)

RETURN
l.name AS lot,
COUNT(DISTINCT s) AS sinistresCount,
COUNT(DISTINCT CASE WHEN (r.entreprise IS NULL OR NOT r.entreprise CONTAINS 'Subcontractor #1') THEN r END) AS responsablesCount

ORDER BY sinistresCount DESC;
