CREATE TABLE partecipazioni (
	    id SERIAL PRIMARY KEY,
		competition_type text,
        competition_level text,
        fase text,
        prova int,
        competition_location text,
        competition_date text,
        categoria text,
        gymnast_rank int,
        athlete_name text,
        societa text,
        codice_societa text,
        total_score float
);

CREATE TABLE punteggi (
	    id SERIAL PRIMARY KEY,
		partecipation_id int REFERENCES partecipazioni(id),
		nome_attrezzo text,
		punteggio float,
		nota_d float,
		nota_e float,
		bonus float,
		pen float
);