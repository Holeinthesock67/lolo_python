# Overpass local de « Mes routes » (lot MR18, 12/12) : serveur Overpass officiel (osm-3s, sources de
# dev.overpass-api.de, version figée) et osmium, compilés dans une image Debian. Aucune requête vers un serveur
# Overpass public (overpass-api.de a banni nos requêtes le 12/12). Construite par scripts/osm_local/osm_local.py.
# Reproductible (lot MR20, audit du 12/12) : image de base figée par son empreinte, archive osm-3s téléchargée et
# vérifiée (SHA-256) par osm_local.py avant la construction, puis copiée ici ; l'étiquette de l'image contient une
# empreinte de ce fichier, de serveur.py et de l'archive (tout changement fait reconstruire l'image).
FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
ARG OSM3S_VERSION=0.7.62.11
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential ca-certificates libexpat1-dev zlib1g-dev liblz4-dev osmium-tool python3 \
        autoconf automake libtool \
    && rm -rf /var/lib/apt/lists/*
COPY osm3s.tgz /tmp/osm3s.tgz
# Archive officielle (configure prêt) ou, en repli, sources GitHub de l'étiquette (dossier src/, autoreconf).
RUN mkdir /src && tar xzf /tmp/osm3s.tgz -C /src --strip-components=1 \
    && if [ -x /src/configure ]; then cd /src; else cd /src/src && autoreconf -fi; fi \
    && ./configure --prefix=/opt/osm3s --enable-lz4 && make -j"$(nproc)" install \
    && rm -rf /src /tmp/osm3s.tgz
ENV PATH=/opt/osm3s/bin:$PATH
COPY serveur.py /opt/serveur.py
EXPOSE 8642
CMD ["python3", "/opt/serveur.py", "/db", "8642"]
