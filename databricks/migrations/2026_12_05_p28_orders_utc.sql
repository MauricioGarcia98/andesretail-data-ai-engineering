-- P-28 · Migración ÚNICA: pasar a UTC lo que ya estaba en silver en hora local de Argentina.
-- Correr UNA vez por catálogo (dev y prod) ANTES del primer silver_batch con la conversión.
-- Por qué no reconstruir silver desde bronze: también serviría, pero esto es más barato y deja historia.
UPDATE ${catalog}.silver.orders
   SET created_at = to_utc_timestamp(created_at, 'America/Argentina/Buenos_Aires'),
       updated_at = to_utc_timestamp(updated_at, 'America/Argentina/Buenos_Aires');
UPDATE ${catalog}.silver.reviews
   SET created_at = to_utc_timestamp(created_at, 'America/Argentina/Buenos_Aires');
