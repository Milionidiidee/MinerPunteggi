CREATE TABLE staging_json (
    raw_data text
);

COPY staging_json 
FROM 'D:/Tommaso/CGN/MinerPunteggi/NDJSON_classifiche_individuali_silver_2024.json' 
WITH (FORMAT csv, QUOTE e'\x01', DELIMITER e'\x02');

-- STEP 1: Prepare the data and grab the next IDs in advance
WITH prepared_data AS (
    SELECT 
        -- Manually grab the next ID from the sequence
        nextval('partecipazioni_id_seq') AS generated_id, 
        
        -- cast to jsonb here so we don't have to do it later
        raw_data::jsonb AS data 
    FROM staging_json
),

-- STEP 2: Insert the "Parents" using the generated ID
insert_parents AS (
    INSERT INTO partecipazioni (
		id,
		competition_type,
        competition_level,
        fase,
        prova,
        competition_location,
        competition_date,
        categoria,
        gymnast_rank,
        athlete_name,
        societa,
        codice_societa,
        total_score) -- Ensure 'id' is in this list
    SELECT 
        generated_id, 
        data->>'competition_type',
        data->>'level',
		data->>'fase',
        (data->>'prova')::int,
		data->>'location',
        data->>'date',
		data->>'categorie',
		(data->>'rank')::int,
		data->>'athlete_name',
		data->>'societa',
		data->>'codice_societa',
		(data->>'total_score')::float
    FROM prepared_data
)

-- STEP 3: Insert the "Children" using the SAME generated ID
INSERT INTO  punteggi (
	partecipation_id,
	nome_attrezzo,
	punteggio,
	nota_d,
	nota_e,
	bonus,
	pen
)
SELECT 
    generated_id,             -- Use the ID we generated in Step 1
    punteggio_item::jsonb->>'nome_attrezzo',
    (punteggio_item::jsonb->>'punteggio')::float,
	(punteggio_item::jsonb->>'d')::float,
	(punteggio_item::jsonb->>'e')::float,
	(punteggio_item::jsonb->>'b')::float,
	(punteggio_item::jsonb->>'pen')::float
FROM prepared_data
-- Explode the array from the prepared data
CROSS JOIN LATERAL jsonb_array_elements(data->'attrezzi') AS punteggio_item;

DROP TABLE staging_json;