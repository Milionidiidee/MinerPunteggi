- Vengono inseriti i link dei file da scaricare in linksToRawData.txt (qui i commenti si fanno con -- e sono solo su singola linea)
- si esegue python download_files.py
- si esegue extract.py

# Obbiettivo
L'obbiettivo di questa repo è quella di creare un analisi sui punteggi delle gare GAM (Ginnastica Artistica Maschile). Inizieremo analizzando unicamente le gare silver individuali.

# Funzionamento
I file vengono scaricati attraverso lo script "download_files.py". Questo prende le informazioni dal file di testo "linksToRawData.txt".
Succcessivamente "extract.py" estrae tutti i dati e li renderizza in un file .json.
I file vengono poi trasformati in .csv per l'importazione nel database: le query sono visibili nella cartella sql/.

# Struttura dei dati
## Bronze
Il livello bronze è il livello di importazione dei dati grezzi.
**partecipazioni**
In questa tabella sono presenti tutte le diverse partecipazioni di ogni ginnasta ad ogni competizione.
- **id** Primary key del database.
- **competition_type** Il tipo di competizione a cui la partecipazione si riferisce. Può essere di due tipi: INDIVIDUALE o SQUADRE.
- **fase** La fase della competizione, può essere Regionale, Interregionale, Nazionale, Internazionale.
- **prova** Ogni anno possono essere eseguite più prove di una stessa competizione. Il massimo di prove è 3 per semestre. Riferirsi per sicurezza al TUNS 2026 (Testo unico norme sportive) pubblicato dalla federginnastica.
- **competition_location** Dove la gara si è svolta
- **competition_date** Quando la gara è stata svolta.
- **categoria** Categoria d'età, attualmente le categorie GAM sono (A1,A2,A3,J1,J2,S) per le gare SILVER, mentre sono (A1,A2,A3,A4,A5,A6,J1,J2,S) per le gare GOLD.
- **gymnast_rank** posizione in classifica per quella specifica gara.
- **athlete_name** nome dell'atleta.
- **societa** nome della società dell'atleta.
- **codice_societa** codice assegnato alla società dalla federazione. La prima cifra rappresenta il comitato regionale di appartenenza.
- **total_score** punteggio totale ottenuto nella specifica competizione. Ogni competizione ha regole precise per il calcolo del punteggio totale.

**punteggi**
Questa tabella associa ad ogni id di partecipazione il punteggio ottenuto allo specifico attrezzo.
- **id** primary key
- **partecipation_id** partecipazione durante la quale il punteggio è stato realizzato.
- **nome_attrezzo** classificazione dell'attrezzo, può essere CORPO LIBERO, ANELLI, CAVALLO CON MANIGLIE, FUNGHETTO, ANELLI, VOLTEGGIO, PARALLELE, SBARRA, MINITRAMPOLINO.
- **punteggio** punteggio totale ottenuto all'attrezzo.
- **nota_d** nota d. A volte include il bonus
- **nota_e** nota e
- **bonus** vedi programmi tecnici per capire cosa sono i bonus
- **pen** penalità 