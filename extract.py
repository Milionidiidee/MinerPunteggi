import pdfplumber
import pandas as pd
import json
import ndjson
import re
import os

class GymParser:
    def __init__(self):
        # Keyword per identificare gli attrezzi dentro i pdf
        self.apparatus_keywords = [
            "CORPO LIBERO", "VOLTEGGIO", "MINITRAMPOLINO", "SBARRA", 
            "PARALLELE", "CAVALLO CON MANIGLIE", "ANELLI", "TRAVE", "CINGHIETTI"
        ]

    def parse_score(self, score_str):
        """Pulisce e converte i punteggi (es. '11,500' -> 11.5)."""
        if not score_str: # if null is passed there is no score.
            return 0.0
        # Rimuove caratteri non numerici tranne la virgola e il punto
        clean_str = re.sub(r'[^\d,.]', '', score_str)
        try:
            return float(clean_str.replace(',', '.'))
        except ValueError as err:
            print("Error while parsing scores: " + err)
            return 0.0

    def detect_file_type(self, text):
        """Determina se il file è Individuale o Squadra (Serie D)."""
        if "SERIE D" in text or "SQUADRA" in text:
            return "TEAM"
        return "INDIVIDUAL"
    
    def get_category_code(self, text):
        """Mappa le categorie estese in codici brevi (A1, A2, J1, S, etc.)."""
        text = text.upper()
        if "ALLIEVI 1" in text: return "A1"
        if "ALLIEVI 2" in text: return "A2"
        if "ALLIEVI 3" in text: return "A3"
        if "ALLIEVI 4" in text: return "A4"
        if "ALLIEVI 5" in text: return "A5"
        if "ALLIEVI 6" in text: return "A6"
        if "JUNIOR 1" in text: return "J1"
        if "JUNIOR 2" in text: return "J2"
        if "JUNIOR 3" in text: return "J3"
        if "SENIOR" in text: return "S"
        return text # Fallback

    def parse_individual(self, pdf):
        """
        Estrae dati classifiche individuali con metadati specifici e dettaglio attrezzi.
        Format: competition_type, level, fase, prova, location, date, categorie, 
        societa, codice_societa, attrezzi (con D, E, B, Pen).
        """
        results = []
        
        # --- Metadata Globali (Inizializzazione) ---
        competition_metadata = {
            "competition_type": "INDIVIDUAL", # We are in the parse_individual function
            "level": None,      # LA, LB, LC... (Le gare GOLD non hanno livello)
            "fase": None,       # Regionale, Interregionale, Nazionale
            "prova": None,      # 1, 2, 3...
            "location": None,
            "date": None
        }

        # --- Fase 1: Estrazione Header (Solo prime righe della prima pagina) ---
        first_page_text = pdf.pages[0].extract_text()
        header_lines = first_page_text.split('\n')[:10] # Guarda le prime 10 righe
        
        for line in header_lines:
            # Ricerca livello (Cerca LA, LB, LC, LD, LE isolati)
            # attenzione: i livelli sono solamente per le competizioni Silver
            level_match = re.search(r'\b(L[A-E])\b', line)
            if level_match and not competition_metadata["level"]:
                competition_metadata["level"] = level_match.group(1)
            if "ECCELLENZA" in line and not competition_metadata["level"]:
                competition_metadata["level"] = "LE"
            
            # Prova (es. 4^ PROVA)
            prova_match = re.search(r'(\d+)\^?\s*PROVA', line)
            if prova_match and not competition_metadata["prova"]:
                competition_metadata["prova"] = int(prova_match.group(1))

            # Luogo e Data (es. "Cassano D Adda, 1/1 Novembre 2025")
            # Cerca una riga che contiene una data, assume che ciò che c'è prima della virgola è il luogo
            # Di solito nei file forniti luogo e data sono su una linea a parte così formattata
            if re.search(r'\d{4}', line) and "," in line:
                parts = line.split(',', 1)
                competition_metadata["location"] = parts[0].strip()
                competition_metadata["date"] = parts[1].strip()

            # Fase
            if not competition_metadata["fase"]:
                if "INTERREGIONALE" in line:
                    competition_metadata["fase"] = "INTERREGIONALE"
                elif "REGIONALE" in line:
                    competition_metadata["fase"] = "REGIONALE"
                elif "NAZIONALE" in line:
                    competition_metadata["fase"] = "NAZIONALE"

        # --- Fase 2: Parsing Atleti ---
        current_category = None
        current_athlete = None
        
        for page in pdf.pages:
            text = page.extract_text(x_tolerance=2, y_tolerance=3) # Extract text in pages
            if not text: continue # Se la riga è vuota saltiamo
            if "Prova n. " in text or "REG. del " in text: continue # Se la riga contiene prova n. vuol dire che è la fine della seconda prova regionale, non ci interessano questi dati. Uguale REG. del

            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                
                # Skip righe inutili
                if any(x in line for x in ["Powered by", "Pagina", "Mod. C", "The following table"]):
                    continue

                # 1. Rileva Categoria (es. CLASSIFICA INDIVIDUALE ALLIEVI 1)
                if any(x in line for x in ["ALLIEVI", "JUNIOR", "SENIOR"]):
                    if any(x in line for x in ["CAMPIONATO", "PROVVISORIA"]): # salta se voglio mettere come categoria il titolo del campionato
                        continue
                    # Pulisci la stringa per trovare la categoria
                    clean_cat = line.replace("CLASSIFICA INDIVIDUALE", "").strip()
                    clean_cat = re.sub(r'["\',]', '', clean_cat).strip()
                    current_category = self.get_category_code(clean_cat)
                    continue

                # Rileva Inizio Atleta (Rank + Nome)
                # Es: "1 CEPPI LORENZO"
                athlete_match = re.match(r'^([A-Z\s\']+)$', line)
                is_apparatus_line = any(kw in line for kw in self.apparatus_keywords)
                
                if athlete_match and not is_apparatus_line and not any(x in line for x in ["CAMPIONATO", "PROVVISORIA"]): # se è una linea che inizia l'atleta
                    # Salva atleta precedente se esiste
                    if current_athlete:
                        results.append(current_athlete)

                    rank = -1#int(athlete_match.group(1))
                    name = athlete_match.group(1).strip()
                    
                    # Crea nuovo oggetto atleta con i metadati della gara
                    current_athlete = {
                        **competition_metadata, # Unpack metadati (level, location, etc.)
                        "categoria": current_category,
                        "rank": rank,
                        "athlete_name": name,
                        "societa": None,
                        "codice_societa": None,
                        "total_score": 0.0,
                        "attrezzi": [] # Lista di attrezzi
                    }
                    continue
                
                # Cerca il punteggio totale
                if current_athlete and not is_apparatus_line:
                    score_match = re.search(r'(\d+)\s+(\d+,\d{3})$', line)
                    if score_match:
                        current_athlete["total_score"] = self.parse_score(score_match.group(2))
                        current_athlete["rank"] = score_match.group(1)

                # 4. Rileva Attrezzi e Punteggi Dettagliati
                # Es: "CORPO LIBERO (1) 11,350 0,200 9,150 2,00"
                # Sequenza tipica PDF GAM: Totale, D, E, B, Pen (o variazioni)
                # Logica matematica: Totale = D + E + B - Pen
                if current_athlete:
                    for app in self.apparatus_keywords:
                        if line.startswith(app):
                            # Rimuovi il nome dell'attrezzo per analizzare i numeri
                            stats_part = line.replace(app, "").strip()
                            
                            # Trova tutti i numeri decimali nella riga (es. 11,350)
                            numbers = re.findall(r'(\d{1,2},\d{2,3})', stats_part)
                            float_nums = [self.parse_score(n) for n in numbers]
                            
                            if float_nums:
                                app_data = {
                                    "nome_attrezzo": app,
                                    "punteggio": 0.0,
                                    "d": 0.0,
                                    "e": 0.0,
                                    "b": 0.0,
                                    "pen": 0.0
                                }
                                
                                # Logica posizionale basata sui file forniti:
                                # Index 0: Totale
                                # Index 1: D
                                # Index 2: E (o viceversa con D, ma D è solitamente basso < 5, E alto > 6)
                                # Index 3: B (Bonus)
                                # Index 4: Pen (se presente)
                                
                                if len(float_nums) >= 1:
                                    app_data["punteggio"] = float_nums[0]
                                if len(float_nums) >= 2:
                                    app_data["d"] = float_nums[1]
                                if len(float_nums) >= 3:
                                    app_data["e"] = float_nums[2] 
                                if len(float_nums) >= 4:
                                    app_data["b"] = float_nums[3]
                                if len(float_nums) >= 5:
                                    app_data["pen"] = float_nums[4]
                                
                                # Controllo validità (D e E potrebbero essere scambiati in alcuni formati)
                                # Se D > E (es D=9.0, E=2.0 è impossibile), scambiali
                                if app_data["d"] > app_data["e"] and app_data["e"] > 0:
                                    app_data["d"], app_data["e"] = app_data["e"], app_data["d"]

                                current_athlete["attrezzi"].append(app_data)
                            break

                # Rileva Società (Codice + Nome)
                # Es: "2/87-GINNASTICA SAMPIETRINA"
                # Regex: Cerca pattern n/n-testo
                if current_athlete and current_athlete["societa"] is None:
                    club_match = re.search(r'(\d+/\d+)\s*-\s*([A-Z0-9\s\.\-\&]+)', line)
                    if club_match:
                        current_athlete["codice_societa"] = club_match.group(1).strip()
                        current_athlete["societa"] = club_match.group(2).strip()
                        
                    # Fallback: A volte c'è solo il nome senza trattino o formattazione diversa
                    # Se la riga contiene un punteggio totale isolato ma non il pattern codice, controlliamo
                    elif "PUNTEGGIO" not in line and not is_apparatus_line:
                        # Potrebbe essere una riga di società malformata o su riga separata
                        pass

                

        # Aggiungi l'ultimo atleta processato
        if current_athlete:
            results.append(current_athlete)
            
        return results
    
    def parse_team(self, pdf):
        """NON COMPLETATA Logica per estrarre dati da classifiche a squadre (Serie D)."""
        results = []
        current_team = None
        
        # extract all the text present in the pdf
        full_text = ""
        for page in pdf.pages:
            full_text += page.extract_text() + "\n"
        lines = full_text.split('\n')
        
        # Regex per trovare l'intestazione della squadra
        # Es: "1 2/2359-A.S.D. GINNASTICA..."
        team_header_pattern = re.compile(r'^(\d+)\s+(\d+/\d+-[A-Z0-9\s\.\-\&]+)')
        
        for i, line in enumerate(lines):
            line = line.strip()
            
            # Rileva nuova squadra
            team_match = team_header_pattern.search(line)
            if team_match:
                # Salva squadra precedente
                if current_team:
                    results.append(current_team)
                
                rank = int(team_match.group(1))
                club_name = team_match.group(2).strip()
                
                # Cerca il punteggio totale. Spesso è sulla riga della squadra o subito sotto/sopra
                # Nei file Serie D, il totale è spesso isolato a destra o sotto.
                total_score = 0.0
                # Cerchiamo un punteggio alto (es. > 90.000) nelle righe vicine
                score_search_range = lines[i-1:i+4] # Guarda righe attorno
                for s_line in score_search_range:
                    # Cerca numero isolato a fine riga tipo 134,675
                    scores = re.findall(r'(\d{3},\d{3})', s_line)
                    if scores:
                        total_score = self.parse_score(scores[0])
                        break

                current_team = {
                    "type": "Team",
                    "rank": rank,
                    "club": club_name,
                    "total_score": total_score,
                    "athletes": [] # Lista piatta degli atleti trovati in questa squadra
                }
                continue
            
            # Se siamo dentro una squadra, cerchiamo righe che contengono atleti e punteggi
            if current_team:
                # Escludiamo righe header o totali
                if "SQUADRA" in line or "CLASSIFICA" in line: continue
                
                # Cerchiamo pattern: NOME COGNOME PUNTEGGIO
                # Questo è difficile perché sono su più colonne.
                # Prendiamo qualsiasi stringa che ha Testo + Numero(formato punteggio)
                # Regex: Almeno 4 lettere maiuscole, spazio, lettere, poi un numero float
                potential_athlete = re.search(r'([A-Z]{3,}\s[A-Z\s]+?)\s+(\d{1,2},\d{2,3})', line)
                
                if potential_athlete:
                    # Nota: In una riga potrebbero esserci più atleti (colonne diverse)
                    # Usiamo findall per trovarli tutti sulla stessa riga
                    all_athletes_on_line = re.findall(r'([A-Z]{3,}\s[A-Z\s]+?)\s+(\d{1,2},\d{2,3})', line)
                    
                    for name, score in all_athletes_on_line:
                        # Pulizia nome (rimuovi D E B P se incollati)
                        clean_name = re.sub(r'\b[DEBP]\b', '', name).strip()
                        if len(clean_name) > 3: # Filtro rumore
                            current_team["athletes"].append({
                                "name": clean_name,
                                "score_contribution": self.parse_score(score)
                            })

        if current_team:
            results.append(current_team)
        return results

    def process_file(self, pdf_path):
        data = []
        try:
            with pdfplumber.open(pdf_path) as pdf:
                # Leggi la prima pagina per capire il tipo
                first_page_text = pdf.pages[0].extract_text()
                file_type = self.detect_file_type(first_page_text)
                
                print(f"File: {os.path.basename(pdf_path)} -> Tipo rilevato: {file_type}")
                
                if file_type == "TEAM":
                    data = self.parse_team(pdf)
                else:
                    data = self.parse_individual(pdf)
                    
                # Aggiungi metadati sorgente
                for entry in data:
                    entry["source_file"] = os.path.basename(pdf_path)
                    
        except Exception as e:
            print(f"Errore processando {pdf_path}: {e}")
            
        return data

# --- ESECUZIONE ---

# Lista dei file caricati
files = os.listdir("raw_data/")

#with pdfplumber.open("raw_data/0.pdf") as pdf:
#    print(pdf.pages[0].extract_text())
#quit()

parser = GymParser()
all_results = []

for f in files:
    if os.path.exists(f"raw_data/{f}"): # Controllo se il file esiste localmente
        file_data = parser.process_file(f"raw_data/{f}")
        all_results.extend(file_data)
    else:
        print(f"File {f} non trovato, salto.")

# Salvataggio Output
output_file = 'classifiche_individuali.json'
with open(output_file, 'w', encoding='utf-8') as f:
    # json.dump(all_results, f, ensure_ascii=False, indent=4)
    ndjson.dump(all_results, f)

print(f"\nElaborazione completata. Dati salvati in {output_file}")