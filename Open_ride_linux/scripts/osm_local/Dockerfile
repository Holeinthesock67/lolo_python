# Overpass local de « Mes routes » (lot MR18, 12/12) : serveur Overpass officiel (osm-3s, sources de
# dev.overpass-api.de, version figée) et osmium, compilés dans une image Debian. Aucune requête vers un serveur
# Overpass public (overpass-api.de a banni nos requêtes le 12/12). Construite par scripts/osm_local/osm_local.py.
FROM debian:bookworm-slim
ARG OSM3S_VERSION=0.7.62.11
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential ca-certificates wget libexpat1-dev zlib1g-dev liblz4-dev osmium-tool python3 \
    && rm -rf /var/lib/apt/lists/*
RUN wget -q https://dev.overpass-api.de/releases/osm-3s_v${OSM3S_VERSION}.tar.gz -O /tmp/osm3s.tgz \
    && mkdir /src && tar xzf /tmp/osm3s.tgz -C /src --strip-components=1 \
    && cd /src && ./configure --prefix=/opt/osm3s --enable-lz4 && make -j"$(nproc)" install \
    && rm -rf /src /tmp/osm3s.tgz
ENV PATH=/opt/osm3s/bin:$PATH
COPY serveur.py /opt/serveur.py
EXPOSE 8642
CMD ["python3", "/opt/serveur.py", "/db", "8642"]
