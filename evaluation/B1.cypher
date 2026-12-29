MATCH (s:Sinistre)-[r:HAS_ELEMENT]-(e:Element)
WHERE ANY(ontclass IN e.ontclasses WHERE ontclass ENDS WITH "#Damage")
RETURN e.name AS element, COUNT(DISTINCT r) AS sinistresCount
ORDER BY sinistresCount DESC;
