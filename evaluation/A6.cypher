MATCH (c:Chantier)-[:HAS_LOT]->(l:Lot)-[:HAS_RESPONSABLE]->(r:Responsable)
MATCH (r2:Responsable)<-[:HAS_RESPONSABLE]-(l2:Lot)<-[:HAS_LOT]-(c2:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s)
MATCH (l2:Lot)-[:HAS_TASK]->(t)

WHERE c.name='Proj 1' AND l.name= 'ETANCHÉITÉ' AND r.entreprise= r2.entreprise

RETURN  r2.entreprise AS responsible, c2.name AS chantier, l2.name AS lot, s.desc AS damage,  s.date AS date

ORDER BY responsible, chantier, lot, damage, date DESC;
