FROM postgres:18-bookworm

RUN apt-get update && apt-get install -y postgresql-18-repack