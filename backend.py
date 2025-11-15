import os
import base64
import io
from mistralai import Mistral
from fpdf import FPDF
from PIL import Image
import PyPDF2
import json

class QCMGenerator:
    def __init__(self, api_key):
        self.client = Mistral(api_key=api_key)
        self.model_vision = "pixtral-12b-2409"
        self.model_text = "mistral-large-latest"
    
    def extract_content_from_files(self, uploaded_files):
        """Extrait le contenu de tous les fichiers uploadés"""
        all_content = []
        
        for file in uploaded_files:
            content = {"filename": file.name, "content": ""}
            
            if file.type == "application/pdf":
                pdf_reader = PyPDF2.PdfReader(file)
                text = ""
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
                content["content"] = text[:6000]
                content["type"] = "pdf"
            else:
                img = Image.open(file)
                buffered = io.BytesIO()
                img.save(buffered, format="PNG")
                img_base64 = base64.b64encode(buffered.getvalue()).decode()
                content["content"] = img_base64
                content["type"] = "image"
            
            all_content.append(content)
        
        return all_content
    
    def identify_themes(self, contents):
        """Identifie les thèmes principaux des documents"""
        text_contents = []
        images_base64 = []
        
        for item in contents:
            if item["type"] == "pdf":
                text_contents.append(f"Document '{item['filename']}':\n{item['content'][:2000]}")
            else:
                images_base64.append(item["content"])
        
        combined_text = "\n\n".join(text_contents)
        
        prompt = f"""Analyse ces documents et identifie EXACTEMENT 5 à 10 thèmes principaux distincts.

Contenu textuel:
{combined_text}

{"Il y a aussi " + str(len(images_base64)) + " image(s) à analyser." if images_base64 else ""}

Réponds UNIQUEMENT avec un JSON valide (sans markdown, sans backticks):
{{"themes": ["Thème 1", "Thème 2", "Thème 3"]}}

Chaque thème doit être:
- Spécifique et clair
- En 2-5 mots maximum
- Représentatif du contenu"""

        if images_base64:
            message_content = [{"type": "text", "text": prompt}]
            for img_b64 in images_base64[:3]:
                message_content.append({
                    "type": "image_url",
                    "image_url": f"data:image/png;base64,{img_b64}"
                })
            
            response = self.client.chat.complete(
                model=self.model_vision,
                messages=[{"role": "user", "content": message_content}]
            )
        else:
            response = self.client.chat.complete(
                model=self.model_text,
                messages=[{"role": "user", "content": prompt}]
            )
        
        response_text = response.choices[0].message.content.strip()
        response_text = response_text.replace('```json', '').replace('```', '').strip()
        
        try:
            themes_data = json.loads(response_text)
            return themes_data.get("themes", ["Thème général"])
        except:
            return ["Thème général", "Concepts clés", "Applications"]
    
    def generate_qcm(self, contents, selected_themes, num_questions):
        """Génère un QCM basé sur les thèmes sélectionnés"""
        text_contents = []
        for item in contents:
            if item["type"] == "pdf":
                text_contents.append(f"Document '{item['filename']}':\n{item['content']}")
        
        combined_text = "\n\n".join(text_contents)[:8000]
        themes_str = ", ".join(selected_themes)
        
        prompt = f"""Crée EXACTEMENT {num_questions} questions (pas une de plus, pas une de moins) sur: {themes_str}

Contenu source:
{combined_text}

IMPORTANT: Tu dois créer PRÉCISÉMENT {num_questions} questions.

Réponds UNIQUEMENT avec un JSON valide (sans markdown):
{{
  "questions": [
    {{
      "numero": 1,
      "theme": "Thème",
      "question": "Question ?",
      "options": ["A) Option 1", "B) Option 2", "C) Option 3", "D) Option 4"],
      "reponse_correcte": "A",
      "explication": "Explication détaillée avec référence au cours"
    }},
    ... (continue jusqu'à la question {num_questions})
  ]
}}

Règles strictes:
- EXACTEMENT {num_questions} questions
- Numérotation de 1 à {num_questions}
- 4 options par question (A, B, C, D)
- Explications détaillées (minimum 3 phrases)"""

        response = self.client.chat.complete(
            model=self.model_text,
            messages=[{"role": "user", "content": prompt}]
        )
        
        response_text = response.choices[0].message.content.strip()
        response_text = response_text.replace('```json', '').replace('```', '').strip()
        
        try:
            qcm_data = json.loads(response_text)
            questions = qcm_data.get("questions", [])
            
            # Vérification et troncature au nombre demandé
            if len(questions) > num_questions:
                questions = questions[:num_questions]
                # Renumeroter
                for i, q in enumerate(questions, 1):
                    q['numero'] = i
            elif len(questions) < num_questions:
                print(f"Attention: Seulement {len(questions)} questions générées au lieu de {num_questions}")
            
            return questions
        except Exception as e:
            raise Exception(f"Erreur parsing QCM: {str(e)}")
    
    def generate_course_content(self, contents, selected_themes):
        """Génère un cours détaillé"""
        text_contents = []
        for item in contents:
            if item["type"] == "pdf":
                text_contents.append(item["content"])
        
        combined_text = "\n\n".join(text_contents)[:8000]
        themes_str = ", ".join(selected_themes)
        
        prompt = f"""Crée un cours complet et détaillé sur: {themes_str}

Contenu source:
{combined_text}

Structure:
1. INTRODUCTION
2. CONCEPTS FONDAMENTAUX
3. EXPLICATIONS APPROFONDIES
4. EXEMPLES ET APPLICATIONS
5. POINTS CLÉS
6. POUR ALLER PLUS LOIN"""

        response = self.client.chat.complete(
            model=self.model_text,
            messages=[{"role": "user", "content": prompt}]
        )
        
        return response.choices[0].message.content
    
    def create_qcm_pdf(self, questions, filename="qcm.pdf"):
        """Crée le PDF du QCM"""
        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)
        
        pdf.set_font('Arial', 'B', 18)
        pdf.cell(0, 15, 'QCM - Questionnaire a Choix Multiples', ln=True, align='C')
        pdf.ln(5)
        
        pdf.set_font('Arial', '', 10)
        pdf.cell(0, 8, f'Nombre de questions: {len(questions)}', ln=True)
        pdf.ln(5)
        
        for q in questions:
            pdf.set_font('Arial', 'B', 12)
            text = f"Question {q['numero']} - Theme: {q.get('theme', 'General')}"
            pdf.multi_cell(0, 6, text.encode('latin-1', 'replace').decode('latin-1'))
            
            pdf.set_font('Arial', '', 11)
            pdf.multi_cell(0, 6, q['question'].encode('latin-1', 'replace').decode('latin-1'))
            pdf.ln(2)
            
            for option in q['options']:
                pdf.multi_cell(0, 6, f"  {option}".encode('latin-1', 'replace').decode('latin-1'))
            
            pdf.ln(8)
            
            if q['numero'] % 4 == 0:
                pdf.add_page()
        
        pdf.output(filename)
        return filename
    
    def create_correction_pdf(self, questions, course_content, filename="correction.pdf"):
        """Crée le PDF de correction avec cours"""
        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)
        
        pdf.set_font('Arial', 'B', 18)
        pdf.cell(0, 15, 'CORRECTION + COURS COMPLET', ln=True, align='C')
        pdf.ln(10)
        
        pdf.set_font('Arial', 'B', 14)
        pdf.cell(0, 10, '--- CORRECTIONS ---', ln=True)
        pdf.ln(5)
        
        for q in questions:
            pdf.set_font('Arial', 'B', 11)
            text = f"Q{q['numero']} - {q['question']}"
            pdf.multi_cell(0, 6, text.encode('latin-1', 'replace').decode('latin-1'))
            
            pdf.set_font('Arial', 'B', 11)
            pdf.set_text_color(0, 128, 0)
            pdf.multi_cell(0, 6, f"Reponse: {q['reponse_correcte']}".encode('latin-1', 'replace').decode('latin-1'))
            pdf.set_text_color(0, 0, 0)
            
            pdf.set_font('Arial', '', 10)
            pdf.multi_cell(0, 5, q['explication'].encode('latin-1', 'replace').decode('latin-1'))
            pdf.ln(8)
            
            if q['numero'] % 3 == 0:
                pdf.add_page()
        
        pdf.add_page()
        pdf.set_font('Arial', 'B', 16)
        pdf.cell(0, 12, '--- COURS COMPLET ---', ln=True)
        pdf.ln(8)
        
        pdf.set_font('Arial', '', 10)
        course_lines = course_content.split('\n')
        
        for line in course_lines:
            if line.strip():
                if line.strip().isupper() or line.startswith('#'):
                    pdf.set_font('Arial', 'B', 12)
                    pdf.ln(3)
                else:
                    pdf.set_font('Arial', '', 10)
                
                pdf.multi_cell(0, 5, line.encode('latin-1', 'replace').decode('latin-1'))
        
        pdf.output(filename)
        return filename