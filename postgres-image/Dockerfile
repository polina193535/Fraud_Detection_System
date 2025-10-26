FROM postgres:16

# Копируем дамп в специальную папку, чтобы PostgreSQL автоматически инициализировал базу
COPY dump.sql /docker-entrypoint-initdb.d/