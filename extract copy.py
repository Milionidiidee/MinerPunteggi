import pdfplumber
import pandas as pd
import json
import re
import os

class GymParser:
    def __init__(self):
        # Keyword per identificare gli attrezzi
        self.apparatus_keywords = [
            "CORPO LIBERO", "VOLTEGGIO", "MINITRAMPOLINO", "SBARRA", 
            "PARALLELE", "CAVALLO CON MANIGLIE", "ANELLI", "TRAVE", "CINGHIETTI"
        ]

    def parse_score(self, score_str):
        """Pulisce e converte i punteggi (es. '11,500' -> 11.5)."""
        if not score_str:
            return 0.0
        # Rimuove caratteri non numerici tranne la virgola e il punto
        clean_str = re.sub(r'[^\d,.]', '', score_str)
        try:
            return float(clean_str.replace(',', '.'))
        except ValueError:
            return 0.0

    def detect_file_type(self, text):
        """Determina se il file è Individuale o Squadra (Serie D)."""
        if "SERIE D" in text or "SQUADRA" in text:
            return "TEAM"
        return "INDIVIDUAL"

    def parse_individual(self, pdf):
        """Logica per estrarre dati da classifiche individuali."""
        results = []
        current_category = "Sconosciuta"
        current_athlete = None

        for page in pdf.pages:
            text = page.extract_text(x_tolerance=2, y_tolerance=3)
            if not text: continue
            
            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                
                # Ignora righe di sistema
                if any(x in line for x in ["Powered by", "Pagina", "Mod. C"]):
                    continue

                # Rileva Categoria
                if "CLASSIFICA" in line and any(x in line for x in ["ALLIEVI", "JUNIOR", "SENIOR"]):
                    current_category = line.replace("The following table:", "").strip()
                    current_category = re.sub(r'["\',]', '', current_category).strip()
                    continue

                # Rileva Atleta (Inizio riga: Numero + Spazio + Nome Maiuscolo)
                # Es: "1 SANNA MICHELE"
                athlete_match = re.match(r'^(\d+)\s+([A-Z\s\']+)$', line)
                if athlete_match and not any(kw in line for kw in self.apparatus_keywords):
                    # Salva atleta precedente
                    if current_athlete:
                        results.append(current_athlete)

                    rank = int(athlete_match.group(1))
                    name = athlete_match.group(2).strip()
                    
                    current_athlete = {
                        "type": "Individual",
                        "rank": rank,
                        "name": name,
                        "category": current_category,
                        "club": None,
                        "total_score": 0.0,
                        "apparatus_scores": {}
                    }
                    continue

                # Rileva Società e Punteggio Totale (Riga successiva o adiacente)
                # Es: "17/640-A.S.D. SCUOLA... 31,050"
                if current_athlete and not current_athlete["club"]:
                    club_match = re.search(r'(\d+/\d+-[A-Z0-9\s\.\-\&]+)', line)
                    if club_match:
                        current_athlete["club"] = club_match.group(1).strip()
                        # Cerca punteggio totale a fine riga
                        score_match = re.search(r'(\d+,\d{3})$', line)
                        if score_match:
                            current_athlete["total_score"] = self.parse_score(score_match.group(1))
                        continue

                # Rileva Punteggi Attrezzi
                if current_athlete:
                    for app in self.apparatus_keywords:
                        if line.startswith(app):
                            # Estrai la parte numerica
                            stats_part = line.replace(app, "").strip()
                            # Trova tutti i numeri (D, E, B, Pen, Totale)
                            numbers = re.findall(r'(\d+,\d{3}|\d+,\d{2})', stats_part)
                            if numbers:
                                # Assumiamo che il primo numero trovato sia il totale dell'attrezzo
                                # (Logica semplificata, si può espandere per prendere D ed E)
                                current_athlete["apparatus_scores"][app] = {
                                    "final_score": self.parse_score(numbers[0])
                                }
                            break

        if current_athlete:
            results.append(current_athlete)
        return results

    def parse_team(self, pdf):
        """Logica per estrarre dati da classifiche a squadre (Serie D)."""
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

parser = GymParser()
all_results = []

for f in files:
    if os.path.exists(f"raw_data/{f}"): # Controllo se il file esiste localmente
        file_data = parser.process_file(f"raw_data/{f}")
        all_results.extend(file_data)
    else:
        print(f"File {f} non trovato, salto.")

# Salvataggio Output
output_file = 'classifiche_complete.json'
with open(output_file, 'w', encoding='utf-8') as f:
    json.dump(all_results, f, ensure_ascii=False, indent=4)

print(f"\nElaborazione completata. Dati salvati in {output_file}")