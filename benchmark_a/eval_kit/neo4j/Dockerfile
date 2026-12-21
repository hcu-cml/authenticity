# Neo4j for the Benchmark A rerun: the version that wrote the AuthentiCity dumps
# (a dump loads only into this version or newer) plus the two plugins the gold
# answers were verified with (APOC 2025.10.1 core, Neo4j Spatial 2025.10.0).
FROM neo4j:2025.10.1

COPY conf/neo4j.conf /var/lib/neo4j/conf/neo4j.conf
COPY conf/apoc.conf  /var/lib/neo4j/conf/apoc.conf
COPY plugins/*.jar   /var/lib/neo4j/plugins/

RUN chown -R neo4j:neo4j /var/lib/neo4j/conf /var/lib/neo4j/plugins \
    && chmod 640 /var/lib/neo4j/conf/neo4j.conf /var/lib/neo4j/conf/apoc.conf \
    && chmod 644 /var/lib/neo4j/plugins/*.jar

EXPOSE 7474 7687
USER neo4j
