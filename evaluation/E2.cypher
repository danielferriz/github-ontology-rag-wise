MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)-[rr:HAS_ELEMENT]-(e:Element)
WHERE c.name='Proj 1' 
    AND  ( 
            ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Space")
            OR  ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Zone")
            OR  ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/dot#DamageArea")
        )

RETURN e.name AS damageArea, COUNT(rr) AS occurances
ORDER  BY occurances DESC
