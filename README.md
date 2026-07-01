# Ontology RAG tasks and sinistres



## Getting started

Run:

```
docker-compose -f docker-compose-wollama.yml up -d
```


If neo4j struggles to start the DB, in the volume - ./neo4j_test/neo4j/import:/var/lib/neo4j/import is stored the latest version of the KG DB.

Test the KG to answer the research questions:

### A2. Which work packages are systematically subcontracted and most commonly associated with complications?

```
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (l)-[:HAS_RESPONSABLE]->(r:Responsable)

RETURN
l.name AS lot,
COUNT(DISTINCT s) AS sinistresCount,
COUNT(DISTINCT CASE WHEN (r.entreprise IS NULL OR NOT r.entreprise CONTAINS 'Company A') THEN r END) AS responsablesCount

ORDER BY sinistresCount DESC;
```

### A6. Which contractor carried out the waterproofing work package on construction project \textbf{X}, and is this contractor involved in similar incidents on other projects?

```
\begin{lstlisting}
MATCH (c:Chantier)-[:HAS_LOT]->(l:Lot)-[:HAS_RESPONSABLE]->(r:Responsable)
MATCH (r2:Responsable)<-[:HAS_RESPONSABLE]-(l2:Lot)<-[:HAS_LOT]-(c2:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s)
MATCH (l2:Lot)-[:HAS_TASK]->(t)

WHERE c.name='Project P' AND l.name= 'ETANCHÉITÉ' AND r.entreprise= r2.entreprise

RETURN  r2.entreprise AS responsible, c2.name AS chantier, l2.name AS lot, s.desc AS damage,  s.date AS date

ORDER BY responsible, chantier, lot, damage, date DESC;
```

### B1. Which types of claims are the most frequently recorded in the database?

```
MATCH (s:Sinistre)-[r:HAS_ELEMENT]-(e:Element)
WHERE ANY(ontclass IN e.ontclasses WHERE ontclass ENDS WITH "#Damage")
RETURN e.name AS element, COUNT(DISTINCT r) AS sinistresCount
ORDER BY sinistresCount DESC;
```


### B2. Can a typology of claims be established according to work package or building type?

```
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (ex:Element)<-[:HAS_ELEMENT]-(s:Sinistre)

WHERE ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Eleme")

RETURN DISTINCT ex.name AS element, l.name AS lot

ORDER BY lot, element;
```


### B3. Do recurring defects affect specific building components (e.g., roofing, foundations, utility networks)?

```
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[r:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)

WHERE ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Eleme")

RETURN e.name AS element, COUNT(r) AS relatedSinistres

ORDER BY relatedSinistres DESC ,element;
```


### B4. Which claims have been recorded for construction project \textbf{X}, and on what dates did they occur?

```
MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)

WHERE c.name = 'Project P'

RETURN s.desc AS sinistre, s.date AS sinistreDate

ORDER BY sinistreDate 
```


### B6. Is claim \textbf{X}, affecting building \textbf{Y}, located in an area exposed to external hazards (e.g., rainfall, frost, ground settlement)?

```
MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)-[:HAS_ELEMENT]-(e:Element)

WHERE c.name='BASOA' 
AND  ( 
        ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Space")
        OR  ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Zone")
    )

RETURN s.desc AS sinistre, e.name AS location

ORDER BY sinistre;
```


### C2. Are specific contractors or work packages consistently associated with recurring defects?

```
MATCH (t:Task)-[:HAS_ELEMENT]->(e:Element)<-[:HAS_ELEMENT]-(s:Sinistre)
MATCH (t)<-[:HAS_TASK]-(l:Lot)<-[:HAS_LOT]-(c:Chantier)-[:HAS_SINISTRE]->(s)
MATCH (l)-[:HAS_RESPONSABLE]->(r:Responsable)

RETURN r.entreprise AS responsable, l.name AS lot, COUNT(DISTINCT e) AS linkingElement

ORDER BY  linkingElement DESC
```


### E1. How many distinct claims have affected building \textbf{X}, and what are their types and locations?

```
MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)

WHERE c.name = 'Project P'

RETURN s.desc AS sinistre, s.date AS sinistreDate

ORDER BY sinistreDate
```


### E2. Are the claims concentrated within a specific area of the building?

```
MATCH (c:Chantier)-[:HAS_SINISTRE]->(s:Sinistre)-[rr:HAS_ELEMENT]-(e:Element)
WHERE c.name='Project P' 
    AND  ( 
            ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Space")
            OR  ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/bot#Zone")
            OR  ANY(ontclass IN e.ontclasses WHERE ontclass CONTAINS "/dot#DamageArea")
        )

RETURN e.name AS damageArea, COUNT(rr) AS occurances
ORDER  BY occurances DESC
```

## Further instructions

This version of the software also allows the configuration of a vector database for analysis and comparisons. To this end, the current version uses the python and the postgres services to create BERT embeddings from unstructured input (only PDF files). If furhter investigation of this application is needed, please validate the config.yaml file of the python service.