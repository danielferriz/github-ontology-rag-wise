MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)

WHERE c.name = 'Proj 1'

RETURN s.desc AS sinistre, s.date AS sinistreDate

ORDER BY sinistreDate 
